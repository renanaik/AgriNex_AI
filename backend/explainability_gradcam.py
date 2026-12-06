"""
AgriNex Grad-CAM Explainability Service for MobileNetV3-Small Soil Image Classifier.

Generates spatial class activation heatmaps from the final convolutional block
(`features[12]`: Conv2dNormActivation 96 -> 576 channels, 7x7 spatial map) without
altering the trained checkpoint weights or inference preprocessing pipeline.
"""

import base64
import io
import logging
import os
import threading
from typing import Any, Dict, Optional

import cv2
import numpy as np
import torch
from PIL import Image, ImageOps, UnidentifiedImageError

from soil_classifier import classifier_service, SOIL_INFO

logger = logging.getLogger(__name__)


class GradCAMService:
    """Computes Grad-CAM overlays aligned to MobileNetV3-Small preprocessing."""

    TARGET_LAYER_NAME = "features[12]"

    def __init__(self, classifier=classifier_service):
        self.classifier = classifier
        self._lock = threading.Lock()

    def _compute_cam(
        self,
        rgb_image: Image.Image,
        target_class: Optional[str] = None,
    ) -> Dict[str, Any]:
        if (
            not self.classifier.is_loaded
            or self.classifier.model is None
            or self.classifier.transform is None
        ):
            raise RuntimeError("MobileNetV3 soil classification model is not loaded.")

        model = self.classifier.model
        device = self.classifier.device
        class_names = list(self.classifier.class_names)

        # Validate requested target class if provided
        requested_idx: Optional[int] = None
        if target_class is not None:
            if target_class not in class_names:
                raise ValueError(
                    f"Unsupported target class '{target_class}'. Allowed: {class_names}"
                )
            requested_idx = class_names.index(target_class)

        # Use the exact same validation/testing transform defined on classifier_service
        input_tensor = (
            self.classifier.transform(rgb_image)
            .unsqueeze(0)
            .to(device)
            .clone()
            .detach()
            .requires_grad_(True)
        )

        captured_activations: Dict[str, torch.Tensor] = {}
        captured_gradients: Dict[str, torch.Tensor] = {}

        def _forward_hook(_module, _inputs, output):
            captured_activations["value"] = output

            def _tensor_grad_hook(grad):
                captured_gradients["value"] = grad

            output.register_hook(_tensor_grad_hook)

        target_layer = model.features[12]

        with self._lock:
            model.eval()
            model.zero_grad(set_to_none=True)
            hook_handle = target_layer.register_forward_hook(_forward_hook)
            try:
                with torch.enable_grad():
                    logits = model(input_tensor)
                    probs = torch.softmax(logits, dim=1)[0].detach().cpu().numpy()

                    pred_idx = int(np.argmax(probs))
                    explain_idx = requested_idx if requested_idx is not None else pred_idx

                    target_score = logits[0, explain_idx]
                    target_score.backward()

                if "value" not in captured_activations or "value" not in captured_gradients:
                    raise RuntimeError("Failed to capture Grad-CAM activations or gradients.")

                acts = captured_activations["value"].detach()[0]  # [576, 7, 7]
                grads = captured_gradients["value"].detach()[0]  # [576, 7, 7]

                # Global average pooling across spatial dimensions of gradients
                weights = grads.mean(dim=(1, 2))  # [576]
                cam = torch.relu((weights.view(-1, 1, 1) * acts).sum(dim=0))
                cam_np = cam.cpu().numpy().astype(np.float32)
            finally:
                hook_handle.remove()
                model.zero_grad(set_to_none=True)

        max_val = float(np.max(cam_np)) if cam_np.size > 0 else 0.0
        min_val = float(np.min(cam_np)) if cam_np.size > 0 else 0.0
        if max_val - min_val > 1e-8:
            cam_norm = (cam_np - min_val) / (max_val - min_val)
        else:
            # Uniform fallback map when spatial gradients vanish cleanly
            cam_norm = np.zeros_like(cam_np, dtype=np.float32)

        predicted_class = class_names[pred_idx]
        explained_class = class_names[explain_idx]
        confidence = round(float(probs[pred_idx]) * 100.0, 2)
        explained_confidence = round(float(probs[explain_idx]) * 100.0, 2)

        return {
            "cam_7x7": cam_norm,
            "predicted_class": predicted_class,
            "explained_class": explained_class,
            "confidence": confidence,
            "explained_confidence": explained_confidence,
            "probabilities": {
                class_names[i]: round(float(probs[i]) * 100.0, 2)
                for i in range(len(class_names))
            },
            "feature_map_shape": list(acts.shape),
        }

    def _project_cam_to_original(
        self,
        cam_7x7: np.ndarray,
        orig_width: int,
        orig_height: int,
    ) -> np.ndarray:
        """
        Align the 224x224 CenterCrop(Resize(256)) Grad-CAM back onto the exact
        original image coordinate grid so cropped margins are not misattributed.
        """
        # Replicate torchvision.transforms.Resize(256) geometry (shortest side -> 256)
        if orig_width <= orig_height:
            resized_w = 256
            resized_h = max(224, int(round(256 * orig_height / max(1, orig_width))))
        else:
            resized_h = 256
            resized_w = max(224, int(round(256 * orig_width / max(1, orig_height))))

        cam_224 = cv2.resize(cam_7x7, (224, 224), interpolation=cv2.INTER_CUBIC)
        cam_224 = np.clip(cam_224, 0.0, 1.0)

        canvas_resized = np.zeros((resized_h, resized_w), dtype=np.float32)
        left = max(0, (resized_w - 224) // 2)
        top = max(0, (resized_h - 224) // 2)
        crop_w = min(224, resized_w - left)
        crop_h = min(224, resized_h - top)
        canvas_resized[top : top + crop_h, left : left + crop_w] = cam_224[:crop_h, :crop_w]

        cam_orig = cv2.resize(canvas_resized, (orig_width, orig_height), interpolation=cv2.INTER_LINEAR)
        return np.clip(cam_orig, 0.0, 1.0)

    def _describe_hotspot_region(self, cam_orig: np.ndarray) -> str:
        if cam_orig.size == 0 or float(np.max(cam_orig)) < 1e-6:
            return "balanced across the analyzed soil patch"

        h, w = cam_orig.shape
        cy, cx = np.unravel_index(int(np.argmax(cam_orig)), cam_orig.shape)
        vert = "upper" if cy < h / 3 else ("lower" if cy > 2 * h / 3 else "central")
        horiz = "left" if cx < w / 3 else ("right" if cx > 2 * w / 3 else "center")
        if vert == "central" and horiz == "center":
            return "central soil surface area"
        return f"{vert}-{horiz} soil region"

    def generate_gradcam_from_pil(
        self,
        pil_image: Image.Image,
        target_class: Optional[str] = None,
        alpha: float = 0.42,
    ) -> Dict[str, Any]:
        """Generate Grad-CAM overlay PNG bytes + metadata for a PIL Image."""
        if not self.classifier.is_loaded:
            raise RuntimeError("Soil classification model is not loaded.")

        normalized = ImageOps.exif_transpose(pil_image).convert("RGB")
        orig_w, orig_h = normalized.size
        if orig_w < 10 or orig_h < 10:
            raise ValueError(f"Image dimensions ({orig_w}x{orig_h}) are too small for Grad-CAM.")

        cam_result = self._compute_cam(normalized, target_class=target_class)
        cam_orig = self._project_cam_to_original(cam_result["cam_7x7"], orig_w, orig_h)

        # Render JET colormap (BGR -> RGB) and blend onto original RGB pixels
        heatmap_u8 = np.uint8(np.round(cam_orig * 255.0))
        heatmap_bgr = cv2.applyColorMap(heatmap_u8, cv2.COLORMAP_JET)
        heatmap_rgb = cv2.cvtColor(heatmap_bgr, cv2.COLOR_BGR2RGB)

        orig_np = np.array(normalized, dtype=np.uint8)
        overlay_np = cv2.addWeighted(orig_np, 1.0 - alpha, heatmap_rgb, alpha, 0.0)

        out_buf = io.BytesIO()
        Image.fromarray(overlay_np).save(out_buf, format="PNG")
        png_bytes = out_buf.getvalue()

        pred_cls = cam_result["predicted_class"]
        info = SOIL_INFO.get(pred_cls, {})
        hotspot = self._describe_hotspot_region(cam_orig)
        high_focus_pct = round(float(np.mean(cam_orig >= 0.6)) * 100.0, 1)

        return {
            "predicted_soil": pred_cls,
            "predicted_soil_name": info.get("name_en", pred_cls.replace("_", " ")),
            "target_class": cam_result["explained_class"],
            "confidence": cam_result["confidence"],
            "target_layer": self.TARGET_LAYER_NAME,
            "feature_map_shape": cam_result["feature_map_shape"],
            "image_width": orig_w,
            "image_height": orig_h,
            "overlay_width": orig_w,
            "overlay_height": orig_h,
            "hotspot_region": hotspot,
            "high_activation_area_pct": high_focus_pct,
            "explanation": (
                "Highlighted regions indicate areas that influenced the model's prediction. "
                f"Strongest visual focus appeared around the {hotspot}."
            ),
            "png_bytes": png_bytes,
            "overlay_image_base64": "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii"),
        }

    def generate_gradcam_from_path(
        self,
        image_path: str,
        target_class: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not image_path or not os.path.isfile(image_path):
            raise FileNotFoundError("Requested soil image file is unavailable.")
        try:
            with Image.open(image_path) as img:
                return self.generate_gradcam_from_pil(img, target_class=target_class)
        except (UnidentifiedImageError, OSError) as img_err:
            raise ValueError("Invalid or unreadable soil image file.") from img_err


gradcam_service = GradCAMService()

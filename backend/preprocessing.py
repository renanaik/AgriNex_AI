"""
AgriNex Reusable OpenCV Soil Image Preprocessing & Augmentation Pipeline.

Refined Defaults (grounded in Preprocessing Investigation Report):
- Gray-World white balancing is DISABLED by default (`enable_white_balance=False`)
  to prevent shifting natural iron-oxide / ochre soil chrominance.
- CLAHE (`clahe_clip_limit=1.0`, `tileGridSize=(8, 8)`) is applied ONLY to the
  LAB `L` channel while preserving the exact original `a` and `b` chrominance channels.
- GrabCut background removal is DISABLED by default (`enable_background_removal=False`)
  and includes a foreground suitability check (`assess_background_suitability`) that
  automatically skips segmentation on full-frame soil photos without a distinct background.
- Feature-preserving augmentation is strictly training-only (`is_training=True`).
"""

import io
import logging
from dataclasses import dataclass
from typing import Tuple, Dict, Any, Optional

import cv2
import numpy as np
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)


@dataclass
class PreprocessingConfig:
    """Configurable flags so experiments can compare individual preprocessing techniques."""
    enable_color_correction: bool = True
    enable_white_balance: bool = False  # Disabled by default to preserve soil hue
    white_balance_strength: float = 0.0
    clahe_clip_limit: float = 1.0       # Gentle default; 0.0 disables CLAHE
    clahe_tile_grid: Tuple[int, int] = (8, 8)
    enable_background_removal: bool = False
    grabcut_iters: int = 3
    min_fg_ratio: float = 0.15
    max_fg_ratio: float = 0.95
    bg_contrast_threshold: float = 12.0  # Minimum LAB distance between center and border
    enable_augmentation: bool = False
    max_dim: int = 800


def _resize_if_needed(bgr: np.ndarray, max_dim: int = 800) -> np.ndarray:
    h, w = bgr.shape[:2]
    if h > max_dim or w > max_dim:
        scale = max_dim / max(h, w)
        return cv2.resize(bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return bgr


def apply_color_correction(
    bgr: np.ndarray,
    enable_white_balance: bool = False,
    wb_strength: float = 0.0,
    clahe_clip_limit: float = 1.0,
    clahe_tile_grid: Tuple[int, int] = (8, 8),
) -> np.ndarray:
    """
    Apply controlled LAB L-channel CLAHE while preserving the original LAB `a` and `b`
    chrominance channels. White balancing is disabled by default.
    """
    if bgr is None or bgr.size == 0:
        raise ValueError("Input image array is empty.")

    img = bgr.copy()

    # Optional white balance (disabled by default)
    if enable_white_balance and wb_strength > 0:
        img_f = img.astype(np.float32)
        b_mean, g_mean, r_mean = [max(float(np.mean(img_f[:, :, i])), 1.0) for i in range(3)]
        gray_mean = (b_mean + g_mean + r_mean) / 3.0
        balanced = img_f.copy()
        balanced[:, :, 0] = np.clip(img_f[:, :, 0] * (gray_mean / b_mean), 0, 255)
        balanced[:, :, 1] = np.clip(img_f[:, :, 1] * (gray_mean / g_mean), 0, 255)
        balanced[:, :, 2] = np.clip(img_f[:, :, 2] * (gray_mean / r_mean), 0, 255)
        img = np.clip((1.0 - wb_strength) * img_f + wb_strength * balanced, 0, 255).astype(np.uint8)

    if clahe_clip_limit <= 0.0:
        return img

    # Preserve exact original a and b chrominance channels from `img`
    lab_orig = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l_orig, a_orig, b_orig = cv2.split(lab_orig)

    clahe = cv2.createCLAHE(clipLimit=clahe_clip_limit, tileGridSize=clahe_tile_grid)
    l_enhanced = clahe.apply(l_orig)
    merged = cv2.merge((l_enhanced, a_orig, b_orig))
    return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)


def assess_background_suitability(
    bgr: np.ndarray,
    contrast_threshold: float = 12.0,
) -> Dict[str, Any]:
    """
    Check whether the image has a distinct non-soil border background vs a full-frame
    soil sample. Compares mean LAB colour of the center 60% ROI against the outer 12% border.
    """
    h, w = bgr.shape[:2]
    if h < 32 or w < 32:
        return {"suitable": False, "lab_distance": 0.0, "reason": "Image too small for background segmentation"}

    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    cy1, cy2 = int(h * 0.20), int(h * 0.80)
    cx1, cx2 = int(w * 0.20), int(w * 0.80)
    center_lab = np.mean(lab[cy1:cy2, cx1:cx2], axis=(0, 1))

    by = max(2, int(h * 0.12))
    bx = max(2, int(w * 0.12))
    border_mask = np.ones((h, w), dtype=bool)
    border_mask[by:h - by, bx:w - bx] = False
    border_lab = np.mean(lab[border_mask], axis=0)

    lab_distance = float(np.linalg.norm(center_lab - border_lab))
    suitable = lab_distance >= contrast_threshold
    reason = (
        f"Distinct border contrast detected (LAB distance {lab_distance:.1f} >= {contrast_threshold})"
        if suitable
        else f"Full-frame soil sample detected (LAB border-center distance {lab_distance:.1f} < {contrast_threshold}); skipping segmentation"
    )
    return {"suitable": suitable, "lab_distance": round(lab_distance, 2), "reason": reason}


def remove_background_grabcut(
    bgr: np.ndarray,
    iters: int = 3,
    min_fg_ratio: float = 0.15,
    max_fg_ratio: float = 0.95,
    contrast_threshold: float = 12.0,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    Extract foreground soil region using OpenCV GrabCut ONLY if `assess_background_suitability`
    confirms a distinct background exists. Otherwise safely returns the original image.
    """
    if bgr is None or bgr.size == 0:
        raise ValueError("Input image array is empty.")

    suit = assess_background_suitability(bgr, contrast_threshold=contrast_threshold)
    if not suit["suitable"]:
        return bgr.copy(), {
            "used_fallback": True,
            "skipped_full_frame": True,
            "reason": suit["reason"],
            "lab_distance": suit["lab_distance"],
            "fg_ratio": 1.0,
        }

    h, w = bgr.shape[:2]
    work = _resize_if_needed(bgr, max_dim=320)
    wh, ww = work.shape[:2]
    margin_x = max(4, int(ww * 0.08))
    margin_y = max(4, int(wh * 0.08))
    rect = (margin_x, margin_y, max(10, ww - 2 * margin_x), max(10, wh - 2 * margin_y))

    mask = np.zeros((wh, ww), np.uint8)
    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)

    try:
        cv2.grabCut(work, mask, rect, bgd_model, fgd_model, iters, cv2.GC_INIT_WITH_RECT)
    except Exception as exc:
        logger.warning(f"GrabCut failed, falling back to original image: {exc}")
        return bgr.copy(), {"used_fallback": True, "skipped_full_frame": False, "reason": str(exc), "fg_ratio": 1.0}

    fg_mask_small = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 1, 0).astype(np.uint8)
    fg_ratio = float(np.mean(fg_mask_small))

    if fg_ratio < min_fg_ratio or fg_ratio > max_fg_ratio:
        return bgr.copy(), {
            "used_fallback": True,
            "skipped_full_frame": False,
            "reason": f"Foreground ratio {fg_ratio:.2f} outside [{min_fg_ratio}, {max_fg_ratio}]",
            "lab_distance": suit["lab_distance"],
            "fg_ratio": round(fg_ratio, 3),
        }

    fg_mask = cv2.resize(fg_mask_small, (w, h), interpolation=cv2.INTER_NEAREST)
    fg_pixels = bgr[fg_mask == 1]
    if fg_pixels.size == 0:
        return bgr.copy(), {"used_fallback": True, "skipped_full_frame": False, "reason": "Empty foreground mask", "fg_ratio": 0.0}

    median_soil_bgr = np.median(fg_pixels, axis=0).astype(np.uint8)
    out = bgr.copy()
    out[fg_mask == 0] = median_soil_bgr
    return out, {
        "used_fallback": False,
        "skipped_full_frame": False,
        "reason": "GrabCut succeeded",
        "lab_distance": suit["lab_distance"],
        "fg_ratio": round(fg_ratio, 3),
    }


def augment_soil_image(bgr: np.ndarray, seed: Optional[int] = None) -> np.ndarray:
    """
    Feature-preserving training-time augmentation:
    - Horizontal and vertical flips
    - Small rotation (±15 deg) & translation/scale (±6% shift, 0.92-1.08 scale)
    - Moderate brightness (±12) & contrast (0.92-1.08x)
    """
    if bgr is None or bgr.size == 0:
        raise ValueError("Input image array is empty.")

    rng = np.random.default_rng(seed)
    img = bgr.copy()
    h, w = img.shape[:2]

    if rng.random() < 0.5:
        img = cv2.flip(img, 1)
    if rng.random() < 0.5:
        img = cv2.flip(img, 0)

    angle = float(rng.uniform(-15.0, 15.0))
    scale = float(rng.uniform(0.92, 1.08))
    tx = float(rng.uniform(-0.06, 0.06) * w)
    ty = float(rng.uniform(-0.06, 0.06) * h)
    M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle, scale)
    M[0, 2] += tx
    M[1, 2] += ty
    img = cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

    alpha = float(rng.uniform(0.92, 1.08))
    beta = float(rng.uniform(-12.0, 12.0))
    img = np.clip(img.astype(np.float32) * alpha + beta, 0, 255).astype(np.uint8)

    return img


def preprocess_soil_image(
    pil_or_bgr: Any,
    config: Optional[PreprocessingConfig] = None,
    is_training: bool = False,
    seed: Optional[int] = None,
) -> Tuple[Image.Image, Dict[str, Any]]:
    """
    Run the configurable OpenCV preprocessing pipeline and return a RGB PIL Image + metadata.
    Augmentation is strictly applied only when `is_training=True` and `config.enable_augmentation=True`.
    """
    cfg = config or PreprocessingConfig()
    if isinstance(pil_or_bgr, Image.Image):
        rgb = np.array(pil_or_bgr.convert("RGB"))
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    else:
        bgr = pil_or_bgr.copy()

    bgr = _resize_if_needed(bgr, max_dim=cfg.max_dim)
    meta: Dict[str, Any] = {"color_corrected": False, "background_removed": False, "augmented": False}

    if cfg.enable_color_correction:
        bgr = apply_color_correction(
            bgr,
            enable_white_balance=cfg.enable_white_balance,
            wb_strength=cfg.white_balance_strength,
            clahe_clip_limit=cfg.clahe_clip_limit,
            clahe_tile_grid=cfg.clahe_tile_grid,
        )
        meta["color_corrected"] = True

    if cfg.enable_background_removal:
        bgr, seg_meta = remove_background_grabcut(
            bgr,
            iters=cfg.grabcut_iters,
            min_fg_ratio=cfg.min_fg_ratio,
            max_fg_ratio=cfg.max_fg_ratio,
            contrast_threshold=cfg.bg_contrast_threshold,
        )
        meta["background_removed"] = not seg_meta["used_fallback"]
        meta["segmentation"] = seg_meta

    if is_training and cfg.enable_augmentation:
        bgr = augment_soil_image(bgr, seed=seed)
        meta["augmented"] = True

    rgb_out = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb_out), meta


def generate_visual_comparison(image_path: str, output_path: str, seed: int = 42) -> str:
    """
    Generate a 4-panel visual validation comparison image:
    1. Original | 2. Color Corrected (CLAHE 1.0, No WB) | 3. BG Removed (or Safe Fallback) | 4. Augmented
    """
    bgr = cv2.imread(image_path)
    if bgr is None:
        raise ValueError(f"Could not read image at {image_path}")

    bgr = cv2.resize(bgr, (256, 256))
    color_corr = apply_color_correction(bgr, enable_white_balance=False, clahe_clip_limit=1.0)
    bg_removed, _ = remove_background_grabcut(color_corr)
    augmented = augment_soil_image(bg_removed, seed=seed)

    panels = [
        ("1. Original", bgr),
        ("2. CLAHE 1.0 (No WB)", color_corr),
        ("3. BG Check", bg_removed),
        ("4. Augmented", augmented),
    ]

    labeled = []
    for title, panel in panels:
        canvas = np.full((292, 256, 3), 248, dtype=np.uint8)
        canvas[36:292, 0:256] = panel
        cv2.putText(canvas, title, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (30, 58, 36), 2, cv2.LINE_AA)
        labeled.append(canvas)

    combined = np.hstack(labeled)
    cv2.imwrite(output_path, combined)
    return output_path


def apply_interactive_preprocessing(
    bgr: np.ndarray,
    flip_horizontal: bool = False,
    flip_vertical: bool = False,
    rotate_90_steps: int = 0,
    brightness: int = 0,
    background_removal: bool = False,
    apply_clahe: bool = True,
    clahe_clip_limit: float = 3.0,
    max_dim: int = 800,
) -> np.ndarray:
    """
    Apply interactive OpenCV operations using the shared preprocessing primitives.
    Original image on disk is never modified by this function.
    """
    if bgr is None or bgr.size == 0:
        raise ValueError("Input image array is empty.")

    img = _resize_if_needed(bgr.copy(), max_dim=max_dim)

    if flip_horizontal:
        img = cv2.flip(img, 1)
    if flip_vertical:
        img = cv2.flip(img, 0)

    steps = int(rotate_90_steps) % 4
    if steps == 1:
        img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    elif steps == 2:
        img = cv2.rotate(img, cv2.ROTATE_180)
    elif steps == 3:
        img = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)

    if brightness != 0:
        img = cv2.convertScaleAbs(img, alpha=1.0, beta=float(brightness))

    if apply_clahe:
        img = apply_color_correction(
            img,
            enable_white_balance=False,
            clahe_clip_limit=clahe_clip_limit,
            clahe_tile_grid=(8, 8),
        )

    if background_removal:
        img, _ = remove_background_grabcut(img)

    return img


def normalize_and_resize_upload(
    content: bytes,
    max_dim: int = 1600,
) -> Tuple[bytes, Image.Image, str]:
    """
    Validate EXIF orientation, color mode, and maximum dimensions for uploaded images.
    - Preserves exact original bytes when already upright, <= max_dim, and standard mode
      (RGB / RGBA / L) so clean small uploads remain untouched.
    - Resizes oversized uploads cleanly (LANCZOS) and converts non-standard color modes
      (e.g., CMYK, palette) or EXIF-rotated photos before saving.
    """
    with Image.open(io.BytesIO(content)) as img:
        img_format = (img.format or "JPEG").upper()
        exif = img.getexif() if hasattr(img, "getexif") else None
        orientation = exif.get(274) if exif else None  # 274 = Orientation tag
        needs_transpose = orientation not in (None, 1)
        needs_mode_fix = img.mode not in ("RGB", "L", "RGBA") or (
            img_format == "JPEG" and img.mode != "RGB"
        )
        needs_resize = max(img.width, img.height) > max_dim

        transposed = ImageOps.exif_transpose(img) if needs_transpose else img
        normalized = transposed.convert("RGB") if needs_mode_fix or transposed.mode == "P" else transposed.copy()

        if needs_resize:
            normalized.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

        if not (needs_transpose or needs_mode_fix or needs_resize):
            return content, normalized, img_format

        if img_format == "JPEG" and normalized.mode != "RGB":
            normalized = normalized.convert("RGB")

        out_buf = io.BytesIO()
        save_kwargs: Dict[str, Any] = {}
        if img_format == "JPEG":
            save_kwargs = {"quality": 92, "optimize": True}
        elif img_format == "WEBP":
            save_kwargs = {"quality": 90}
        normalized.save(out_buf, format=img_format, **save_kwargs)
        return out_buf.getvalue(), normalized, img_format

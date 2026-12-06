"""
AgriNex Evaluation Script: Individual Models vs Hybrid Multi-Modal Fusion, Grad-CAM & SHAP.

Evaluates:
  1. MobileNetV3-Small on the independent held-out curated real soil test split (`backend/dataset/test`).
  2. GradientBoostingClassifier held-out evaluation from `nutrient_deficiency_gb_metrics.json`.
  3. Grad-CAM spatial dimension parity and inference-invariance across held-out images.
  4. Exact multi-class SHAP additivity across all 5 nutrient deficiency categories.
  5. Hybrid fusion cross-modal consistency & single-modality fallback behaviour.

Explicitly reports whether any paired multi-modal real-world benchmark dataset exists
and avoids claiming unverified accuracy improvements.
"""

import json
import os
import time
from typing import Any, Dict, List

import numpy as np
from PIL import Image
from sklearn.metrics import accuracy_score, f1_score

from soil_classifier import classifier_service
from nutrient_classifier import nutrient_classifier_service
from explainability_gradcam import gradcam_service
from explainability_shap import shap_explainer_service
from fusion_service import hybrid_fusion_service

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
REAL_TEST_DIR = os.path.join(BACKEND_DIR, "dataset", "test")
GB_METRICS_PATH = os.path.join(BACKEND_DIR, "models", "experiments", "nutrient_deficiency_gb_metrics.json")
OUTPUT_REPORT_PATH = os.path.join(BACKEND_DIR, "hybrid_fusion_evaluation.json")


def evaluate_all() -> Dict[str, Any]:
    # ── 1. Independent Real Soil Image Test Split (MobileNetV3-Small) ─────────
    y_true_img: List[str] = []
    y_pred_img: List[str] = []
    img_latencies_ms: List[float] = []
    gradcam_checks: List[Dict[str, Any]] = []

    if os.path.isdir(REAL_TEST_DIR):
        for class_dir in sorted(os.listdir(REAL_TEST_DIR)):
            full_cls_dir = os.path.join(REAL_TEST_DIR, class_dir)
            if not os.path.isdir(full_cls_dir):
                continue
            for fname in sorted(os.listdir(full_cls_dir)):
                fpath = os.path.join(full_cls_dir, fname)
                if not os.path.isfile(fpath):
                    continue
                if fname.lower().rsplit(".", 1)[-1] not in ("jpg", "jpeg", "png", "webp"):
                    continue
                with Image.open(fpath) as pil_img:
                    t0 = time.perf_counter()
                    res = classifier_service.classify_image(pil_img)
                    dt_ms = (time.perf_counter() - t0) * 1000.0
                y_true_img.append(class_dir)
                y_pred_img.append(res["predicted_soil"])
                img_latencies_ms.append(dt_ms)

                # Verify Grad-CAM dimension parity and inference invariance on first image per class
                if sum(1 for g in gradcam_checks if g["true_class"] == class_dir) == 0:
                    g_res = gradcam_service.generate_gradcam_from_path(fpath)
                    with Image.open(fpath) as pil_after:
                        res_after = classifier_service.classify_image(pil_after)
                    gradcam_checks.append(
                        {
                            "true_class": class_dir,
                            "predicted_soil": res["predicted_soil"],
                            "gradcam_target_class": g_res["target_class"],
                            "dimensions_match": (
                                g_res["overlay_width"] == g_res["image_width"]
                                and g_res["overlay_height"] == g_res["image_height"]
                            ),
                            "inference_invariant_after_gradcam": (
                                res_after["predicted_soil"] == res["predicted_soil"]
                                and abs(res_after["confidence"] - res["confidence"]) < 1e-6
                            ),
                        }
                    )

    img_acc = float(accuracy_score(y_true_img, y_pred_img)) if y_true_img else 0.0
    img_f1 = float(f1_score(y_true_img, y_pred_img, average="macro", zero_division=0)) if y_true_img else 0.0

    # ── 2. Structured Nutrient Deficiency Baseline (GB Metrics) ───────────────
    gb_summary: Dict[str, Any] = {}
    if os.path.isfile(GB_METRICS_PATH):
        with open(GB_METRICS_PATH, "r", encoding="utf-8") as f:
            gb_raw = json.load(f)
        ev = gb_raw.get("evaluation", {})
        ds = gb_raw.get("dataset", {})
        gb_summary = {
            "dataset_type": ds.get("source"),
            "test_samples": ds.get("test_samples"),
            "accuracy": ev.get("accuracy"),
            "macro_f1": ev.get("macro_f1"),
        }

    # ── 3. SHAP 5-Class Verification ──────────────────────────────────────────
    shap_cases = [
        {"nitrogen": 45.0, "phosphorus": 40.0, "potassium": 180.0, "ph": 6.6, "organic_matter": 1.2, "moisture": 24.0},
        {"nitrogen": 165.0, "phosphorus": 10.0, "potassium": 185.0, "ph": 5.2, "organic_matter": 2.0, "moisture": 26.0},
        {"nitrogen": 165.0, "phosphorus": 42.0, "potassium": 55.0, "ph": 6.7, "organic_matter": 2.1, "moisture": 19.0},
        {"nitrogen": 40.0, "phosphorus": 11.0, "potassium": 65.0, "ph": 5.1, "organic_matter": 0.9, "moisture": 14.0},
        {"nitrogen": 195.0, "phosphorus": 52.0, "potassium": 230.0, "ph": 6.9, "organic_matter": 3.2, "moisture": 32.0},
    ]
    shap_checks = []
    for st in shap_cases:
        s_res = shap_explainer_service.explain_prediction(st, include_chart=False)
        shap_checks.append(
            {
                "predicted_category": s_res["predicted_category"],
                "explained_class": s_res["explained_class"],
                "class_matches": s_res["predicted_category"] == s_res["explained_class"],
                "additivity_delta": s_res["additivity_delta"],
                "strongest_feature": s_res["strongest_feature"],
            }
        )

    # ── 4. Hybrid Fusion Cross-Modal Consistency Check ────────────────────────
    # Pick one test image cleanly to exercise end-to-end hybrid, image-only, test-only
    sample_img_path = None
    if os.path.isdir(REAL_TEST_DIR):
        for cls_dir in sorted(os.listdir(REAL_TEST_DIR)):
            cand_dir = os.path.join(REAL_TEST_DIR, cls_dir)
            if os.path.isdir(cand_dir):
                files = [f for f in sorted(os.listdir(cand_dir)) if not f.startswith(".")]
                if files:
                    sample_img_path = os.path.join(cand_dir, files[0])
                    break

    fusion_scenarios: Dict[str, Any] = {}
    if sample_img_path:
        h_both = hybrid_fusion_service.predict_hybrid(
            image_path=sample_img_path,
            soil_test=shap_cases[3],
        )
        h_img = hybrid_fusion_service.predict_hybrid(image_path=sample_img_path)
        h_test = hybrid_fusion_service.predict_hybrid(soil_test=shap_cases[0])
        fusion_scenarios = {
            "hybrid_mode": h_both["mode"],
            "hybrid_modalities": h_both["modalities_used"],
            "hybrid_health_tier": h_both["fused_assessment"]["overall_health_tier"],
            "image_only_fabricated_nutrient": h_img["predicted_nutrient_category"] is not None,
            "soil_test_only_fabricated_image": h_test["predicted_soil_type"] is not None,
        }

    report = {
        "evaluation_scope": "Component Baselines, XAI Fidelity, and Multi-Modal Integration Check",
        "image_model_heldout_real_test": {
            "dataset_dir": "backend/dataset/test",
            "total_images": len(y_true_img),
            "accuracy": round(img_acc, 4),
            "macro_f1": round(img_f1, 4),
            "avg_latency_ms": round(float(np.mean(img_latencies_ms)), 2) if img_latencies_ms else None,
        },
        "structured_model_heldout_benchmark": gb_summary,
        "gradcam_checks": gradcam_checks,
        "shap_five_class_checks": shap_checks,
        "fusion_functional_checks": fusion_scenarios,
        "paired_multimodal_dataset_available": False,
        "accuracy_comparison_conclusion": (
            "No paired independent dataset exists in AgriNex containing matched soil photographs, "
            "chemical NPK/pH laboratory assays, and field ground-truth labels for the same samples. "
            "Because MobileNetV3 (7 visual soil taxonomy classes) and Gradient Boosting (5 nutrient "
            "deficiency classes) predict different target tasks, hybrid fusion CANNOT claim higher "
            "classification accuracy than the individual models on independent ground truth. Instead, "
            "it delivers complementary cross-modal diagnostic coverage when both modalities are supplied."
        ),
    }

    with open(OUTPUT_REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return report


if __name__ == "__main__":
    print(json.dumps(evaluate_all(), indent=2))

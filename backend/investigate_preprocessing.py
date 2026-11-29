"""
AgriNex Preprocessing Investigation Script:
1. Color Correction (RGB & LAB distribution shifts across all 7 classes + real photo).
2. Background Removal (GrabCut masks, fg_ratio, fallback rate across all 35 samples + real photo).
3. Augmentation (individual transform visualizations + train-only verification).
4. Dataset Provenance & Split Integrity check.
"""

import json
import os
import cv2
import numpy as np
from PIL import Image

from preprocessing import (
    PreprocessingConfig,
    apply_color_correction,
    preprocess_soil_image,
    remove_background_grabcut,
)
from train_and_evaluate_ablation import CLASS_NAMES, load_splits

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(CURRENT_DIR, "investigation_outputs")
os.makedirs(OUT_DIR, exist_ok=True)


def _rgb_lab_stats(bgr: np.ndarray) -> dict:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    return {
        "rgb_mean": [round(float(x), 2) for x in np.mean(rgb, axis=(0, 1))],
        "rgb_std": [round(float(x), 2) for x in np.std(rgb, axis=(0, 1))],
        "lab_mean": [round(float(x), 2) for x in np.mean(lab, axis=(0, 1))],
        "lab_std": [round(float(x), 2) for x in np.std(lab, axis=(0, 1))],
    }


def investigate_color_correction() -> dict:
    """Compare Original vs Gray-World vs CLAHE(2.0) vs Combined vs Ultra-Conservative."""
    results = {}
    rows_vis = []

    samples = []
    for cls_name in CLASS_NAMES:
        cls_dir = os.path.join(CURRENT_DIR, "test_dataset", cls_name)
        first_file = sorted(f for f in os.listdir(cls_dir) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))[0]
        samples.append((cls_name, os.path.join(cls_dir, first_file)))

    real_laterite = "/Users/rena/Downloads/Laterite soil.jpeg"
    if os.path.isfile(real_laterite):
        samples.append(("Real_Laterite_Photo", real_laterite))

    for label, path in samples:
        bgr = cv2.resize(cv2.imread(path), (180, 180))
        gw_only = apply_color_correction(bgr, enable_white_balance=True, wb_strength=0.35, clahe_clip_limit=0.01)
        clahe_only = apply_color_correction(bgr, enable_white_balance=False, clahe_clip_limit=2.0)
        combined = apply_color_correction(bgr, enable_white_balance=True, wb_strength=0.35, clahe_clip_limit=2.0)
        ultra_cons = apply_color_correction(bgr, enable_white_balance=False, clahe_clip_limit=1.0)

        s_orig = _rgb_lab_stats(bgr)
        s_gw = _rgb_lab_stats(gw_only)
        s_clahe = _rgb_lab_stats(clahe_only)
        s_comb = _rgb_lab_stats(combined)
        s_ucons = _rgb_lab_stats(ultra_cons)

        results[label] = {
            "original": s_orig,
            "gw_only": s_gw,
            "clahe_2_0_only": s_clahe,
            "combined_wb35_clahe2": s_comb,
            "conservative_clahe1_nowb": s_ucons,
            "delta_lab_combined": [round(s_comb["lab_mean"][i] - s_orig["lab_mean"][i], 2) for i in range(3)],
            "delta_lab_conservative": [round(s_ucons["lab_mean"][i] - s_orig["lab_mean"][i], 2) for i in range(3)],
        }

        panels = [
            (f"{label}: Orig", bgr),
            ("GW (0.35)", gw_only),
            ("CLAHE (2.0)", clahe_only),
            ("Combined", combined),
            ("Cons (CLAHE 1.0)", ultra_cons),
        ]
        labeled = []
        for title, p in panels:
            c = np.full((208, 180, 3), 248, dtype=np.uint8)
            c[28:208, 0:180] = p
            cv2.putText(c, title[:22], (6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (30, 58, 36), 1, cv2.LINE_AA)
            labeled.append(c)
        rows_vis.append(np.hstack(labeled))

    grid = np.vstack(rows_vis)
    out_img = os.path.join(OUT_DIR, "color_correction_7classes.jpg")
    cv2.imwrite(out_img, grid)
    return {"stats": results, "comparison_image": out_img}


def investigate_background_removal() -> dict:
    """Generate GrabCut masks for all 7 classes + check fallback rate across all 35 split samples."""
    train_s, val_s, test_s, _ = load_splits()
    all_samples = [("train", p, l) for p, l in train_s] + [("val", p, l) for p, l in val_s] + [("test", p, l) for p, l in test_s]

    fallback_count = 0
    per_split_fallback = {"train": 0, "val": 0, "test": 0}
    per_split_total = {"train": 0, "val": 0, "test": 0}

    for split_name, path, _ in all_samples:
        bgr = cv2.imread(path)
        _, meta = remove_background_grabcut(bgr)
        per_split_total[split_name] += 1
        if meta["used_fallback"]:
            fallback_count += 1
            per_split_fallback[split_name] += 1

    # Visual masks for 1 representative per class + real Laterite photo
    rep_stats = {}
    rows_vis = []
    reps = []
    for cls_name in CLASS_NAMES:
        cls_dir = os.path.join(CURRENT_DIR, "test_dataset", cls_name)
        first_file = sorted(f for f in os.listdir(cls_dir) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))[0]
        reps.append((cls_name, os.path.join(cls_dir, first_file)))
    real_laterite = "/Users/rena/Downloads/Laterite soil.jpeg"
    if os.path.isfile(real_laterite):
        reps.append(("Real_Laterite_Photo", real_laterite))

    for label, path in reps:
        bgr = cv2.resize(cv2.imread(path), (180, 180))
        # Also inspect raw GrabCut mask before fallback
        h, w = bgr.shape[:2]
        mask = np.zeros((h, w), np.uint8)
        rect = (int(w * 0.08), int(h * 0.08), int(w * 0.84), int(h * 0.84))
        cv2.grabCut(bgr, mask, rect, np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64), 3, cv2.GC_INIT_WITH_RECT)
        fg_mask = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
        raw_fg_pct = round(float(np.mean(fg_mask > 0) * 100.0), 2)

        masked_out, meta = remove_background_grabcut(bgr)
        rep_stats[label] = {
            "raw_grabcut_fg_pct": raw_fg_pct,
            "used_fallback": meta["used_fallback"],
            "reason": meta["reason"],
        }

        mask_bgr = cv2.cvtColor(fg_mask, cv2.COLOR_GRAY2BGR)
        panels = [
            (f"{label[:16]}: Orig", bgr),
            (f"Mask ({raw_fg_pct}%)", mask_bgr),
            ("Fallback" if meta["used_fallback"] else "Masked", masked_out),
        ]
        labeled = []
        for title, p in panels:
            c = np.full((208, 180, 3), 248, dtype=np.uint8)
            c[28:208, 0:180] = p
            cv2.putText(c, title[:22], (6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (30, 58, 36), 1, cv2.LINE_AA)
            labeled.append(c)
        rows_vis.append(np.hstack(labeled))

    out_img = os.path.join(OUT_DIR, "grabcut_masks_7classes.jpg")
    cv2.imwrite(out_img, np.vstack(rows_vis))
    return {
        "total_samples": len(all_samples),
        "fallback_triggered_count": fallback_count,
        "per_split_fallback": per_split_fallback,
        "per_split_total": per_split_total,
        "representative_masks": rep_stats,
        "masks_image": out_img,
    }


def investigate_augmentation() -> dict:
    """Visualize each augmentation technique separately on real Laterite photo."""
    src_path = "/Users/rena/Downloads/Laterite soil.jpeg"
    if not os.path.isfile(src_path):
        src_path = os.path.join(CURRENT_DIR, "test_dataset", "Laterite_Soil", sorted(os.listdir(os.path.join(CURRENT_DIR, "test_dataset", "Laterite_Soil")))[0])

    bgr = cv2.resize(cv2.imread(src_path), (200, 200))
    h, w = bgr.shape[:2]

    h_flip = cv2.flip(bgr, 1)
    v_flip = cv2.flip(bgr, 0)
    M_rot = cv2.getRotationMatrix2D((w / 2, h / 2), 12.0, 1.0)
    rot_12 = cv2.warpAffine(bgr, M_rot, (w, h), borderMode=cv2.BORDER_REFLECT_101)
    M_trans = cv2.getRotationMatrix2D((w / 2, h / 2), 0.0, 1.06)
    M_trans[0, 2] += 10
    M_trans[1, 2] -= 8
    trans_scale = cv2.warpAffine(bgr, M_trans, (w, h), borderMode=cv2.BORDER_REFLECT_101)
    bright_contrast = np.clip(bgr.astype(np.float32) * 1.10 + 14.0, 0, 255).astype(np.uint8)

    panels = [
        ("Original", bgr),
        ("H-Flip", h_flip),
        ("V-Flip", v_flip),
        ("Rotate (+12 deg)", rot_12),
        ("Scale+Shift", trans_scale),
        ("Bright/Contrast", bright_contrast),
    ]
    labeled = []
    for title, p in panels:
        c = np.full((232, 200, 3), 248, dtype=np.uint8)
        c[32:232, 0:200] = p
        cv2.putText(c, title, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (30, 58, 36), 1, cv2.LINE_AA)
        labeled.append(c)

    out_img = os.path.join(OUT_DIR, "augmentation_examples.jpg")
    cv2.imwrite(out_img, np.hstack(labeled))
    return {"augmentation_image": out_img}


def investigate_dataset_provenance() -> dict:
    train_s, val_s, test_s, source_desc = load_splits()
    train_set = {p for p, _ in train_s}
    val_set = {p for p, _ in val_s}
    test_set = {p for p, _ in test_s}

    class_counts = {}
    for cls_name in CLASS_NAMES:
        cls_dir = os.path.join(CURRENT_DIR, "test_dataset", cls_name)
        files = [f for f in os.listdir(cls_dir) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]
        class_counts[cls_name] = len(files)

    return {
        "source_desc": source_desc,
        "provenance": "Programmatically synthesized soil patches in backend/test_dataset/ (created during earlier evaluation; not real field photographs).",
        "total_images": sum(class_counts.values()),
        "class_counts": class_counts,
        "split_sizes": {"train": len(train_s), "validation": len(val_s), "test": len(test_s)},
        "train_test_overlap": len(train_set & test_set),
        "val_test_overlap": len(val_set & test_set),
        "train_val_overlap": len(train_set & val_set),
    }


if __name__ == "__main__":
    summary = {
        "color_correction": investigate_color_correction(),
        "background_removal": investigate_background_removal(),
        "augmentation": investigate_augmentation(),
        "dataset": investigate_dataset_provenance(),
    }
    report_json = os.path.join(OUT_DIR, "investigation_summary.json")
    with open(report_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("Investigation complete. Saved:", report_json)
    print("GrabCut fallback summary:", summary["background_removal"]["fallback_triggered_count"], "/", summary["background_removal"]["total_samples"])
    print("Dataset overlap:", summary["dataset"]["train_test_overlap"], summary["dataset"]["val_test_overlap"], summary["dataset"]["train_val_overlap"])

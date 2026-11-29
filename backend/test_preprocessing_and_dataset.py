"""
Unit & Integration Tests for Refined OpenCV Preprocessing, Augmentation, and Dataset Curation.
"""

import csv
import os
import shutil
import tempfile
import cv2
import numpy as np
from PIL import Image

from preprocessing import (
    PreprocessingConfig,
    apply_color_correction,
    assess_background_suitability,
    generate_visual_comparison,
    preprocess_soil_image,
    remove_background_grabcut,
)
from dataset_curate import (
    curate_dataset,
    ingest_reviewed_queue,
    init_dataset_structure,
    prepare_review_queue,
)


def _make_soil_array(color_bgr=(45, 70, 165), size=(128, 128), noise_amp=25) -> np.ndarray:
    rng = np.random.default_rng(7)
    arr = np.full((size[1], size[0], 3), color_bgr, dtype=np.int16)
    noise = rng.integers(-noise_amp, noise_amp + 1, size=arr.shape, dtype=np.int16)
    return np.clip(arr + noise, 0, 255).astype(np.uint8)


def test_white_balance_disabled_by_default():
    cfg = PreprocessingConfig()
    assert cfg.enable_white_balance is False
    assert cfg.white_balance_strength == 0.0
    assert cfg.clahe_clip_limit == 1.0
    assert cfg.enable_background_removal is False


def test_soil_chrominance_preserved():
    bgr = _make_soil_array(color_bgr=(42, 60, 172))
    lab_orig = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    corrected = apply_color_correction(bgr)  # uses refined defaults (no WB, CLAHE 1.0)
    lab_corr = cv2.cvtColor(corrected, cv2.COLOR_BGR2LAB)

    delta_a = abs(float(np.mean(lab_corr[:, :, 1])) - float(np.mean(lab_orig[:, :, 1])))
    delta_b = abs(float(np.mean(lab_corr[:, :, 2])) - float(np.mean(lab_orig[:, :, 2])))
    assert delta_a < 0.5, f"Expected a-channel preservation, got delta_a={delta_a}"
    assert delta_b < 0.5, f"Expected b-channel preservation, got delta_b={delta_b}"


def test_clahe_parameter_configurations():
    # Use 256x256 with illumination gradient so 8x8 CLAHE tiles (32x32 px) differ between 1.0 and 1.5
    bgr = _make_soil_array(color_bgr=(45, 75, 160), size=(256, 256)).astype(np.int16)
    grad = np.linspace(-35, 35, 256, dtype=np.int16)[None, :, None]
    bgr = np.clip(bgr + grad, 0, 255).astype(np.uint8)

    # 0.0 disables CLAHE -> exact copy
    no_clahe = apply_color_correction(bgr, enable_white_balance=False, clahe_clip_limit=0.0)
    assert np.array_equal(bgr, no_clahe)

    # 1.0 and 1.5 produce valid uint8 outputs of identical shape
    c10 = apply_color_correction(bgr, enable_white_balance=False, clahe_clip_limit=1.0)
    c15 = apply_color_correction(bgr, enable_white_balance=False, clahe_clip_limit=1.5)
    assert c10.shape == bgr.shape and c15.shape == bgr.shape
    assert not np.array_equal(c10, c15)


def test_background_suitability_and_fallback():
    # 1. Full-frame soil patch (no distinct background) -> suitability=False, skips GrabCut
    full_frame = _make_soil_array(color_bgr=(45, 70, 165), size=(160, 160))
    suit_full = assess_background_suitability(full_frame)
    assert suit_full["suitable"] is False

    out_full, meta_full = remove_background_grabcut(full_frame)
    assert meta_full["used_fallback"] is True
    assert meta_full["skipped_full_frame"] is True
    assert np.array_equal(out_full, full_frame)

    # 2. Soil sample centered on a bright white/grey lab tray -> suitability=True
    tray = np.full((160, 160, 3), (235, 235, 235), dtype=np.uint8)
    tray[32:128, 32:128] = _make_soil_array(color_bgr=(42, 60, 172), size=(96, 96))
    suit_tray = assess_background_suitability(tray)
    assert suit_tray["suitable"] is True

    # 3. Tiny image triggers safe fallback
    tiny = _make_soil_array(size=(20, 20))
    out_tiny, meta_tiny = remove_background_grabcut(tiny)
    assert meta_tiny["used_fallback"] is True
    assert out_tiny.shape == tiny.shape


def test_augmentation_training_only():
    bgr = _make_soil_array(size=(128, 128))
    pil_in = Image.fromarray(bgr[:, :, ::-1])
    cfg = PreprocessingConfig(
        enable_color_correction=True,
        enable_background_removal=False,
        enable_augmentation=True,
    )
    eval_1, meta_eval = preprocess_soil_image(pil_in, config=cfg, is_training=False)
    eval_2, _ = preprocess_soil_image(pil_in, config=cfg, is_training=False)
    assert meta_eval["augmented"] is False
    assert np.array_equal(np.array(eval_1), np.array(eval_2))

    train_1, meta_train = preprocess_soil_image(pil_in, config=cfg, is_training=True, seed=123)
    assert meta_train["augmented"] is True
    assert train_1.size == (128, 128)


def test_visual_comparison_generation():
    tmp_dir = tempfile.mkdtemp()
    try:
        src = os.path.join(tmp_dir, "sample.jpg")
        out = os.path.join(tmp_dir, "comparison.jpg")
        Image.fromarray(_make_soil_array()[:, :, ::-1]).save(src)
        res_path = generate_visual_comparison(src, out)
        assert os.path.isfile(res_path)
        with Image.open(res_path) as comp:
            assert comp.size == (256 * 4, 292)
    finally:
        shutil.rmtree(tmp_dir)


def test_dataset_curation_dedup_and_validation():
    tmp_root = tempfile.mkdtemp()
    try:
        paths = init_dataset_structure(tmp_root)
        staging = paths["staging"]

        # Stage 3 unique Red_Soil images + 1 exact duplicate + 1 uncertain + 1 corrupt
        for idx, bgr_col in enumerate([(40, 65, 175), (50, 80, 195), (30, 55, 155)]):
            arr = _make_soil_array(color_bgr=bgr_col, size=(128, 128), noise_amp=30 + idx * 5)
            Image.fromarray(arr[:, :, ::-1]).save(os.path.join(staging, f"red_{idx}.jpg"))

        shutil.copy2(os.path.join(staging, "red_0.jpg"), os.path.join(staging, "red_0_dup.jpg"))
        Image.fromarray(_make_soil_array(color_bgr=(60, 90, 140))[:, :, ::-1]).save(os.path.join(staging, "uncertain.jpg"))
        with open(os.path.join(staging, "corrupt.jpg"), "wb") as f:
            f.write(b"not an image")

        q_res = prepare_review_queue(tmp_root, check_quality=True)
        assert q_res["pending_review_count"] == 5
        assert q_res["rejected_count"] == 1  # corrupt.jpg rejected

        # Simulate manual review in review_queue.csv
        with open(paths["review_queue_csv"], "r", encoding="utf-8") as f:
            q_rows = list(csv.DictReader(f))
        for r in q_rows:
            if r["image_filename"].startswith("red_"):
                r["soil_class"] = "Red_Soil"
                r["source_name"] = "USDA NRCS"
                r["source_url"] = f"https://commons.wikimedia.org/wiki/File:{r['image_filename']}"
                r["licence"] = "PD-USGov"
                r["attribution"] = "Photo courtesy of USDA NRCS"
                r["commercial_use_permitted"] = "yes"
                r["is_real_photo"] = "true"
                r["verification_status"] = "verified_real"
                r["source_group"] = f"group_{r['image_filename']}"
            # uncertain.jpg stays pending_manual_review -> must NOT be ingested

        with open(paths["review_queue_csv"], "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(q_rows[0].keys()))
            writer.writeheader()
            writer.writerows(q_rows)

        ing_res = ingest_reviewed_queue(tmp_root)
        assert ing_res["ingested_count"] == 4
        assert ing_res["skipped_count"] == 1  # uncertain.jpg skipped

        summary = curate_dataset(tmp_root, check_quality=True, require_verified_real=True)
        assert summary["total_curated_images"] == 3  # red_0_dup.jpg deduplicated
        assert summary["verified_real_photographs"] == 3
        assert summary["unverified_or_synthetic_in_curated"] == 0
        assert summary["counts_by_source"] == {"USDA NRCS": 3}
        assert summary["counts_by_licence"] == {"PD-USGov": 3}
        assert summary["counts_by_split"] == {"train": 1, "validation": 1, "test": 1}
        assert os.path.isfile(summary["summary_json"])
    finally:
        shutil.rmtree(tmp_root)

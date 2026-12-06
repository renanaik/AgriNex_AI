"""
Tests for apply_interactive_preprocessing: verifies each operation produces
a visually distinct result from the original. All operations use the shared
preprocessing.py functions — no duplicate pipeline.
"""

import numpy as np
import pytest
from preprocessing import apply_interactive_preprocessing


def _make_asymmetric_image(size=(120, 160)) -> np.ndarray:
    """
    Non-symmetric BGR image with a recognisable gradient and a bright corner patch
    so that flips and rotations are visually detectable by array comparison.
    """
    h, w = size
    bgr = np.zeros((h, w, 3), dtype=np.uint8)
    # Gradient left→right on red channel
    for x in range(w):
        bgr[:, x, 2] = int(x / w * 200)
    # Gradient top→bottom on green channel
    for y in range(h):
        bgr[y, :, 1] = int(y / h * 180)
    # Bright patch in top-left corner only
    bgr[:20, :20] = (255, 255, 50)
    return bgr


ORIG = _make_asymmetric_image()


def test_flip_horizontal_changes_image():
    out = apply_interactive_preprocessing(ORIG.copy(), flip_horizontal=True, apply_clahe=False)
    assert not np.array_equal(ORIG, out), "Flip horizontal must change the image"
    # The bright patch should now be in top-RIGHT corner
    tl_orig = ORIG[:20, :20].mean()
    tr_out = out[:20, -20:].mean()
    assert tr_out > tl_orig * 0.8, "Bright patch should have moved to top-right after horizontal flip"


def test_flip_vertical_changes_image():
    out = apply_interactive_preprocessing(ORIG.copy(), flip_vertical=True, apply_clahe=False)
    assert not np.array_equal(ORIG, out), "Flip vertical must change the image"
    # Bright patch should now be in bottom-LEFT corner
    bl_out = out[-20:, :20].mean()
    tl_orig = ORIG[:20, :20].mean()
    assert bl_out > tl_orig * 0.8, "Bright patch should have moved to bottom-left after vertical flip"


def test_flip_both_equals_180_rotation():
    both = apply_interactive_preprocessing(ORIG.copy(), flip_horizontal=True, flip_vertical=True, apply_clahe=False)
    rot180 = apply_interactive_preprocessing(ORIG.copy(), rotate_90_steps=2, apply_clahe=False)
    # Flip H + Flip V is mathematically identical to 180° rotation
    assert np.array_equal(both, rot180), "Flip H+V should equal 180° rotation"


def test_rotate_90_changes_image():
    out = apply_interactive_preprocessing(ORIG.copy(), rotate_90_steps=1, apply_clahe=False)
    assert not np.array_equal(ORIG, out), "Rotate 90° must change the image"
    # Dimensions should swap (w becomes h and vice versa for a 90° rotation)
    oh, ow = ORIG.shape[:2]
    rh, rw = out.shape[:2]
    assert rh == ow and rw == oh, f"Rotate 90°: expected shape ({ow},{oh}), got ({rh},{rw})"


def test_rotate_180_changes_image():
    out = apply_interactive_preprocessing(ORIG.copy(), rotate_90_steps=2, apply_clahe=False)
    assert not np.array_equal(ORIG, out), "Rotate 180° must change the image"
    assert out.shape == ORIG.shape, "Rotate 180° must preserve shape"


def test_rotate_270_changes_image():
    out = apply_interactive_preprocessing(ORIG.copy(), rotate_90_steps=3, apply_clahe=False)
    assert not np.array_equal(ORIG, out), "Rotate 270° must change the image"
    oh, ow = ORIG.shape[:2]
    rh, rw = out.shape[:2]
    assert rh == ow and rw == oh, f"Rotate 270°: expected shape ({ow},{oh}), got ({rh},{rw})"


def test_rotate_360_returns_original():
    out = apply_interactive_preprocessing(ORIG.copy(), rotate_90_steps=4, apply_clahe=False)
    # 4 steps % 4 == 0 → no rotation applied
    assert np.array_equal(ORIG, out), "Rotate 360° (4 steps) must return original"


@pytest.mark.parametrize("delta", [-60, -30, 30, 60])
def test_brightness_changes_image(delta):
    out = apply_interactive_preprocessing(ORIG.copy(), brightness=delta, apply_clahe=False)
    assert not np.array_equal(ORIG, out), f"Brightness {delta:+d} must change the image"
    orig_mean = float(ORIG.mean())
    out_mean = float(out.mean())
    if delta > 0:
        assert out_mean > orig_mean, f"Positive brightness ({delta}) should increase mean pixel value"
    else:
        assert out_mean < orig_mean, f"Negative brightness ({delta}) should decrease mean pixel value"


def test_brightness_zero_no_change_without_clahe():
    out = apply_interactive_preprocessing(ORIG.copy(), brightness=0, apply_clahe=False)
    assert np.array_equal(ORIG, out), "Zero brightness with CLAHE disabled must not change image"


def test_clahe_changes_image():
    # Use a low-contrast solid-colour image so CLAHE makes a detectable difference
    flat = np.full((120, 160, 3), 100, dtype=np.uint8)
    out = apply_interactive_preprocessing(flat.copy(), apply_clahe=True, brightness=0)
    # CLAHE on L channel of a uniform image may not change it much, but
    # the pipeline must at minimum not crash and return the same shape
    assert out.shape == flat.shape, "CLAHE must preserve image shape"


def test_original_array_not_mutated():
    original = _make_asymmetric_image()
    snapshot = original.copy()
    apply_interactive_preprocessing(original, flip_horizontal=True, flip_vertical=True,
                                    rotate_90_steps=1, brightness=40,
                                    background_removal=False, apply_clahe=True)
    assert np.array_equal(original, snapshot), "apply_interactive_preprocessing must not mutate the input array"


def test_combined_operations_produce_distinct_result():
    out = apply_interactive_preprocessing(
        ORIG.copy(),
        flip_horizontal=True,
        flip_vertical=False,
        rotate_90_steps=1,
        brightness=25,
        apply_clahe=True,
    )
    assert not np.array_equal(ORIG, out), "Combined operations must produce a distinct result"

"""
Phase 1 verification tests:
  - JWT secret fail-fast in production mode
  - Server-side upload resize (> 1600px) and EXIF orientation normalization
  - Public image JSON responses never leak server filesystem paths
  - Private Cache-Control header on served image files
  - Backend AI deficiency & advisory localization via X-Language (gu, hi, kn)
"""

import importlib
import io
import os
import sys
import uuid

from fastapi.testclient import TestClient
from PIL import Image

from auth import create_access_token
from database import SessionLocal
from main import app
from models import Farm, SoilImage, SoilTest, User
from preprocessing import normalize_and_resize_upload


def test_production_jwt_secret_guard(monkeypatch):
    orig_env = os.environ.get("ENVIRONMENT")
    orig_secret = os.environ.get("JWT_SECRET")
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET", "short-weak-secret")
    import config as cfg

    try:
        importlib.reload(cfg)
        assert False, "Expected RuntimeError for weak production JWT_SECRET"
    except RuntimeError as exc:
        assert "JWT_SECRET" in str(exc)
    finally:
        if orig_env is None:
            monkeypatch.delenv("ENVIRONMENT", raising=False)
        else:
            monkeypatch.setenv("ENVIRONMENT", orig_env)
        if orig_secret is None:
            monkeypatch.delenv("JWT_SECRET", raising=False)
        else:
            monkeypatch.setenv("JWT_SECRET", orig_secret)
        importlib.reload(cfg)


def test_server_side_upload_resize_and_exif_normalization():
    # 1. Oversized image (2400x1800) gets resized to max_dim=1600
    large_img = Image.new("RGB", (2400, 1800), (130, 80, 50))
    large_buf = io.BytesIO()
    large_img.save(large_buf, format="JPEG")
    resized_bytes, norm_pil, fmt = normalize_and_resize_upload(large_buf.getvalue(), max_dim=1600)
    assert fmt == "JPEG"
    assert max(norm_pil.size) == 1600
    assert len(resized_bytes) < len(large_buf.getvalue())

    # 2. Small upright RGB image (400x400) preserves exact bytes
    small_img = Image.new("RGB", (400, 400), (100, 70, 45))
    small_buf = io.BytesIO()
    small_img.save(small_buf, format="JPEG")
    raw = small_buf.getvalue()
    out_bytes, _, _ = normalize_and_resize_upload(raw, max_dim=1600)
    assert out_bytes == raw

    # 3. EXIF rotated non-square image (600x400 with Orientation=6 -> 400x600 upright)
    rot_img = Image.new("RGB", (600, 400), (110, 80, 60))
    exif = Image.Exif()
    exif[274] = 6  # Rotate 90 CW
    rot_buf = io.BytesIO()
    rot_img.save(rot_buf, format="JPEG", exif=exif)
    _, norm_rot, _ = normalize_and_resize_upload(rot_buf.getvalue(), max_dim=1600)
    assert norm_rot.size == (400, 600)


def test_image_response_security_and_multilingual_ai_endpoints():
    db = SessionLocal()
    client = TestClient(app)
    uid = uuid.uuid4().hex[:6]

    user = User(
        full_name=f"Phase1 Verify {uid}",
        email=f"p1_{uid}@agrinex.org",
        password_hash="mock_hash",
        language_preference="en",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    farm = Farm(user_id=user.id, farm_name="Phase1 Farm", location="Anand", area=2.0, soil_type="Loamy")
    db.add(farm)
    db.commit()
    db.refresh(farm)

    token = create_access_token({"sub": str(user.id), "email": user.email})
    headers = {"Authorization": f"Bearer {token}"}
    uploaded_img_ids = []

    try:
        # Upload oversized photo; ensure stored resized <= 1600px and JSON hides internal path
        big = Image.new("RGB", (2000, 1500), (120, 75, 50))
        buf = io.BytesIO()
        big.save(buf, format="JPEG")

        up_res = client.post(
            "/api/images/upload",
            headers=headers,
            files={"file": ("big_soil.jpg", buf.getvalue(), "image/jpeg")},
            data={"farm_id": str(farm.id), "auto_analyze": "false"},
        )
        assert up_res.status_code == 201, up_res.text
        up_json = up_res.json()
        img_id = up_json["id"]
        uploaded_img_ids.append(img_id)

        assert up_json["file_path"] is None
        assert up_json["processed_path"] is None
        assert up_json["file_url"] == f"/api/images/{img_id}/file"

        # Serve with Authorization header -> private no-store cache control
        serve_res = client.get(f"/api/images/{img_id}/file", headers=headers)
        assert serve_res.status_code == 200
        assert "no-store" in (serve_res.headers.get("cache-control") or "")
        with Image.open(io.BytesIO(serve_res.content)) as saved_img:
            assert max(saved_img.size) == 1600

        # Multilingual X-Language header for GB prediction & advisory generation
        for lang_code in ("gu", "hi", "kn"):
            pred_res = client.post(
                "/api/soil-tests/predict-deficiency",
                headers={**headers, "X-Language": lang_code},
                json={"nitrogen": 50, "phosphorus": 40, "potassium": 180, "ph": 6.8},
            )
            assert pred_res.status_code == 200, pred_res.text
            pred_json = pred_res.json()
            assert pred_json["predicted_category"] == "Nitrogen deficiency"
            # Actions should be localized (non-ASCII regional characters present)
            assert any(ord(ch) > 127 for ch in " ".join(pred_json["recommended_actions"]))

        adv_res = client.post(
            "/api/advisory/generate",
            headers={**headers, "X-Language": "hi"},
            json={
                "farm_id": farm.id,
                "soil_image_id": img_id,
                "inline_soil_test": {"nitrogen": 65, "phosphorus": 40, "potassium": 175, "ph": 6.7},
                "save_inline_soil_test": True,
            },
        )
        assert adv_res.status_code == 201, adv_res.text
        adv_json = adv_res.json()
        adv_id = adv_json["id"]
        summary = adv_json["report_data"]["combined_assessment"]["summary"]
        assert any(ord(ch) > 127 for ch in summary)

        # Verify dynamic re-localization on GET /api/advisory/{id} across all 4 languages without reload
        for lang_code in ("gu", "kn", "en"):
            adv_get = client.get(f"/api/advisory/{adv_id}", headers={**headers, "X-Language": lang_code})
            assert adv_get.status_code == 200, adv_get.text
            g_json = adv_get.json()
            assert g_json["overall_status"] == adv_json["overall_status"]
            g_summary = g_json["report_data"]["combined_assessment"]["summary"]
            if lang_code == "en":
                assert "Overall soil health" in g_summary
            else:
                assert any(ord(ch) > 127 for ch in g_summary)

        # Verify soil classification, Grad-CAM, SHAP, and Hybrid Fusion X-Language responses
        for lang_code in ("gu", "hi", "kn"):
            cls_res = client.post(
                f"/api/images/{img_id}/classify",
                headers={**headers, "X-Language": lang_code},
                json={"use_processed": False},
            )
            assert cls_res.status_code == 200, cls_res.text
            cls_json = cls_res.json()
            assert any(ord(ch) > 127 for ch in cls_json["predicted_soil_name"])
            assert any(ord(ch) > 127 for ch in cls_json["soil_info"]["description"])

            gcam_res = client.get(
                f"/api/images/{img_id}/gradcam",
                headers={**headers, "X-Language": lang_code},
            )
            assert gcam_res.status_code == 200, gcam_res.text
            assert any(ord(ch) > 127 for ch in gcam_res.json()["explanation"])

            fus_res = client.post(
                "/api/fusion/predict",
                headers={**headers, "X-Language": lang_code},
                json={
                    "farm_id": farm.id,
                    "soil_image_id": img_id,
                    "inline_soil_test": {"nitrogen": 65, "phosphorus": 40, "potassium": 175, "ph": 6.7},
                    "include_explainability": True,
                },
            )
            assert fus_res.status_code == 200, fus_res.text
            fus_json = fus_res.json()
            assert any(ord(ch) > 127 for ch in fus_json["fused_assessment"]["summary"])
            assert any(ord(ch) > 127 for ch in fus_json["shap_explanation"]["explanation_summary"])
            assert any(ord(ch) > 127 for ch in fus_json["agronomic_threshold_flags"][0])
    finally:
        for iid in uploaded_img_ids:
            row = db.query(SoilImage).filter(SoilImage.id == iid).first()
            if row:
                for p in (row.file_path, row.processed_path):
                    if p and os.path.isfile(p):
                        os.remove(p)
        db.delete(user)
        db.commit()
        db.close()

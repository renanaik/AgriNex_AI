"""
Phase 2 End-to-End & Unit Tests:
1. Historical Soil Degradation Trend Analysis (including < 2 tests and degrading curves)
2. Quantitative Fertilizer Dosage & 3-Stage Application Schedule Calculator
3. Authenticated ReportLab Binary PDF Downloads (SoilTest PDF & Advisory PDF + isolation)
4. Sarvam AI Regional TTS (en/gu/hi/kn mapping, missing key 503 guard, caching with mocked upstream)
5. Secure Local & AWS S3 Storage Abstraction (ownership, redaction, mocked S3 upload/read/signed-url)
"""

import base64
from datetime import datetime, timedelta, timezone
import io
import os
import re
import uuid
import zlib
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from PIL import Image

from auth import create_access_token, hash_password
import config
from database import SessionLocal
from degradation_service import analyze_soil_degradation
from fertilizer_calculator import calculate_fertilizer_schedule
from main import app
from models import Farm, SoilAdvisory, SoilImage, SoilTest, User
import sarvam_tts_service

client = TestClient(app)


def _create_user_and_farm(db, suffix: str):
    user = User(
        email=f"phase2_{suffix}_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("TestPass123!"),
        full_name=f"Farmer {suffix}",
        language_preference="en",
    )
    db.add(user)
    db.flush()
    farm = Farm(
        user_id=user.id,
        farm_name=f"AgriNex Field {suffix}",
        field_name="Plot North",
        location="Anand, Gujarat",
        area=2.5,
        soil_type="Alluvial",
    )
    db.add(farm)
    db.flush()
    token = create_access_token({"sub": str(user.id)})
    headers = {"Authorization": f"Bearer {token}"}
    return user, farm, headers


def test_historical_soil_degradation_analysis():
    db = SessionLocal()
    user_a, farm_a, headers_a = _create_user_and_farm(db, "deg_a")
    user_b, _, headers_b = _create_user_and_farm(db, "deg_b")
    db.commit()

    try:
        # 0 tests -> insufficient data
        empty_res = client.get(f"/api/farms/{farm_a.id}/history", headers=headers_a)
        assert empty_res.status_code == 200, empty_res.text
        deg0 = empty_res.json()["degradation_analysis"]
        assert deg0["has_sufficient_data"] is False
        assert deg0["status"] == "insufficient_data"

        # 1 test -> insufficient data
        t0 = datetime.now(timezone.utc) - timedelta(days=120)
        st1 = SoilTest(
            user_id=user_a.id,
            farm_id=farm_a.id,
            nitrogen=120.0,
            phosphorus=32.0,
            potassium=165.0,
            ph=6.7,
            organic_matter=1.8,
            moisture=28.0,
            status="Healthy",
            tested_at=t0,
        )
        db.add(st1)
        db.commit()

        one_res = client.get(f"/api/farms/{farm_a.id}/history", headers=headers_a)
        assert one_res.status_code == 200
        deg1 = one_res.json()["degradation_analysis"]
        assert deg1["has_sufficient_data"] is False
        assert deg1["test_count"] == 1

        # Add 2 more degrading records chronologically
        st2 = SoilTest(
            user_id=user_a.id,
            farm_id=farm_a.id,
            nitrogen=92.0,
            phosphorus=24.0,
            potassium=135.0,
            ph=6.1,
            organic_matter=1.2,
            moisture=20.0,
            status="Needs Attention",
            tested_at=t0 + timedelta(days=60),
        )
        st3 = SoilTest(
            user_id=user_a.id,
            farm_id=farm_a.id,
            nitrogen=58.0,
            phosphorus=12.0,
            potassium=90.0,
            ph=5.4,
            organic_matter=0.7,
            moisture=12.0,
            status="Poor",
            tested_at=t0 + timedelta(days=118),
        )
        db.add_all([st2, st3])
        db.commit()

        hist_res = client.get(f"/api/farms/{farm_a.id}/history", headers=headers_a)
        assert hist_res.status_code == 200
        deg = hist_res.json()["degradation_analysis"]
        assert deg["has_sufficient_data"] is True
        assert deg["test_count"] == 3
        assert deg["status"] == "degrading"
        assert deg["parameters"]["nitrogen"]["trend"] == "decreasing"
        assert deg["parameters"]["nitrogen"]["delta"] == -62.0
        assert deg["parameters"]["organic_matter"]["risk_level"] == "concern"
        assert any(a["code"] == "ph_acidification_drift" for a in deg["alerts"])
        assert len(deg["series"]) == 3

        # User B isolation
        iso_res = client.get(f"/api/farms/{farm_a.id}/history", headers=headers_b)
        assert iso_res.status_code == 404
    finally:
        db.delete(user_a)
        db.delete(user_b)
        db.commit()
        db.close()

    # Verify unit helper directly with stable values
    stable = analyze_soil_degradation([
        {"id": 1, "tested_at": "2026-01-01T00:00:00Z", "nitrogen": 120, "phosphorus": 35, "potassium": 160, "ph": 6.8, "organic_matter": 1.6, "moisture": 25},
        {"id": 2, "tested_at": "2026-02-01T00:00:00Z", "nitrogen": 121, "phosphorus": 35, "potassium": 159, "ph": 6.8, "organic_matter": 1.6, "moisture": 25},
    ])
    assert stable["status"] == "stable"
    assert stable["alerts"] == []


def test_fertilizer_dosage_calculator_and_endpoint():
    # Missing NPK -> honest ready=False response without inventing quantities
    missing = calculate_fertilizer_schedule({"nitrogen": 60, "phosphorus": None, "potassium": 120, "ph": 6.8})
    assert missing["ready"] is False
    assert "phosphorus" in missing["missing_inputs"]

    # Valid wheat + 2.5 acre calculation
    wheat = calculate_fertilizer_schedule(
        {"nitrogen": 55, "phosphorus": 14, "potassium": 90, "ph": 5.3, "organic_matter": 0.65},
        crop_name="Wheat (ઘઉં)",
        area_acres=2.5,
        irrigation_available="Yes",
    )
    assert wheat["ready"] is True
    assert wheat["area_provided"] is True
    assert wheat["total_for_farm"]["area_acres"] == 2.5
    assert wheat["products_per_acre"]["urea_kg_acre"] > 0
    assert wheat["products_per_acre"]["dap_kg_acre"] > 0
    assert len(wheat["application_schedule"]) == 3
    assert any("Lime" in a["name"] for a in wheat["amendments"])
    assert "Krishi Vigyan Kendra" in wheat["disclaimer"]

    # Legume (Groundnut): starter N only at basal; 0 top-dress Urea in stage 2 & 3
    legume = calculate_fertilizer_schedule(
        {"nitrogen": 55, "phosphorus": 18, "potassium": 110, "ph": 6.8},
        crop_name="Groundnut (મગફળી)",
        area_acres=2.0,
    )
    assert legume["application_schedule"][1]["per_acre"]["urea_kg"] == 0.0
    assert legume["application_schedule"][2]["per_acre"]["urea_kg"] == 0.0

    # API endpoint test + ownership enforcement
    db = SessionLocal()
    user_a, farm_a, headers_a = _create_user_and_farm(db, "fert_a")
    user_b, _, headers_b = _create_user_and_farm(db, "fert_b")
    st = SoilTest(
        user_id=user_a.id,
        farm_id=farm_a.id,
        nitrogen=60.0,
        phosphorus=16.0,
        potassium=95.0,
        ph=6.9,
        organic_matter=1.1,
        moisture=22.0,
        status="Needs Attention",
    )
    db.add(st)
    db.commit()
    db.refresh(st)

    try:
        res = client.post(
            "/api/advisory/fertilizer-plan",
            headers=headers_a,
            json={"soil_test_id": st.id, "crop_name": "Wheat (ઘઉં)"},
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["ready"] is True
        assert body["total_for_farm"]["area_acres"] == 2.5

        other_res = client.post(
            "/api/advisory/fertilizer-plan",
            headers=headers_b,
            json={"soil_test_id": st.id, "crop_name": "Wheat (ઘઉં)"},
        )
        assert other_res.status_code == 404
    finally:
        db.delete(user_a)
        db.delete(user_b)
        db.commit()
        db.close()


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    """Decode ReportLab ASCII85 + FlateDecode streams inside PDF bytes to verify rendered text."""
    chunks = []
    for m in re.finditer(rb"stream[\r\n]+(.*?)endstream", pdf_bytes, flags=re.DOTALL):
        raw = m.group(1).strip()
        try:
            a85_body = raw[:-2] if raw.endswith(b"~>") else raw
            decoded = base64.a85decode(a85_body)
            chunks.append(zlib.decompress(decoded).decode("latin-1", errors="ignore"))
        except Exception:
            try:
                chunks.append(zlib.decompress(raw).decode("latin-1", errors="ignore"))
            except Exception:
                chunks.append(raw.decode("latin-1", errors="ignore"))
    return "\n".join(chunks)


def test_pdf_downloads_and_ownership_isolation():
    db = SessionLocal()
    user_a, farm_a, headers_a = _create_user_and_farm(db, "pdf_a")
    user_b, _, headers_b = _create_user_and_farm(db, "pdf_b")
    db.commit()

    uploaded_files = []
    try:
        img = Image.new("RGB", (320, 240), (110, 75, 52))
        buf = io.BytesIO()
        img.save(buf, format="JPEG")

        up = client.post(
            "/api/images/upload",
            headers=headers_a,
            files={"file": ("soil_pdf.jpg", buf.getvalue(), "image/jpeg")},
            data={"farm_id": str(farm_a.id), "auto_analyze": "true"},
        )
        assert up.status_code == 201, up.text
        img_id = up.json()["id"]
        img_row = db.query(SoilImage).filter(SoilImage.id == img_id).first()
        if img_row:
            uploaded_files.extend([img_row.file_path, img_row.processed_path])

        # Insert 2 chronological SoilTest records so historical trend section is active
        t0 = datetime.now(timezone.utc) - timedelta(days=90)
        st_old = SoilTest(
            user_id=user_a.id,
            farm_id=farm_a.id,
            nitrogen=110.0,
            phosphorus=32.0,
            potassium=155.0,
            ph=6.8,
            organic_matter=1.7,
            moisture=28.0,
            status="Healthy",
            tested_at=t0,
        )
        st = SoilTest(
            user_id=user_a.id,
            farm_id=farm_a.id,
            soil_image_id=img_id,
            nitrogen=52.0,
            phosphorus=15.0,
            potassium=110.0,
            ph=6.0,
            organic_matter=0.9,
            moisture=24.0,
            status="Needs Attention",
            tested_at=datetime.now(timezone.utc),
        )
        db.add_all([st_old, st])
        db.commit()
        db.refresh(st)

        # Download SoilTest PDF (owner)
        pdf_res = client.get(f"/api/soil-tests/{st.id}/pdf", headers=headers_a)
        assert pdf_res.status_code == 200, pdf_res.text
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert "attachment" in pdf_res.headers.get("content-disposition", "")
        assert pdf_res.content.startswith(b"%PDF-")
        assert len(pdf_res.content) > 5000

        extracted_pdf = _extract_pdf_text(pdf_res.content)
        # Hybrid Fusion, SHAP, Grad-CAM & Historical Degradation must actually render
        assert "Hybrid Decision Tier" in extracted_pdf
        assert "Image weight:" in extracted_pdf
        assert "SHAP Nutrient Attribution" in extracted_pdf
        assert "SHAP chart unavailable" not in extracted_pdf
        assert "Historical Soil Trend" in extracted_pdf
        assert "Significant Nitrogen Depletion" in extracted_pdf

        # Non-owner blocked
        unauth_pdf = client.get(f"/api/soil-tests/{st.id}/pdf", headers=headers_b)
        assert unauth_pdf.status_code == 404

        # Generate advisory and download Advisory PDF
        adv_res = client.post(
            "/api/advisory/generate",
            headers=headers_a,
            json={"farm_id": farm_a.id, "soil_image_id": img_id, "soil_test_id": st.id},
        )
        assert adv_res.status_code == 201, adv_res.text
        adv_id = adv_res.json()["id"]

        adv_pdf = client.get(f"/api/advisory/{adv_id}/pdf", headers=headers_a)
        assert adv_pdf.status_code == 200, adv_pdf.text
        assert adv_pdf.headers["content-type"] == "application/pdf"
        assert adv_pdf.content.startswith(b"%PDF-")
        adv_extracted = _extract_pdf_text(adv_pdf.content)
        assert "SHAP chart unavailable" not in adv_extracted
        assert "Historical Soil Trend" in adv_extracted

        unauth_adv_pdf = client.get(f"/api/advisory/{adv_id}/pdf", headers=headers_b)
        assert unauth_adv_pdf.status_code == 404
    finally:
        for p in uploaded_files:
            if p and os.path.isfile(p):
                os.remove(p)
        db.delete(user_a)
        db.delete(user_b)
        db.commit()
        db.close()


def test_sarvam_tts_endpoint_states_and_caching():
    db = SessionLocal()
    user_a, _, headers_a = _create_user_and_farm(db, "tts_a")
    db.commit()

    sarvam_tts_service._AUDIO_CACHE.clear()
    try:
        # Unsupported language -> 400
        bad_lang = client.post(
            "/api/advisory/tts",
            headers=headers_a,
            json={"text": "Bonjour", "language": "fr"},
        )
        assert bad_lang.status_code == 400

        # Missing API key -> honest 503
        with patch.object(config, "SARVAM_API_KEY", ""):
            missing_key = client.post(
                "/api/advisory/tts",
                headers=headers_a,
                json={"text": "Your soil needs balanced nitrogen.", "language": "en"},
            )
            assert missing_key.status_code == 503

        # Configured API key + mocked httpx upstream -> 200 audio/wav for en/gu/hi/kn + cache dedup
        fake_wav = b"RIFF\x24\x00\x00\x00WAVEfmt "
        fake_b64 = base64.b64encode(fake_wav).decode("ascii")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"request_id": "req-1", "audios": [fake_b64]}

        with patch.object(config, "SARVAM_API_KEY", "test-sarvam-key"), patch(
            "sarvam_tts_service.httpx.post", return_value=mock_resp
        ) as mock_post:
            for lang, expected_bcp in [("en", "en-IN"), ("gu", "gu-IN"), ("hi", "hi-IN"), ("kn", "kn-IN")]:
                res = client.post(
                    "/api/advisory/tts",
                    headers=headers_a,
                    json={"text": f"Sample text {lang}", "language": lang},
                )
                assert res.status_code == 200, res.text
                assert res.headers["content-type"] == "audio/wav"
                assert res.content == fake_wav
                assert mock_post.call_args.kwargs["json"]["target_language_code"] == expected_bcp

            assert mock_post.call_count == 4

            # Exact repeat should hit backend cache and NOT invoke httpx.post again
            cached_res = client.post(
                "/api/advisory/tts",
                headers=headers_a,
                json={"text": "Sample text hi", "language": "hi"},
            )
            assert cached_res.status_code == 200
            assert mock_post.call_count == 4
    finally:
        sarvam_tts_service._AUDIO_CACHE.clear()
        db.delete(user_a)
        db.commit()
        db.close()


def test_storage_abstraction_s3_and_local():
    db = SessionLocal()
    user_a, farm_a, headers_a = _create_user_and_farm(db, "s3_a")
    user_b, _, headers_b = _create_user_and_farm(db, "s3_b")
    db.commit()

    in_mem_objects = {}
    mock_s3 = MagicMock()

    def _put_object(Bucket, Key, Body, ContentType, **kwargs):
        in_mem_objects[(Bucket, Key)] = Body
        return {}

    def _get_object(Bucket, Key):
        return {"Body": io.BytesIO(in_mem_objects[(Bucket, Key)])}

    def _head_object(Bucket, Key):
        if (Bucket, Key) not in in_mem_objects:
            raise Exception("NotFound")
        return {}

    def _gen_presigned(op, Params, ExpiresIn):
        return f"https://{Params['Bucket']}.s3.ap-south-1.amazonaws.com/{Params['Key']}?X-Amz-Expires={ExpiresIn}"

    mock_s3.put_object.side_effect = _put_object
    mock_s3.get_object.side_effect = _get_object
    mock_s3.head_object.side_effect = _head_object
    mock_s3.generate_presigned_url.side_effect = _gen_presigned
    mock_s3.delete_object.side_effect = lambda Bucket, Key: in_mem_objects.pop((Bucket, Key), None)

    try:
        img = Image.new("RGB", (240, 240), (130, 82, 55))
        buf = io.BytesIO()
        img.save(buf, format="JPEG")

        with patch.object(config, "STORAGE_BACKEND", "s3"), patch.object(
            config, "AWS_S3_BUCKET", "agrinex-test-bucket"
        ), patch("storage_service._get_s3_client", return_value=mock_s3):
            up = client.post(
                "/api/images/upload",
                headers=headers_a,
                files={"file": ("s3_soil.jpg", buf.getvalue(), "image/jpeg")},
                data={"farm_id": str(farm_a.id), "auto_analyze": "false"},
            )
            assert up.status_code == 201, up.text
            up_json = up.json()
            img_id = up_json["id"]
            assert up_json["storage_backend"] == "s3"
            assert up_json["file_path"] is None
            assert up_json["file_available"] is True

            # Owner can stream authenticated /file and fetch signed URL
            stream_res = client.get(f"/api/images/{img_id}/file", headers=headers_a)
            assert stream_res.status_code == 200
            assert len(stream_res.content) > 100

            signed_res = client.get(f"/api/images/{img_id}/signed-url", headers=headers_a)
            assert signed_res.status_code == 200
            s_json = signed_res.json()
            assert s_json["signed"] is True
            assert "agrinex-test-bucket.s3" in s_json["url"]

            # Non-owner gets 404 on both /file and /signed-url
            assert client.get(f"/api/images/{img_id}/file", headers=headers_b).status_code == 404
            assert client.get(f"/api/images/{img_id}/signed-url", headers=headers_b).status_code == 404

            # Secondary classifier endpoint respects S3 storage for both existing ID and direct upload
            cls_id_res = client.post(
                "/api/soil/classify-image",
                headers=headers_a,
                data={"soil_image_id": str(img_id)},
            )
            assert cls_id_res.status_code == 200, cls_id_res.text
            assert cls_id_res.json()["predicted_soil"]

            cls_up_res = client.post(
                "/api/soil/classify-image",
                headers=headers_a,
                files={"file": ("direct_s3.jpg", buf.getvalue(), "image/jpeg")},
                data={"farm_id": str(farm_a.id)},
            )
            assert cls_up_res.status_code == 200, cls_up_res.text
            img2_id = cls_up_res.json()["soil_image_id"]
            assert img2_id is not None

            # Clean delete removes S3 objects
            assert client.delete(f"/api/images/{img_id}", headers=headers_a).status_code == 200
            assert client.delete(f"/api/images/{img2_id}", headers=headers_a).status_code == 200
            assert len(in_mem_objects) == 0
    finally:
        db.delete(user_a)
        db.delete(user_b)
        db.commit()
        db.close()


def test_regional_localization_fertilizer_degradation_pdf_and_errors():
    db = SessionLocal()
    user_a, farm_a, headers_a = _create_user_and_farm(db, "i18n_p3")
    t0 = datetime.now(timezone.utc) - timedelta(days=90)
    st1 = SoilTest(
        user_id=user_a.id,
        farm_id=farm_a.id,
        nitrogen=120.0,
        phosphorus=32.0,
        potassium=160.0,
        ph=6.8,
        organic_matter=1.8,
        moisture=26.0,
        status="Healthy",
        tested_at=t0,
    )
    st2 = SoilTest(
        user_id=user_a.id,
        farm_id=farm_a.id,
        nitrogen=55.0,
        phosphorus=14.0,
        potassium=90.0,
        ph=5.4,
        organic_matter=0.7,
        moisture=14.0,
        status="Poor",
        tested_at=datetime.now(timezone.utc),
    )
    db.add_all([st1, st2])
    db.commit()
    db.refresh(st2)

    try:
        for lang_code in ("gu", "hi", "kn"):
            # Fertilizer plan localization (stages + disclaimer localized, numbers untouched)
            f_res = client.post(
                "/api/advisory/fertilizer-plan",
                headers={**headers_a, "X-Language": lang_code},
                json={"soil_test_id": st2.id, "crop_name": "Wheat (ઘઉં)"},
            )
            assert f_res.status_code == 200, f_res.text
            f_json = f_res.json()
            assert f_json["ready"] is True
            assert any(ord(c) > 127 for c in f_json["application_schedule"][0]["stage"])
            assert any(ord(c) > 127 for c in f_json["disclaimer"])

            # Degradation analysis localization
            h_res = client.get(
                f"/api/farms/{farm_a.id}/history",
                headers={**headers_a, "X-Language": lang_code},
            )
            assert h_res.status_code == 200, h_res.text
            deg = h_res.json()["degradation_analysis"]
            assert deg["status"] == "degrading"  # canonical status preserved
            assert any(ord(c) > 127 for c in deg["summary"])
            assert any(ord(c) > 127 for c in deg["alerts"][0]["title"])

            # Localized HTTPException detail (missing farm -> 404 translated)
            err_res = client.get(
                "/api/farms/9999999",
                headers={**headers_a, "X-Language": lang_code},
            )
            assert err_res.status_code == 404
            assert any(ord(c) > 127 for c in err_res.json()["detail"])

        # Localized binary PDF (Hindi) generates cleanly without font exceptions
        hi_pdf = client.get(
            f"/api/soil-tests/{st2.id}/pdf",
            headers={**headers_a, "X-Language": "hi"},
        )
        assert hi_pdf.status_code == 200, hi_pdf.text
        assert hi_pdf.content.startswith(b"%PDF-")
        assert len(hi_pdf.content) > 5000
    finally:
        db.delete(user_a)
        db.commit()
        db.close()

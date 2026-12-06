"""
Automated End-to-End & Service Tests for AgriNex Hybrid Fusion, Grad-CAM & SHAP Explainability.
Covers:
  1. Hybrid fusion with both image + structured soil test inputs
  2. Single-modality safe fallback (image-only & soil-test-only without fabrication)
  3. Grad-CAM generation, spatial dimensions, layer validation, & inference invariance
  4. SHAP multi-class decomposition across all 5 nutrient deficiency categories & additivity
  5. Strict JWT authentication, farmer ownership isolation, error handling & no path leakage
"""

import io
import uuid
import numpy as np
import cv2
from PIL import Image
from fastapi.testclient import TestClient

from main import app
from database import SessionLocal
from models import User, Farm, SoilTest, SoilImage
from auth import create_access_token
from explainability_gradcam import gradcam_service
from explainability_shap import shap_explainer_service
from soil_classifier import classifier_service


def _make_soil_image_bytes(width=360, height=240, bgr_color=(45, 75, 115), ext="PNG"):
    arr = np.full((height, width, 3), bgr_color, dtype=np.uint8)
    rng = np.random.default_rng(7)
    noise = rng.integers(0, 35, (height, width, 3), dtype=np.uint8)
    arr = cv2.add(arr, noise)
    cv2.circle(arr, (width // 2, height // 2), min(width, height) // 4, (200, 140, 90), -1)
    buf = io.BytesIO()
    Image.fromarray(cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)).save(buf, format=ext)
    return buf.getvalue()


def _assert_no_internal_paths(payload_text: str):
    forbidden = ("/uploads/", "/processed/", ".pth", ".joblib", "file_path", "processed_path")
    for token in forbidden:
        assert token not in payload_text, f"Sensitive path fragment '{token}' leaked in response: {payload_text[:250]}"


def test_shap_all_five_classes_and_mapping():
    """Verify exact SHAP class-to-explanation mapping, 6 features, & additivity across all 5 classes."""
    class_inputs = {
        "Nitrogen deficiency": {
            "nitrogen": 42.0, "phosphorus": 40.0, "potassium": 185.0,
            "ph": 6.6, "organic_matter": 1.2, "moisture": 25.0,
        },
        "Phosphorus deficiency": {
            "nitrogen": 165.0, "phosphorus": 9.0, "potassium": 180.0,
            "ph": 5.2, "organic_matter": 2.0, "moisture": 26.0,
        },
        "Potassium deficiency": {
            "nitrogen": 165.0, "phosphorus": 42.0, "potassium": 52.0,
            "ph": 6.7, "organic_matter": 2.1, "moisture": 18.0,
        },
        "Multiple nutrient deficiencies": {
            "nitrogen": 35.0, "phosphorus": 10.0, "potassium": 60.0,
            "ph": 5.0, "organic_matter": 0.9, "moisture": 13.0,
        },
        "No major nutrient deficiency": {
            "nitrogen": 195.0, "phosphorus": 52.0, "potassium": 230.0,
            "ph": 6.9, "organic_matter": 3.2, "moisture": 32.0,
        },
    }

    seen_predictions = set()
    expected_features = {"nitrogen", "phosphorus", "potassium", "ph", "organic_matter", "moisture"}

    for expected_cls, readings in class_inputs.items():
        res = shap_explainer_service.explain_prediction(readings, include_chart=True)
        assert res["predicted_category"] == expected_cls
        assert res["explained_class"] == res["predicted_category"]
        seen_predictions.add(res["predicted_category"])

        contribs = res["feature_contributions"]
        assert len(contribs) == 6
        assert {c["feature"] for c in contribs} == expected_features
        assert res["strongest_feature"] == contribs[0]["feature"]
        assert res["additivity_delta"] < 1e-4
        assert len(res["top_positive_features"]) >= 1
        assert res["chart_image_base64"] and res["chart_image_base64"].startswith("data:image/png;base64,")
        assert "not necessarily biological" in res["causal_disclaimer"].lower()

    assert seen_predictions == set(class_inputs.keys())

    # Optional missing parameters handled cleanly without fabrication
    partial_res = shap_explainer_service.explain_prediction(
        {"nitrogen": 45.0, "phosphorus": 40.0, "potassium": 180.0, "ph": 6.6, "organic_matter": None, "moisture": None},
        include_chart=False,
    )
    assert set(partial_res["imputed_features"]) == {"organic_matter", "moisture"}
    assert partial_res["additivity_delta"] < 1e-4


def test_gradcam_generation_dimensions_and_invariance():
    """Verify Grad-CAM dimensions match original image and do not mutate classifier inference."""
    raw_bytes = _make_soil_image_bytes(width=360, height=240)
    pil_img = Image.open(io.BytesIO(raw_bytes))

    before = classifier_service.classify_image(pil_img)
    g_res = gradcam_service.generate_gradcam_from_pil(pil_img)
    after = classifier_service.classify_image(pil_img)

    assert g_res["target_layer"] == "features[12]"
    assert g_res["feature_map_shape"] == [576, 7, 7]
    assert g_res["image_width"] == 360 and g_res["image_height"] == 240
    assert g_res["overlay_width"] == 360 and g_res["overlay_height"] == 240
    assert g_res["target_class"] == before["predicted_soil"]
    assert len(g_res["png_bytes"]) > 0
    assert g_res["overlay_image_base64"].startswith("data:image/png;base64,")
    assert "Highlighted regions" in g_res["explanation"]

    # Decode PNG overlay and verify exact pixel dimensions
    overlay_pil = Image.open(io.BytesIO(g_res["png_bytes"]))
    assert overlay_pil.size == (360, 240)

    # Prediction & weights remain identical after Grad-CAM
    assert before["predicted_soil"] == after["predicted_soil"]
    assert abs(before["confidence"] - after["confidence"]) < 1e-6


def test_hybrid_fusion_and_xai_api_endpoints_e2e():
    """End-to-end API integration test for Fusion, Grad-CAM, SHAP, Auth, and Error Handling."""
    db = SessionLocal()
    client = TestClient(app)
    uid = uuid.uuid4().hex[:6]

    user_a = None
    user_b = None
    created_img_ids = []

    try:
        user_a = User(
            full_name="Farmer A XAI",
            email=f"farmer_a_xai_{uid}@agrinex.org",
            password_hash="hashed_pw",
        )
        user_b = User(
            full_name="Farmer B XAI",
            email=f"farmer_b_xai_{uid}@agrinex.org",
            password_hash="hashed_pw",
        )
        db.add_all([user_a, user_b])
        db.commit()
        db.refresh(user_a)
        db.refresh(user_b)

        farm_a = Farm(user_id=user_a.id, farm_name="XAI Farm A", location="Anand", area=3.0)
        farm_a2 = Farm(user_id=user_a.id, farm_name="XAI Farm A2", location="Surat", area=2.0)
        farm_b = Farm(user_id=user_b.id, farm_name="XAI Farm B", location="Rajkot", area=4.0)
        db.add_all([farm_a, farm_a2, farm_b])
        db.commit()
        db.refresh(farm_a)
        db.refresh(farm_a2)
        db.refresh(farm_b)

        test_a = SoilTest(
            user_id=user_a.id,
            farm_id=farm_a.id,
            nitrogen=42.0,
            phosphorus=12.0,
            potassium=165.0,
            ph=5.3,
            organic_matter=1.1,
            moisture=18.0,
            status="Poor",
        )
        db.add(test_a)
        db.commit()
        db.refresh(test_a)

        token_a = create_access_token({"sub": str(user_a.id)})
        token_b = create_access_token({"sub": str(user_b.id)})
        headers_a = {"Authorization": f"Bearer {token_a}"}
        headers_b = {"Authorization": f"Bearer {token_b}"}

        # Upload soil image for Farmer A
        img_bytes = _make_soil_image_bytes(width=320, height=240, ext="PNG")
        up_res = client.post(
            "/api/images/upload",
            headers=headers_a,
            files={"file": ("xai_soil.png", img_bytes, "image/png")},
            data={"farm_id": str(farm_a.id), "soil_test_id": str(test_a.id)},
        )
        assert up_res.status_code == 201
        img_id = up_res.json()["id"]
        created_img_ids.append(img_id)

        # 1. Grad-CAM JSON & binary PNG endpoints
        g_json = client.get(f"/api/images/{img_id}/gradcam", headers=headers_a)
        assert g_json.status_code == 200
        _assert_no_internal_paths(g_json.text)
        gd = g_json.json()
        assert gd["soil_image_id"] == img_id
        assert gd["target_layer"] == "features[12]"
        assert gd["overlay_width"] == 320 and gd["overlay_height"] == 240

        g_png = client.get(f"/api/images/{img_id}/gradcam/image?token={token_a}")
        assert g_png.status_code == 200
        assert g_png.headers["content-type"] == "image/png"
        assert Image.open(io.BytesIO(g_png.content)).size == (320, 240)

        # Invalid target class returns 422 cleanly
        g_bad_cls = client.get(f"/api/images/{img_id}/gradcam?target_class=Fake_Soil", headers=headers_a)
        assert g_bad_cls.status_code == 422

        # 2. SHAP GET & POST endpoints
        s_get = client.get(f"/api/soil-tests/{test_a.id}/shap", headers=headers_a)
        assert s_get.status_code == 200
        _assert_no_internal_paths(s_get.text)
        sd = s_get.json()
        assert sd["soil_test_id"] == test_a.id
        assert sd["predicted_category"] == "Multiple nutrient deficiencies"
        assert sd["explained_class"] == "Multiple nutrient deficiencies"
        assert len(sd["feature_contributions"]) == 6

        s_post = client.post(
            "/api/soil-tests/explain-shap",
            headers=headers_a,
            json={"nitrogen": 195.0, "phosphorus": 52.0, "potassium": 230.0, "ph": 6.9, "organic_matter": 3.2, "moisture": 32.0},
        )
        assert s_post.status_code == 200
        assert s_post.json()["predicted_category"] == "No major nutrient deficiency"
        assert s_post.json()["explained_class"] == "No major nutrient deficiency"

        # 3. Hybrid Fusion — Both Inputs (with explainability)
        f_both = client.post(
            "/api/fusion/predict",
            headers=headers_a,
            json={
                "farm_id": farm_a.id,
                "soil_image_id": img_id,
                "soil_test_id": test_a.id,
                "include_explainability": True,
            },
        )
        assert f_both.status_code == 200
        _assert_no_internal_paths(f_both.text)
        fb = f_both.json()
        assert fb["mode"] == "hybrid"
        assert fb["modalities_used"] == ["image", "soil_test"]
        assert fb["predicted_soil_type"] is not None
        assert fb["predicted_nutrient_category"] == "Multiple nutrient deficiencies"
        assert fb["image_confidence"] is not None and fb["nutrient_confidence"] is not None
        assert fb["gradcam"] is not None and fb["shap_explanation"] is not None
        assert "not a" in fb["fused_assessment"]["scientific_validation_note"].lower() or "not accuracy-validated" in fb["fused_assessment"]["scientific_validation_note"].lower()
        weights = fb["fused_assessment"]["modality_contributions"]
        assert abs(weights["image_weight"] + weights["structured_weight"] - 1.0) < 0.01

        # 4. Hybrid Fusion — Image Only (no fabricated nutrient prediction)
        f_img = client.post(
            "/api/fusion/predict",
            headers=headers_a,
            json={"soil_image_id": img_id},
        )
        assert f_img.status_code == 200
        fi = f_img.json()
        assert fi["mode"] == "image_only"
        assert fi["predicted_soil_type"] is not None
        assert fi["predicted_nutrient_category"] is None
        assert fi["nutrient_confidence"] is None
        assert fi["nutrient_probabilities"] is None

        # 5. Hybrid Fusion — Structured Soil Test Only (no fabricated image prediction)
        f_st = client.post(
            "/api/fusion/predict",
            headers=headers_a,
            json={"soil_test_id": test_a.id},
        )
        assert f_st.status_code == 200
        fs = f_st.json()
        assert fs["mode"] == "soil_test_only"
        assert fs["predicted_soil_type"] is None
        assert fs["image_confidence"] is None
        assert fs["predicted_nutrient_category"] == "Multiple nutrient deficiencies"

        # 6. Authentication, Ownership Isolation, Validation & Error Handling
        # Missing Authorization header rejected (422 per get_current_user convention); invalid token rejected (401)
        assert client.get(f"/api/images/{img_id}/gradcam").status_code == 422
        assert client.get(f"/api/images/{img_id}/gradcam", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401
        assert client.get(f"/api/images/{img_id}/gradcam/image").status_code == 401
        assert client.get(f"/api/soil-tests/{test_a.id}/shap").status_code == 422
        assert client.get(f"/api/soil-tests/{test_a.id}/shap", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401
        assert client.post("/api/fusion/predict", json={"soil_image_id": img_id}).status_code == 422
        assert client.post("/api/fusion/predict", headers={"Authorization": "Bearer invalid.jwt.token"}, json={"soil_image_id": img_id}).status_code == 401

        # Cross-farmer isolation (404)
        assert client.get(f"/api/images/{img_id}/gradcam", headers=headers_b).status_code == 404
        assert client.get(f"/api/images/{img_id}/gradcam/image?token={token_b}").status_code == 404
        assert client.get(f"/api/soil-tests/{test_a.id}/shap", headers=headers_b).status_code == 404
        assert client.post("/api/fusion/predict", headers=headers_b, json={"soil_image_id": img_id}).status_code == 404
        assert client.post("/api/fusion/predict", headers=headers_b, json={"soil_test_id": test_a.id}).status_code == 404

        # Cross-farm mismatch (400)
        assert client.post(
            "/api/fusion/predict",
            headers=headers_a,
            json={"farm_id": farm_a2.id, "soil_image_id": img_id},
        ).status_code == 400

        # Empty/invalid inputs (422)
        assert client.post("/api/fusion/predict", headers=headers_a, json={}).status_code == 422
        assert client.post("/api/soil-tests/explain-shap", headers=headers_a, json={"ph": 25.0}).status_code == 422
        assert client.post("/api/soil-tests/explain-shap", headers=headers_a, json={}).status_code == 422

    finally:
        for iid in created_img_ids:
            img_row = db.query(SoilImage).filter(SoilImage.id == iid).first()
            if img_row:
                import os
                if img_row.file_path and os.path.exists(img_row.file_path):
                    os.remove(img_row.file_path)
                if img_row.processed_path and os.path.exists(img_row.processed_path):
                    os.remove(img_row.processed_path)
        for usr in (user_a, user_b):
            if usr is not None:
                db.delete(usr)
        db.commit()
        db.close()

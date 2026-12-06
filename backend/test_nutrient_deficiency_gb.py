"""
Tests for Gradient Boosting Nutrient Deficiency Model:
1. Leak-free training & evaluation pipeline (`train_nutrient_deficiency_gb.py`)
2. Inference accuracy across all 5 nutrient deficiency categories + missing value imputation
3. Input validation (rejecting invalid ranges, NaN, empty payloads, unauthenticated requests)
4. API integration with PostgreSQL (`/api/soil-tests/predict-deficiency`, `/api/soil-tests/`,
   `/api/farms/{id}/history`, `/api/advisory/generate`, `/api/soil-tests/deficiency-model-info`)
"""

import os
import tempfile
import uuid

from fastapi.testclient import TestClient

from auth import create_access_token
from database import SessionLocal
from main import app
from models import Farm, SoilTest, User
from nutrient_classifier import NutrientDeficiencyService, nutrient_classifier_service
from train_nutrient_deficiency_gb import (
    DEFICIENCY_CLASSES,
    assign_agronomic_label,
    train_and_evaluate,
)


def test_agronomic_threshold_labeling():
    assert assign_agronomic_label(60.0, 40.0, 180.0) == "Nitrogen deficiency"
    assert assign_agronomic_label(140.0, 12.0, 180.0) == "Phosphorus deficiency"
    assert assign_agronomic_label(140.0, 40.0, 80.0) == "Potassium deficiency"
    assert assign_agronomic_label(50.0, 10.0, 180.0) == "Multiple nutrient deficiencies"
    assert assign_agronomic_label(150.0, 40.0, 200.0) == "No major nutrient deficiency"


def test_training_pipeline_and_evaluation_metrics():
    with tempfile.TemporaryDirectory() as tmp_dir:
        model_path = os.path.join(tmp_dir, "gb_test.joblib")
        metrics_path = os.path.join(tmp_dir, "gb_metrics.json")

        result = train_and_evaluate(
            model_path=model_path,
            metrics_path=metrics_path,
            samples_per_class=80,
            test_size=0.25,
            random_state=42,
            check_db=False,
        )

        assert os.path.isfile(model_path)
        assert os.path.isfile(metrics_path)
        assert result["dataset"]["total_samples"] == 400
        assert result["dataset"]["train_samples"] == 300
        assert result["dataset"]["test_samples"] == 100

        ev = result["evaluation"]
        assert ev["accuracy"] >= 0.90
        assert ev["macro_precision"] >= 0.90
        assert ev["macro_recall"] >= 0.90
        assert ev["macro_f1"] >= 0.90
        assert len(ev["confusion_matrix"]) == len(DEFICIENCY_CLASSES)
        assert sum(sum(row) for row in ev["confusion_matrix"]) == 100

        svc = NutrientDeficiencyService(model_path=model_path, metrics_path=metrics_path)
        assert svc.is_loaded


def test_model_predictions_all_categories_and_missing_values():
    assert nutrient_classifier_service.is_loaded, "Saved GB model must be loaded"

    cases = [
        ({"nitrogen": 45, "phosphorus": 40, "potassium": 190, "ph": 6.8, "organic_matter": 1.2, "moisture": 24}, "Nitrogen deficiency"),
        ({"nitrogen": 160, "phosphorus": 10, "potassium": 190, "ph": 5.2, "organic_matter": 2.2, "moisture": 25}, "Phosphorus deficiency"),
        ({"nitrogen": 160, "phosphorus": 40, "potassium": 65, "ph": 6.7, "organic_matter": 2.1, "moisture": 20}, "Potassium deficiency"),
        ({"nitrogen": 40, "phosphorus": 10, "potassium": 70, "ph": 5.0, "organic_matter": 0.8, "moisture": 10}, "Multiple nutrient deficiencies"),
        ({"nitrogen": 180, "phosphorus": 45, "potassium": 210, "ph": 6.9, "organic_matter": 3.2, "moisture": 30}, "No major nutrient deficiency"),
    ]
    for payload, expected in cases:
        out = nutrient_classifier_service.predict_deficiency(payload)
        assert out["predicted_category"] == expected
        assert 0.0 < out["confidence"] <= 100.0
        assert abs(sum(out["probabilities"].values()) - 100.0) <= 0.2

    # Test missing optional parameters (handled by SimpleImputer inside pipeline)
    missing_opt = nutrient_classifier_service.predict_deficiency(
        {"nitrogen": 55, "phosphorus": 42, "potassium": 185, "ph": 6.5, "organic_matter": None, "moisture": None}
    )
    assert missing_opt["predicted_category"] == "Nitrogen deficiency"
    assert set(missing_opt["imputed_features"]) == {"organic_matter", "moisture"}


def test_service_invalid_inputs():
    for bad in [
        {},
        {"nitrogen": None, "phosphorus": None, "potassium": None, "ph": None},
        {"nitrogen": -5, "phosphorus": 30, "potassium": 150, "ph": 6.5},
        {"nitrogen": 120, "phosphorus": 30, "potassium": 150, "ph": 16.5},
        {"nitrogen": float("inf"), "phosphorus": 30, "potassium": 150, "ph": 6.5},
        {"nitrogen": "abc", "phosphorus": 30, "potassium": 150, "ph": 6.5},
    ]:
        try:
            nutrient_classifier_service.predict_deficiency(bad)
            assert False, f"Expected ValueError for {bad}"
        except ValueError:
            pass


def test_api_predict_deficiency_and_workflow_integration():
    db = SessionLocal()
    client = TestClient(app)
    uid = uuid.uuid4().hex[:6]

    user_a = User(full_name=f"GB User A {uid}", email=f"gb_a_{uid}@agrinex.org", password_hash="hash", language_preference="en")
    user_b = User(full_name=f"GB User B {uid}", email=f"gb_b_{uid}@agrinex.org", password_hash="hash", language_preference="en")
    db.add_all([user_a, user_b])
    db.commit()
    db.refresh(user_a)
    db.refresh(user_b)

    try:
        farm_a = Farm(user_id=user_a.id, farm_name="GB Test Farm", field_name="Plot 1", soil_type="Loamy")
        db.add(farm_a)
        db.commit()
        db.refresh(farm_a)

        tok_a = create_access_token(data={"sub": str(user_a.id), "email": user_a.email})
        tok_b = create_access_token(data={"sub": str(user_b.id), "email": user_b.email})
        hdr_a = {"Authorization": f"Bearer {tok_a}"}
        hdr_b = {"Authorization": f"Bearer {tok_b}"}

        # 1. Auth required (missing header -> 422 per dependencies.py; invalid token -> 401)
        unauth_missing = client.post("/api/soil-tests/predict-deficiency", json={"nitrogen": 50, "phosphorus": 40, "potassium": 160, "ph": 6.5})
        assert unauth_missing.status_code == 422
        unauth_invalid = client.post(
            "/api/soil-tests/predict-deficiency",
            headers={"Authorization": "Bearer invalid_token"},
            json={"nitrogen": 50, "phosphorus": 40, "potassium": 160, "ph": 6.5},
        )
        assert unauth_invalid.status_code == 401

        # 2. Invalid payloads -> 422
        assert client.post("/api/soil-tests/predict-deficiency", headers=hdr_a, json={}).status_code == 422
        assert client.post("/api/soil-tests/predict-deficiency", headers=hdr_a, json={"nitrogen": -10, "ph": 6.5}).status_code == 422
        assert client.post("/api/soil-tests/predict-deficiency", headers=hdr_a, json={"nitrogen": 120, "ph": 19.0}).status_code == 422

        # 3. Direct prediction with missing optional fields
        pred_res = client.post(
            "/api/soil-tests/predict-deficiency",
            headers=hdr_a,
            json={"nitrogen": 150, "phosphorus": 10, "potassium": 180, "ph": 5.3},
        )
        assert pred_res.status_code == 200
        pred_json = pred_res.json()
        assert pred_json["predicted_category"] == "Phosphorus deficiency"
        assert "organic_matter" in pred_json["imputed_features"]
        assert "moisture" in pred_json["imputed_features"]

        # 4. Integrated into POST /api/soil-tests/ and GET /api/soil-tests/{id}
        st_res = client.post(
            "/api/soil-tests/",
            headers=hdr_a,
            json={
                "farm_id": farm_a.id,
                "nitrogen": 55,
                "phosphorus": 40,
                "potassium": 180,
                "ph": 6.6,
                "organic_matter": 1.3,
                "moisture": 22.0,
            },
        )
        assert st_res.status_code == 201
        st_data = st_res.json()
        assert st_data["nutrient_deficiency"]["predicted_category"] == "Nitrogen deficiency"
        test_id = st_data["id"]

        # 5. Predict by soil_test_id + ownership enforcement
        by_id = client.post("/api/soil-tests/predict-deficiency", headers=hdr_a, json={"soil_test_id": test_id})
        assert by_id.status_code == 200
        assert by_id.json()["predicted_category"] == "Nitrogen deficiency"

        other_user = client.post("/api/soil-tests/predict-deficiency", headers=hdr_b, json={"soil_test_id": test_id})
        assert other_user.status_code == 404

        # 6. Integrated into farm history & combined advisory report
        hist_res = client.get(f"/api/farms/{farm_a.id}/history", headers=hdr_a)
        assert hist_res.status_code == 200
        assert hist_res.json()["soil_tests"][0]["nutrient_deficiency"]["predicted_category"] == "Nitrogen deficiency"

        adv_res = client.post(
            "/api/advisory/generate",
            headers=hdr_a,
            json={"farm_id": farm_a.id, "soil_test_id": test_id},
        )
        assert adv_res.status_code == 201
        adv_report = adv_res.json()["report_data"]
        assert adv_report["ml_nutrient_deficiency"]["predicted_category"] == "Nitrogen deficiency"
        assert adv_report["soil_overview"]["nutrient_deficiency_prediction"] == "Nitrogen deficiency"

        # 7. Model info endpoint
        info_res = client.get("/api/soil-tests/deficiency-model-info", headers=hdr_a)
        assert info_res.status_code == 200
        assert info_res.json()["model_version"] == "1.0.0-experimental-gb"
    finally:
        db.delete(user_a)
        db.delete(user_b)
        db.commit()
        db.close()

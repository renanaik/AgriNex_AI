"""
AgriNex Nutrient Deficiency Inference Service (Gradient Boosting Classifier).

Loads the experimental scikit-learn Pipeline (`SimpleImputer` + `GradientBoostingClassifier`)
from `backend/models/experiments/nutrient_deficiency_gb.joblib` and predicts nutrient
deficiency categories from structured soil test parameters:
    - nitrogen (mg/kg)
    - phosphorus (mg/kg)
    - potassium (mg/kg)
    - ph (0-14)
    - organic_matter (%)
    - moisture (%)

Does NOT touch or alter the production MobileNetV3-Small soil image classifier (`soil_model.pth`).
"""

import json
import logging
import math
import os
from typing import Any, Dict, List, Optional

import joblib
import numpy as np

logger = logging.getLogger(__name__)

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
EXPERIMENTS_DIR = os.path.join(BACKEND_DIR, "models", "experiments")
MODEL_PATH = os.path.join(EXPERIMENTS_DIR, "nutrient_deficiency_gb.joblib")
METRICS_PATH = os.path.join(EXPERIMENTS_DIR, "nutrient_deficiency_gb_metrics.json")

FEATURE_NAMES: List[str] = [
    "nitrogen",
    "phosphorus",
    "potassium",
    "ph",
    "organic_matter",
    "moisture",
]

FEATURE_BOUNDS: Dict[str, tuple] = {
    "nitrogen": (0.0, 500.0),
    "phosphorus": (0.0, 500.0),
    "potassium": (0.0, 500.0),
    "ph": (0.0, 14.0),
    "organic_matter": (0.0, 100.0),
    "moisture": (0.0, 100.0),
}

DISCLAIMER_TEXT = (
    "Experimental Gradient Boosting prediction trained on ICAR/FAO threshold-labelled "
    "synthetic benchmark data due to limited real field-trial labelled samples. "
    "Use alongside laboratory agronomic recommendations; not a substitute for field-trial validation."
)

RECOMMENDATIONS_BY_CATEGORY: Dict[str, List[str]] = {
    "Nitrogen deficiency": [
        "Apply split nitrogen doses (e.g., Neem-Coated Urea or ammonium sulphate) matched to crop growth stages.",
        "Incorporate green manure crops (Dhaincha, Sunhemp) or legume rotation to build biological nitrogen.",
        "Add well-rotted FYM/compost to reduce leaching and sustain steady nitrogen mineralization.",
    ],
    "Phosphorus deficiency": [
        "Apply basal phosphatic fertilizer (DAP or Single Super Phosphate) near the root zone.",
        "Use Phosphate Solubilizing Bacteria (PSB) biofertilizer with organic manure.",
        "Check soil pH; acid (<5.5) or alkaline (>8.2) soils lock up phosphorus and may need lime or gypsum.",
    ],
    "Potassium deficiency": [
        "Apply Muriate of Potash (MOP) or Sulphate of Potash (SOP) based on crop sensitivity.",
        "Recycle crop residues and composted biomass to replenish exchangeable potassium.",
        "Maintain adequate soil moisture so potassium can diffuse effectively to plant roots.",
    ],
    "Multiple nutrient deficiencies": [
        "Use balanced NPK fertilization guided by a Soil Health Card instead of single-nutrient urea dosing.",
        "Incorporate 4-5 tonnes/acre of well-decomposed FYM or vermicompost to rebuild multi-nutrient buffering.",
        "Correct extreme pH first (lime if <5.5, gypsum + organics if >8.2) so applied N, P, K remain plant-available.",
    ],
    "No major nutrient deficiency": [
        "Maintain current balanced NPK management and seasonal crop rotation (including legumes).",
        "Return crop residues or apply maintenance compost to preserve soil organic carbon.",
        "Re-test soil before the next major cropping season to track nutrient drawdown.",
    ],
}


class NutrientDeficiencyService:
    """Singleton service holding the trained scikit-learn Gradient Boosting pipeline."""

    def __init__(self, model_path: str = MODEL_PATH, metrics_path: str = METRICS_PATH):
        self.model_path = model_path
        self.metrics_path = metrics_path
        self.pipeline = None
        self.feature_names: List[str] = list(FEATURE_NAMES)
        self.classes: List[str] = []
        self.thresholds: Dict[str, float] = {}
        self.model_name: str = "GradientBoostingClassifier (scikit-learn)"
        self.model_version: str = "1.0.0-experimental-gb"
        self.is_loaded: bool = False
        self._load_model()

    def _load_model(self) -> None:
        if not os.path.isfile(self.model_path):
            logger.warning(f"Nutrient deficiency model not found at {self.model_path}")
            self.is_loaded = False
            return
        try:
            bundle = joblib.load(self.model_path)
            self.pipeline = bundle["pipeline"]
            self.feature_names = bundle.get("feature_names", list(FEATURE_NAMES))
            self.classes = [str(c) for c in bundle.get("classes", list(self.pipeline.classes_))]
            self.thresholds = bundle.get("thresholds", {})
            self.model_name = bundle.get("model_name", self.model_name)
            self.model_version = bundle.get("model_version", self.model_version)
            self.is_loaded = True
            logger.info(f"Loaded Gradient Boosting nutrient deficiency model from {self.model_path}")
        except Exception as exc:
            logger.error(f"Failed to load nutrient deficiency model: {exc}", exc_info=True)
            self.is_loaded = False

    def get_model_metadata(self) -> Optional[Dict[str, Any]]:
        if not os.path.isfile(self.metrics_path):
            return None
        try:
            with open(self.metrics_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as exc:
            logger.error(f"Failed to read nutrient model metrics: {exc}")
            return None

    def _validate_and_prepare(self, soil_test: Dict[str, Any]) -> tuple:
        if not isinstance(soil_test, dict):
            raise ValueError("Soil test input must be a dictionary.")

        values: List[float] = []
        imputed_features: List[str] = []
        present_count = 0

        for name in self.feature_names:
            raw = soil_test.get(name)
            if raw is None or (isinstance(raw, float) and math.isnan(raw)):
                values.append(np.nan)
                imputed_features.append(name)
                continue

            if isinstance(raw, bool):
                raise ValueError(f"Feature '{name}' must be a numeric reading, not boolean.")
            try:
                val = float(raw)
            except (TypeError, ValueError):
                raise ValueError(f"Feature '{name}' must be a valid number.")

            if not math.isfinite(val):
                raise ValueError(f"Feature '{name}' must be finite.")

            lo, hi = FEATURE_BOUNDS[name]
            if val < lo or val > hi:
                raise ValueError(f"Feature '{name}' ({val}) is outside valid range [{lo}, {hi}].")

            values.append(val)
            present_count += 1

        if present_count == 0:
            raise ValueError("At least one soil test parameter must be provided for prediction.")

        return np.array([values], dtype=float), imputed_features

    def _compute_threshold_flags(self, soil_test: Dict[str, Any]) -> List[str]:
        flags: List[str] = []
        n = soil_test.get("nitrogen")
        p = soil_test.get("phosphorus")
        k = soil_test.get("potassium")
        ph = soil_test.get("ph")
        om = soil_test.get("organic_matter")
        moist = soil_test.get("moisture")

        n_thr = float(self.thresholds.get("nitrogen_low_mg_kg", 100.0))
        p_thr = float(self.thresholds.get("phosphorus_low_mg_kg", 25.0))
        k_thr = float(self.thresholds.get("potassium_low_mg_kg", 120.0))

        if n is not None and float(n) < n_thr:
            flags.append(f"Low Nitrogen ({n} < {n_thr} mg/kg)")
        if p is not None and float(p) < p_thr:
            flags.append(f"Low Phosphorus ({p} < {p_thr} mg/kg)")
        if k is not None and float(k) < k_thr:
            flags.append(f"Low Potassium ({k} < {k_thr} mg/kg)")
        if ph is not None:
            ph_val = float(ph)
            if ph_val < 5.5:
                flags.append(f"Strongly Acidic pH ({ph_val} < 5.5)")
            elif ph_val > 8.2:
                flags.append(f"Strongly Alkaline pH ({ph_val} > 8.2)")
        if om is not None and float(om) < 1.5:
            flags.append(f"Low Organic Matter ({om}% < 1.5%)")
        if moist is not None and float(moist) < 15.0:
            flags.append(f"Low Moisture ({moist}% < 15.0%)")

        return flags

    def predict_deficiency(self, soil_test: Dict[str, Any]) -> Dict[str, Any]:
        if not self.is_loaded or self.pipeline is None:
            raise RuntimeError("Gradient Boosting nutrient deficiency model is not loaded.")

        X_in, imputed_features = self._validate_and_prepare(soil_test)
        probs = self.pipeline.predict_proba(X_in)[0]
        classes = [str(c) for c in self.pipeline.classes_]

        best_idx = int(np.argmax(probs))
        predicted_category = classes[best_idx]
        confidence = round(float(probs[best_idx]) * 100.0, 2)

        prob_dict = {
            cls_name: round(float(p) * 100.0, 2)
            for cls_name, p in sorted(zip(classes, probs), key=lambda item: item[1], reverse=True)
        }

        flags = self._compute_threshold_flags(soil_test)
        actions = RECOMMENDATIONS_BY_CATEGORY.get(predicted_category, [])

        return {
            "predicted_category": predicted_category,
            "confidence": confidence,
            "probabilities": prob_dict,
            "imputed_features": imputed_features,
            "agronomic_threshold_flags": flags,
            "recommended_actions": actions,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "is_experimental": True,
            "disclaimer": DISCLAIMER_TEXT,
        }


nutrient_classifier_service = NutrientDeficiencyService()

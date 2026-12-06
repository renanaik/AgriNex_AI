"""
Train & Evaluate a Gradient Boosting Classification Model for Soil Nutrient Deficiency Prediction.

Features (6 structured soil test parameters):
    1. nitrogen (mg/kg)
    2. phosphorus (mg/kg)
    3. potassium (mg/kg)
    4. ph (0-14)
    5. organic_matter (%)
    6. moisture (%)

Target Categories (5):
    - "Nitrogen deficiency"
    - "Phosphorus deficiency"
    - "Potassium deficiency"
    - "Multiple nutrient deficiencies"
    - "No major nutrient deficiency"

Important Integrity & Methodology Notes:
    - Existing PostgreSQL `soil_tests` records are inspected first (currently only ~15 rows,
      unlabelled with respect to field-trial plant-tissue ground truth).
    - Because real field-trial labelled data is insufficient, this script generates a
      reproducible benchmark dataset labelled by documented ICAR/FAO agronomic thresholds
      (consistent with `advisory_engine.py`), with realistic parameter correlations,
      boundary measurement noise, and missingness in optional parameters (`organic_matter`,
      `moisture`).
    - Metrics reported reflect alignment with agronomic threshold rules on held-out test
      splits, NOT clinical or agronomic yield-trial validation.
    - Saved separately under `backend/models/experiments/` so the production MobileNetV3-Small
      image model (`backend/models/soil_model.pth`) is never touched.
"""

import argparse
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

FEATURE_NAMES: List[str] = [
    "nitrogen",
    "phosphorus",
    "potassium",
    "ph",
    "organic_matter",
    "moisture",
]

DEFICIENCY_CLASSES: List[str] = [
    "Nitrogen deficiency",
    "Phosphorus deficiency",
    "Potassium deficiency",
    "Multiple nutrient deficiencies",
    "No major nutrient deficiency",
]

# Agronomic Thresholds (aligned with ICAR Soil Health Card / FAO ranges & advisory_engine.py)
THRESHOLDS: Dict[str, float] = {
    "nitrogen_low_mg_kg": 100.0,      # < 100 mg/kg: Low / Deficient (advisory_engine.py)
    "phosphorus_low_mg_kg": 25.0,     # < 25 mg/kg: Low / Deficient (advisory_engine.py)
    "potassium_low_mg_kg": 120.0,     # < 120 mg/kg: Low / Deficient (advisory_engine.py)
    "ph_acidic": 5.5,                 # < 5.5: Strongly acidic
    "ph_alkaline": 8.2,               # > 8.2: Strongly alkaline
    "organic_matter_low_pct": 1.5,    # < 1.5%: Low organic matter
    "moisture_low_pct": 15.0,         # < 15.0%: Low moisture
}

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
EXPERIMENTS_DIR = os.path.join(BACKEND_DIR, "models", "experiments")
DEFAULT_MODEL_PATH = os.path.join(EXPERIMENTS_DIR, "nutrient_deficiency_gb.joblib")
DEFAULT_METRICS_PATH = os.path.join(EXPERIMENTS_DIR, "nutrient_deficiency_gb_metrics.json")


def assign_agronomic_label(nitrogen: float, phosphorus: float, potassium: float) -> str:
    """
    Assign one of the 5 nutrient deficiency categories using documented ICAR/FAO thresholds:
      - N < 100 mg/kg -> Nitrogen low/deficient
      - P < 25 mg/kg  -> Phosphorus low/deficient
      - K < 120 mg/kg -> Potassium low/deficient
    """
    n_def = nitrogen < THRESHOLDS["nitrogen_low_mg_kg"]
    p_def = phosphorus < THRESHOLDS["phosphorus_low_mg_kg"]
    k_def = potassium < THRESHOLDS["potassium_low_mg_kg"]

    count = int(n_def) + int(p_def) + int(k_def)
    if count >= 2:
        return "Multiple nutrient deficiencies"
    if n_def:
        return "Nitrogen deficiency"
    if p_def:
        return "Phosphorus deficiency"
    if k_def:
        return "Potassium deficiency"
    return "No major nutrient deficiency"


def load_db_soil_tests() -> Tuple[np.ndarray, List[str], Dict[str, Any]]:
    """
    Inspect existing PostgreSQL `soil_tests` records without altering them.
    Returns (X_db, y_db_threshold_labels, info_dict).
    """
    try:
        from database import SessionLocal
        from models import SoilTest

        db = SessionLocal()
        try:
            rows = db.query(SoilTest).all()
        finally:
            db.close()

        if not rows:
            return np.empty((0, len(FEATURE_NAMES)), dtype=float), [], {
                "db_accessible": True,
                "total_rows": 0,
                "unique_rows": 0,
            }

        X_list: List[List[float]] = []
        y_list: List[str] = []
        seen = set()
        for r in rows:
            vec = [
                float(r.nitrogen) if r.nitrogen is not None else np.nan,
                float(r.phosphorus) if r.phosphorus is not None else np.nan,
                float(r.potassium) if r.potassium is not None else np.nan,
                float(r.ph) if r.ph is not None else np.nan,
                float(r.organic_matter) if r.organic_matter is not None else np.nan,
                float(r.moisture) if r.moisture is not None else np.nan,
            ]
            X_list.append(vec)
            y_list.append(assign_agronomic_label(r.nitrogen, r.phosphorus, r.potassium))
            seen.add((r.nitrogen, r.phosphorus, r.potassium, r.ph, r.organic_matter, r.moisture))

        class_counts = {c: y_list.count(c) for c in DEFICIENCY_CLASSES}
        return np.array(X_list, dtype=float), y_list, {
            "db_accessible": True,
            "total_rows": len(rows),
            "unique_rows": len(seen),
            "threshold_label_distribution": class_counts,
        }
    except Exception as exc:
        return np.empty((0, len(FEATURE_NAMES)), dtype=float), [], {
            "db_accessible": False,
            "error": str(exc),
            "total_rows": 0,
            "unique_rows": 0,
        }


def generate_threshold_benchmark_dataset(
    samples_per_class: int = 300,
    seed: int = 42,
    missing_optional_rate: float = 0.12,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Generate a balanced, reproducible agronomic benchmark dataset (1,500 samples by default)
    across all 5 nutrient deficiency classes with realistic co-varying pH, organic matter,
    moisture, borderline lab measurement noise, and missing values in optional fields.

    Note: Labels are derived from ICAR/FAO thresholds, not external field-trial assays.
    """
    rng = np.random.default_rng(seed)
    X_rows: List[List[float]] = []
    y_labels: List[str] = []

    def _sample_single(target_cls: str) -> Tuple[List[float], str]:
        # Sample "true" underlying soil concentrations, then add small measurement noise
        # so borderline samples test non-trivial decision boundaries.
        while True:
            if target_cls == "Nitrogen deficiency":
                n_true = rng.uniform(20.0, 99.0)
                p_true = rng.uniform(26.0, 85.0)
                k_true = rng.uniform(122.0, 320.0)
                ph = rng.normal(6.5, 0.7)
                om = rng.normal(1.25, 0.45)
                moist = rng.normal(24.0, 7.0)
            elif target_cls == "Phosphorus deficiency":
                n_true = rng.uniform(102.0, 290.0)
                p_true = rng.uniform(4.0, 24.5)
                k_true = rng.uniform(122.0, 320.0)
                # Acidic or alkaline soils frequently exhibit low available P
                ph = rng.choice([rng.normal(5.3, 0.45), rng.normal(8.1, 0.45), rng.normal(6.7, 0.5)])
                om = rng.normal(2.1, 0.6)
                moist = rng.normal(25.0, 7.0)
            elif target_cls == "Potassium deficiency":
                n_true = rng.uniform(102.0, 290.0)
                p_true = rng.uniform(26.0, 85.0)
                k_true = rng.uniform(25.0, 119.0)
                ph = rng.normal(6.6, 0.65)
                om = rng.normal(2.0, 0.6)
                moist = rng.normal(20.0, 7.0)
            elif target_cls == "Multiple nutrient deficiencies":
                combo = rng.choice(["NP", "NK", "PK", "NPK"], p=[0.28, 0.22, 0.20, 0.30])
                n_true = rng.uniform(15.0, 98.0) if "N" in combo else rng.uniform(103.0, 240.0)
                p_true = rng.uniform(3.0, 24.5) if "P" in combo else rng.uniform(26.0, 70.0)
                k_true = rng.uniform(25.0, 118.0) if "K" in combo else rng.uniform(123.0, 260.0)
                ph = rng.choice([rng.normal(5.1, 0.5), rng.normal(8.3, 0.4), rng.normal(6.2, 0.6)])
                om = rng.normal(1.0, 0.45)
                moist = rng.normal(16.0, 7.0)
            else:  # No major nutrient deficiency
                n_true = rng.uniform(102.0, 310.0)
                p_true = rng.uniform(26.0, 90.0)
                k_true = rng.uniform(122.0, 340.0)
                ph = rng.normal(6.9, 0.45)
                om = rng.normal(3.1, 0.7)
                moist = rng.normal(30.0, 7.5)

            # Lab/sensor measurement uncertainty
            n_obs = float(np.clip(n_true + rng.normal(0.0, 3.0), 0.0, 500.0))
            p_obs = float(np.clip(p_true + rng.normal(0.0, 1.2), 0.0, 500.0))
            k_obs = float(np.clip(k_true + rng.normal(0.0, 4.0), 0.0, 500.0))
            ph_obs = float(np.clip(ph, 3.5, 9.8))
            om_obs = float(np.clip(om, 0.2, 10.0))
            moist_obs = float(np.clip(moist, 3.0, 80.0))

            # Label from true underlying soil nutrient state so noisy observations
            # create realistic borderline ambiguity near thresholds.
            label = assign_agronomic_label(n_true, p_true, k_true)
            if label == target_cls:
                # Simulate realistic missing optional values (organic_matter, moisture)
                if rng.random() < missing_optional_rate:
                    om_obs = np.nan
                if rng.random() < missing_optional_rate:
                    moist_obs = np.nan
                return [
                    round(n_obs, 2),
                    round(p_obs, 2),
                    round(k_obs, 2),
                    round(ph_obs, 2),
                    round(om_obs, 2) if not np.isnan(om_obs) else np.nan,
                    round(moist_obs, 2) if not np.isnan(moist_obs) else np.nan,
                ], label

    for cls_name in DEFICIENCY_CLASSES:
        for _ in range(samples_per_class):
            row, lbl = _sample_single(cls_name)
            X_rows.append(row)
            y_labels.append(lbl)

    return np.array(X_rows, dtype=float), np.array(y_labels, dtype=object)


def build_training_pipeline(random_state: int = 42) -> Pipeline:
    """Create a leak-free scikit-learn preprocessing + GradientBoostingClassifier pipeline."""
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            (
                "classifier",
                GradientBoostingClassifier(
                    n_estimators=150,
                    learning_rate=0.08,
                    max_depth=3,
                    subsample=0.85,
                    random_state=random_state,
                ),
            ),
        ]
    )


def train_and_evaluate(
    model_path: str = DEFAULT_MODEL_PATH,
    metrics_path: str = DEFAULT_METRICS_PATH,
    samples_per_class: int = 300,
    test_size: float = 0.20,
    random_state: int = 42,
    check_db: bool = True,
) -> Dict[str, Any]:
    """
    Train the Gradient Boosting nutrient deficiency classifier without data leakage,
    evaluate on held-out test data (and optionally on DB SoilTest records), and save
    the pipeline artifact and evaluation metrics.
    """
    db_info: Dict[str, Any] = {"db_accessible": False, "total_rows": 0}
    X_db = np.empty((0, len(FEATURE_NAMES)), dtype=float)
    y_db: List[str] = []
    if check_db:
        X_db, y_db, db_info = load_db_soil_tests()

    # Generate reproducible threshold-labelled dataset
    X, y = generate_threshold_benchmark_dataset(
        samples_per_class=samples_per_class,
        seed=random_state,
        missing_optional_rate=0.12,
    )

    # Stratified split BEFORE fitting any imputer or model (prevents data leakage)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, stratify=y, random_state=random_state
    )

    pipeline = build_training_pipeline(random_state=random_state)
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)

    acc = float(accuracy_score(y_test, y_pred))
    prec_macro = float(precision_score(y_test, y_pred, average="macro", zero_division=0))
    rec_macro = float(recall_score(y_test, y_pred, average="macro", zero_division=0))
    f1_macro = float(f1_score(y_test, y_pred, average="macro", zero_division=0))
    prec_weighted = float(precision_score(y_test, y_pred, average="weighted", zero_division=0))
    rec_weighted = float(recall_score(y_test, y_pred, average="weighted", zero_division=0))
    f1_weighted = float(f1_score(y_test, y_pred, average="weighted", zero_division=0))

    cm = confusion_matrix(y_test, y_pred, labels=DEFICIENCY_CLASSES).tolist()
    cls_report = classification_report(
        y_test, y_pred, labels=DEFICIENCY_CLASSES, output_dict=True, zero_division=0
    )

    imputer: SimpleImputer = pipeline.named_steps["imputer"]
    clf: GradientBoostingClassifier = pipeline.named_steps["classifier"]
    feature_importances = {
        name: round(float(imp), 4)
        for name, imp in zip(FEATURE_NAMES, clf.feature_importances_)
    }
    imputed_medians = {
        name: round(float(med), 4)
        for name, med in zip(FEATURE_NAMES, imputer.statistics_)
    }

    # Optional external check against existing PostgreSQL SoilTest rows (unseen by model)
    db_eval: Optional[Dict[str, Any]] = None
    if len(X_db) > 0:
        db_preds = pipeline.predict(X_db)
        db_acc = float(accuracy_score(y_db, db_preds))
        db_eval = {
            "total_db_rows": int(len(X_db)),
            "unique_db_rows": int(db_info.get("unique_rows", len(X_db))),
            "agreement_with_threshold_labels": round(db_acc, 4),
            "note": (
                "Database rows are existing AgriNex SoilTest records (mostly test/sample entries). "
                "They were NOT included in training; agreement is measured against threshold-derived labels."
            ),
        }

    metrics_payload: Dict[str, Any] = {
        "model_name": "GradientBoostingClassifier (scikit-learn)",
        "model_version": "1.0.0-experimental-gb",
        "is_experimental": True,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "features": FEATURE_NAMES,
        "classes": DEFICIENCY_CLASSES,
        "agronomic_thresholds": THRESHOLDS,
        "dataset": {
            "source": "Threshold-labelled synthetic soil test benchmark (real DB data insufficient)",
            "total_samples": int(len(X)),
            "train_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "samples_per_class": int(samples_per_class),
            "missing_optional_rate": 0.12,
            "missing_counts_in_dataset": {
                name: int(np.isnan(X[:, idx]).sum())
                for idx, name in enumerate(FEATURE_NAMES)
            },
            "existing_db_soil_tests": db_info,
        },
        "evaluation": {
            "accuracy": round(acc, 4),
            "macro_precision": round(prec_macro, 4),
            "macro_recall": round(rec_macro, 4),
            "macro_f1": round(f1_macro, 4),
            "weighted_precision": round(prec_weighted, 4),
            "weighted_recall": round(rec_weighted, 4),
            "weighted_f1": round(f1_weighted, 4),
            "confusion_matrix_labels": DEFICIENCY_CLASSES,
            "confusion_matrix": cm,
            "per_class_metrics": {
                cls_name: {
                    "precision": round(float(cls_report[cls_name]["precision"]), 4),
                    "recall": round(float(cls_report[cls_name]["recall"]), 4),
                    "f1_score": round(float(cls_report[cls_name]["f1-score"]), 4),
                    "support": int(cls_report[cls_name]["support"]),
                }
                for cls_name in DEFICIENCY_CLASSES
            },
            "feature_importances": feature_importances,
            "train_median_imputation_values": imputed_medians,
            "db_sanity_check": db_eval,
        },
        "limitations": (
            f"Existing PostgreSQL soil_tests records ({db_info.get('total_rows', 0)} rows, "
            f"{db_info.get('unique_rows', 0)} unique vectors) are too small "
            "and lack laboratory plant-tissue / yield-trial ground truth for real-world ML training. "
            "Training and test metrics reflect agreement with ICAR/FAO agronomic threshold rules "
            "under simulated sampling noise and missingness, NOT clinical or field-trial validation."
        ),
    }

    os.makedirs(os.path.dirname(model_path), exist_ok=True)
    joblib.dump(
        {
            "pipeline": pipeline,
            "feature_names": FEATURE_NAMES,
            "classes": list(pipeline.classes_),
            "thresholds": THRESHOLDS,
            "model_name": metrics_payload["model_name"],
            "model_version": metrics_payload["model_version"],
        },
        model_path,
    )

    os.makedirs(os.path.dirname(metrics_path), exist_ok=True)
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics_payload, f, indent=2)

    return metrics_payload


def main():
    parser = argparse.ArgumentParser(
        description="Train Gradient Boosting Soil Nutrient Deficiency Classifier"
    )
    parser.add_argument("--samples-per-class", type=int, default=300)
    parser.add_argument("--model-path", type=str, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--metrics-path", type=str, default=DEFAULT_METRICS_PATH)
    parser.add_argument("--skip-db", action="store_true")
    args = parser.parse_args()

    result = train_and_evaluate(
        model_path=args.model_path,
        metrics_path=args.metrics_path,
        samples_per_class=args.samples_per_class,
        check_db=not args.skip_db,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

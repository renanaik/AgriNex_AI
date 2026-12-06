# AgriNex Nutrient Deficiency Gradient Boosting Classifier

## 1. Purpose & Separation from Image Classification
This experimental scikit-learn `GradientBoostingClassifier` predicts macronutrient deficiency categories from **structured soil test readings**:
- `nitrogen` (mg/kg, 0–500)
- `phosphorus` (mg/kg, 0–500)
- `potassium` (mg/kg, 0–500)
- `ph` (0–14)
- `organic_matter` (%, 0–100, optional)
- `moisture` (%, 0–100, optional)

The existing **MobileNetV3-Small** visual soil classifier (`backend/models/soil_model.pth`, MD5 `16e93789f9a092dfaf3f89dc322bd821`) remains **completely unchanged** and separate.

---

## 2. Target Categories (5 Classes)
1. `Nitrogen deficiency`
2. `Phosphorus deficiency`
3. `Potassium deficiency`
4. `Multiple nutrient deficiencies`
5. `No major nutrient deficiency`

---

## 3. Agronomic Thresholds for Label Generation
Thresholds are aligned with AgriNex's ICAR Soil Health Card / FAO ranges in `backend/advisory_engine.py`:
- **Nitrogen low/deficient:** `< 100.0 mg/kg`
- **Phosphorus low/deficient:** `< 25.0 mg/kg`
- **Potassium low/deficient:** `< 120.0 mg/kg`
- **Label Rule (`assign_agronomic_label`):**
  - 0 nutrients below threshold → `No major nutrient deficiency`
  - 1 nutrient below threshold → corresponding single deficiency (`Nitrogen`, `Phosphorus`, or `Potassium deficiency`)
  - 2 or 3 nutrients below threshold → `Multiple nutrient deficiencies`

Secondary soil health indicators (`pH < 5.5` or `> 8.2`, `organic_matter < 1.5%`, `moisture < 15%`) co-vary in the data distribution and are surfaced as `agronomic_threshold_flags`.

---

## 4. Training Dataset & Honest Data Limitations
- **Existing PostgreSQL `soil_tests` inspection:** Only **15 total rows (9 unique vectors)** exist in the database, with 0 examples of isolated `Phosphorus deficiency` or `Potassium deficiency`, and no plant-tissue or field-trial ground-truth labels.
- **Benchmark Training Dataset:** Because real field-trial labelled data is insufficient, `backend/train_nutrient_deficiency_gb.py` generates a reproducible **1,500-sample** (300 per class) threshold-labelled benchmark dataset with realistic co-varying pH/OM/moisture, simulated measurement noise near thresholds, and ~12% simulated missingness in `organic_matter` (194 missing) and `moisture` (148 missing).
- **Important Limitation:** Reported metrics measure **consistency with ICAR/FAO agronomic threshold rules**, NOT clinical or agronomic yield-trial validation.

---

## 5. Preprocessing & Leak-Free Pipeline
1. **Stratified 80/20 split (`1,200 train / 300 test`, `random_state=42`)** is performed **before** any preprocessing statistics are computed.
2. **`sklearn.pipeline.Pipeline`:**
   - `SimpleImputer(strategy="median")`: learns feature medians exclusively on `X_train` and handles missing values (`None` / `NaN`) at inference time.
   - `GradientBoostingClassifier(n_estimators=150, learning_rate=0.08, max_depth=3, subsample=0.85, random_state=42)`.
3. Saved separately in:
   - `backend/models/experiments/nutrient_deficiency_gb.joblib`
   - `backend/models/experiments/nutrient_deficiency_gb_metrics.json`

---

## 6. Held-Out Test Evaluation Results (300 Test Samples)
- **Accuracy:** `0.9967` (99.67%)
- **Macro Precision / Recall / F1:** `0.9967 / 0.9967 / 0.9967`
- **Weighted Precision / Recall / F1:** `0.9967 / 0.9967 / 0.9967`
- **External DB Sanity Check (15 unseen PostgreSQL `SoilTest` rows):** `1.0000` agreement with threshold labels.

---

## 7. API Endpoints & Integration
- `POST /api/soil-tests/predict-deficiency` — accepts soil readings or `soil_test_id` (authenticated, ownership-validated).
- `GET /api/soil-tests/deficiency-model-info` — returns saved metrics, thresholds, and limitations.
- Integrated into `SoilTestResponse` (`/api/soil-tests`, `/api/farms/{id}/history`) and `generate_combined_advisory` (`/api/advisory/generate`).

# AgriNex ML Dataset & Model Validation Report (Phase 3)

**Validation Script:** `backend/validate_models_and_dataset.py`  
**Metrics Artifact:** `backend/models/experiments/phase3_validation_report.json`  
**Production CNN Preserved:** `backend/models/soil_model.pth` (unmodified)

---

## 1. Soil Image Dataset Review (`backend/dataset/`)

- **Total Curated Images:** `245` (`train`: `172`, `validation`: `41`, `test`: `32`)
- **Classes:** `Alluvial_Soil` (35), `Arid_Soil` (36), `Black_Soil` (36), `Laterite_Soil` (36), `Mountain_Soil` (36), `Red_Soil` (30), `Yellow_Soil` (36)
- **Integrity & Quality Checks:**
  - Decode errors (PIL `verify()`): `0`
  - Exact SHA-256 duplicates: `0`
  - Oversized image (`> 89.5M` pixels / `PIL.Image.DecompressionBombWarning`, `133,778,947` px): `1` image found (`normalized` automatically on user upload via `MAX_UPLOAD_IMAGE_DIM=1600`)
  - Cross-split `source_group` leakage across train/val/test: `3` source groups appear in multiple splits
  - Unsuitable non-surface samples identified: `66` extreme-aspect monoliths (`aspect_ratio >= 2.2`), `123` museum monoliths / soil profile pits / gravel-rock filenames (`monolith`, `profile`, `pit`, `isric`, rock/gravel keywords)
  - Flagged `needs_manual_review` by independent metadata/capture audit (`DATASET_AUDIT_REPORT.md`): `213` filenames listed / `199` flagged overall in audit; strictly verified `supported` non-monolith surface candidates = `35` images (`0` for `Yellow_Soil`).

**Conclusion:** The current 245-image public Commons archive is too small and heavily skewed toward vertical museum monoliths and cross-taxonomy proxies (`WRB`/`USDA` profiles) to justify replacing `soil_model.pth` via fine-tuning right now. A dedicated collection of `>= 100` verified Indian topsoil surface photos per ICAR class is needed before retraining a production CNN replacement.

---

## 2. Production MobileNetV3-Small (`soil_model.pth`) Validation

Evaluated without modification against held-out splits from `backend/dataset/`:

| Split | Samples | Accuracy | Macro Precision | Macro Recall | Macro F1 | Weighted F1 |
|---|---:|---:|---:|---:|---:|---:|
| `test` | 32 | **0.2188 (21.88%)** | 0.2905 | 0.2048 | **0.2075** | — |
| `validation` | 41 | **0.1220 (12.20%)** | 0.1222 | 0.1371 | **0.1024** | — |

7×7 Test Confusion Matrix (`Alluvial, Arid, Black, Laterite, Mountain, Red, Yellow`):
```json
[
  [0, 1, 0, 1, 2, 0, 0],
  [0, 3, 1, 1, 1, 0, 0],
  [1, 1, 0, 1, 1, 0, 1],
  [0, 0, 1, 0, 3, 0, 0],
  [0, 0, 1, 2, 2, 0, 0],
  [0, 1, 0, 0, 1, 1, 0],
  [0, 3, 0, 1, 0, 0, 1]
]
```

This gap between synthetic training performance and real-world accuracy reflects strong domain shift (museum monoliths/diverse lighting vs original Colab training data) and is surfaced cleanly in UI model insights.

---

## 3. Gradient Boosting Nutrient Deficiency Validation (`nutrient_deficiency_gb.joblib`)

Evaluated on an independent deterministic held-out synthetic benchmark (`seed=2026`, `n=600`, `12%` missing optional fields) plus 5-fold `StratifiedKFold`:

- **Holdout Accuracy:** `0.9850` (`98.50%`)
- **Holdout Macro Precision / Recall / F1:** `0.9850` / `0.9850` / `0.9850`
- **5-Fold Stratified CV Macro F1 Mean:** `0.9767`

**Scientific Limitation:** Both training (`seed=42`) and this held-out test (`seed=2026`) derive labels from documented ICAR/FAO threshold rules because real paired SoilTest records with agronomist-verified deficiency ground truth are scarce. Metrics prove stable imputer + tree rule fidelity rather than real-world crop yield trial generalization.

---

## 4. Hybrid Fusion Validation Note

- **Modality Status:** Single-modality inference (Grad-CAM on image, SHAP on SoilTest) and late fusion scoring run end-to-end with `test_hybrid_fusion_explainability.py`.
- **Multi-modal Paired Benchmark Gap:** No public dataset pairs close-up topsoil photos with matching co-located laboratory NPK/pH assays and certified nutrient outcomes for the same soil sample. Therefore, no claimed accuracy gain of Hybrid Fusion over individual modalities is reported without empirical paired data.

# AgriNex — AI-Powered Soil Analytics & Crop Advisory System

AgriNex is a full-stack smart agriculture decision-support web application (PWA) that combines soil surface photograph analysis, structured laboratory soil test assessment, explainable AI (Grad-CAM & SHAP), historical soil degradation tracking, quantitative fertilizer planning, crop suitability ranking, downloadable binary PDF reporting, and optional regional voice guidance.

---

## 1. Objectives & Project Modules

1. **Module 1 — Image & Soil Test Data Ingestion Pipeline**
   - Multi-farm structured soil lab testing (`N`, `P`, `K`, `pH`, Organic Matter, Moisture) with validated agronomic bounds.
   - Browser camera capture (`CameraCapture.jsx`) and file uploads (`JPEG`, `PNG`, `WEBP`) with server-side EXIF orientation normalization and `<= 1600px` resizing (`normalize_and_resize_upload`).
   - OpenCV preprocessing pipeline (`preprocessing.py`): CLAHE illumination enhancement, GrabCut background removal with suitability fallback, interactive flip/rotate/brightness controls, and training augmentations.
   - Multi-tenant PostgreSQL storage with SQLAlchemy models (`User`, `Farm`, `SoilImage`, `SoilAnalysis`, `SoilTest`, `SoilAdvisory`).

2. **Module 2 — ML Soil Classification, Hybrid Fusion & Explainability**
   - **Image CNN (`MobileNetV3-Small`):** Classifies uploaded soil photos into **7 ICAR-oriented soil classes** (`Alluvial_Soil`, `Arid_Soil`, `Black_Soil`, `Laterite_Soil`, `Mountain_Soil`, `Red_Soil`, `Yellow_Soil`). *Note: Visual CNN predicts soil type only; visual surface texture/moisture/crusting notes use rule-based OpenCV cues.*
   - **Tabular Deficiency Model (`GradientBoostingClassifier`):** Classifies structured soil tests into **5 nutrient categories** (`Nitrogen deficiency`, `Phosphorus deficiency`, `Potassium deficiency`, `Multiple nutrient deficiencies`, `No major nutrient deficiency`) with `SimpleImputer` handling optional missing fields.
   - **Decision-Level Hybrid Fusion (`fusion_service.py`):** Synthesizes image and tabular modalities via Shannon-entropy reliability weights and pedogenic constraint priors. Supports graceful single-modality fallback.
   - **Explainability:** Spatial heatmaps via **Grad-CAM** (`explainability_gradcam.py`) on `MobileNetV3` last convolutional block and **TreeExplainer SHAP** (`explainability_shap.py`) bar charts & per-feature attributions.

3. **Module 3 — Advisory Engine, Fertilizer Planner, PWA & Reporting**
   - **Crop Suitability Ranking & Improvement Plans (`advisory_engine.py`):** Rule-based ICAR/FAO scoring over soil class, pH, NPK, moisture, season, and irrigation.
   - **Quantitative Fertilizer Calculator (`fertilizer_calculator.py`):** Rule-based NPK & FYM estimates converted into Neem-Coated Urea (46% N), DAP (18% N / 46% P₂O₅), MOP (60% K₂O), and 3-stage schedules with explicit KVK calibration disclaimers.
   - **Historical Degradation Trends (`degradation_service.py`):** Rule-based chronological delta & percentage-change alerts across `>= 2` tests per farm with interactive SVG charts (`SoilTrendChart.jsx`).
   - **Downloadable Binary PDF Reports (`pdf_report_service.py`):** ReportLab `%PDF-1.4` export embedding metadata, lab table, deficiency assessment, hybrid fusion synthesis, Grad-CAM/SHAP visuals, historical trends, fertilizer schedule, and localized headings.
   - **Installable PWA & Multilingual Localization:** Web manifest, app icons, service worker (`sw.js`, excluding `/api/` routes), user-scoped `localStorage` offline fallback, 4-language UI & backend localization (**English**, **Gujarati**, **Hindi**, **Kannada**), plus optional **Sarvam AI** regional text-to-speech (`SARVAM_API_KEY`).

4. **Module 4 — Integration, Security, Testing & DevOps**
   - JWT authentication, fail-fast production secret guard, header-based Bearer image blob loading (`AuthenticatedImage.jsx`), internal filesystem path redaction, and strict per-user IDOR isolation (`404` across unauthorized resources).
   - Storage abstraction (`storage_service.py`) supporting `local` disk and private encrypted AWS `s3` with pre-signed URLs.
   - Pytest suite (`48+` tests), ESLint, Vite build, Locust benchmark (`locustfile.py`), GitHub Actions CI (`.github/workflows/ci.yml`), Dockerfiles, and `docker-compose.yml`.

---

## 2. System Architecture & Data Flow

```text
React 19 + Vite PWA (EN/GU/HI/KN)
   │  Authorization: Bearer <JWT>  |  X-Language: en|gu|hi|kn
   ▼
FastAPI Backend (`backend/main.py`)
   ├── Auth & Farms (/api/auth, /api/farms, /history + degradation trends)
   ├── Images & Preprocessing (/api/images -> storage_service [local | s3])
   ├── ML Inference (/api/soil/classify-image, /api/soil-tests/predict-deficiency)
   ├── Explainability & Fusion (/gradcam, /shap, /api/fusion/predict)
   ├── Advisory, Fertilizer & Voice (/api/advisory/*, /fertilizer-plan, /tts)
   └── Binary PDF Export (/api/soil-tests/{id}/pdf, /api/advisory/{id}/pdf)
   ▼
PostgreSQL (`users`, `farms`, `soil_images`, `soil_analyses`, `soil_tests`, `soil_advisories`)
```

---

## 3. Technology Stack

* **Frontend:** React 19, Vite 8, React Router 7, Axios, Lucide React, Web App Manifest + Service Worker.
* **Backend:** Python 3.12+, FastAPI, Uvicorn, SQLAlchemy 2, Pydantic v2, ReportLab 5, httpx, python-dotenv, boto3.
* **Database:** PostgreSQL 16 (with SQL views `images` and `analysis` mapped over `soil_images` / `soil_analyses`).
* **ML & Vision:** PyTorch (`MobileNetV3-Small`), scikit-learn (`GradientBoostingClassifier`), SHAP (`TreeExplainer`), OpenCV (`headless`), Pillow, Matplotlib.

---

## 4. Database Schema Overview

* `users`: Authentication profile (`email`, `password_hash`, `full_name`, `language_preference`).
* `farms`: User-owned plots (`farm_name`, `field_name`, `location`, `area`, `soil_type`).
* `soil_images`: Uploaded photo metadata & storage reference (`file_path`, `processed_path`, `mime_type`, linked `farm_id`/`soil_test_id`).
* `soil_analyses`: Persisted CNN classifications (`predicted_soil_type`, `confidence`, `probabilities`, `model_version`).
* `soil_tests`: Lab N/P/K, pH, organic matter, moisture, qualitative status, optional `soil_image_id`.
* `soil_advisories`: Combined 8+ section advisory + fertilizer JSON snapshots (`report_data`, `overall_status`, `season`, `irrigation_available`).

---

## 5. API Overview

* `POST /api/auth/signup`, `POST /api/auth/login`, `GET/PUT /api/auth/me`
* `GET/POST/PUT/DELETE /api/farms`, `GET /api/farms/{id}/history`
* `POST /api/images/upload`, `POST /api/images/{id}/process`, `POST /api/images/{id}/classify`, `GET /api/images/{id}/file`, `GET /api/images/{id}/processed`, `GET /api/images/{id}/signed-url`
* `POST /api/soil/classify-image`
* `GET/POST/DELETE /api/soil-tests`, `GET /api/soil-tests/stats`, `POST /api/soil-tests/predict-deficiency`, `GET /api/soil-tests/{id}/pdf`
* `GET /api/images/{id}/gradcam`, `POST /api/soil-tests/explain-shap`, `GET /api/soil-tests/{id}/shap`, `POST /api/fusion/predict`
* `POST /api/advisory/generate`, `POST /api/advisory/fertilizer-plan`, `POST /api/advisory/tts`, `GET /api/advisory/{id}/pdf`
* `GET /health`

Interactive OpenAPI/Swagger docs are served at `http://localhost:8000/docs` when running locally.

---

## 6. Installation & Local Setup

### Prerequisites
- Node.js `20+` & `npm`
- Python `3.11+`
- PostgreSQL `15+` running locally (e.g., database `soil_health_db`)

### Environment Variables
Copy and configure environment templates (never commit secrets):
```bash
cp backend/.env.example backend/.env
```
Key variables in `backend/.env`:
- `DATABASE_URL` — PostgreSQL connection URI
- `JWT_SECRET` — Strong random string (`>= 32` chars required when `ENVIRONMENT=production`)
- `ENVIRONMENT` — `development` or `production`
- `ALLOWED_ORIGINS` — Comma-separated CORS origins (e.g., `http://localhost:5173`)
- `STORAGE_BACKEND` — `local` (default) or `s3` (`AWS_S3_BUCKET`, `AWS_REGION`, `S3_PREFIX`)
- `SARVAM_API_KEY` — Optional Sarvam AI key for `/api/advisory/tts`

### Backend Startup
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### Frontend Startup
```bash
npm install
npm run dev
```

---

## 7. Running Tests & Benchmarks

* **Backend Pytest Suite:**
  ```bash
  PYTHONPATH=backend backend/venv/bin/python -m pytest \
    backend/test_phase1_security_i18n.py \
    backend/test_phase2_features.py \
    backend/test_hybrid_fusion_explainability.py \
    backend/test_image_workflow.py \
    backend/test_nutrient_deficiency_gb.py \
    backend/test_reports_workflow.py \
    backend/test_advisory_workflow.py \
    backend/test_ml_integration.py \
    backend/test_preprocessing_and_dataset.py \
    backend/test_interactive_preprocessing.py -v
  ```
* **Standalone E2E Persistence Script:**
  ```bash
  PYTHONPATH=backend backend/venv/bin/python backend/test_e2e_complete_workflow.py
  ```
* **Frontend Lint & Build:**
  ```bash
  npm run lint && npm run build
  ```
* **Dataset & Model Validation:**
  ```bash
  PYTHONPATH=backend backend/venv/bin/python backend/validate_models_and_dataset.py
  ```
* **Locust Load Testing:** See [backend/PERFORMANCE_TESTING.md](backend/PERFORMANCE_TESTING.md).

---

## 8. Deployment & Known Scientific Limitations

* See [DEPLOYMENT.md](DEPLOYMENT.md) for Docker Compose (`docker-compose.yml`), Nginx reverse proxy (`nginx.conf`), PostgreSQL setup, and cloud S3 configuration.
* **Measured Model Benchmarks (unmodified checkpoints, reported transparently):**
  * `MobileNetV3-Small` (`backend/models/soil_model.pth`) achieved **`21.88%` accuracy** (`0.2075` macro-F1) on the 32-image real held-out test set (`backend/dataset/test/`) due to dataset taxonomy diversity (monoliths/profile pits) and lighting domain shift. See [backend/HYBRID_VALIDATION_REPORT.md](backend/HYBRID_VALIDATION_REPORT.md).
  * `GradientBoostingClassifier` (`nutrient_deficiency_gb.joblib`) achieved **`98.50%` accuracy** on a synthetic ICAR-threshold benchmark (`seed=2026`, `n=600`), reflecting rule consistency rather than clinical yield trials.
  * Hybrid Fusion provides complementary multi-modal decision synthesis rather than a paired-dataset accuracy improvement claim.
  * Live Sarvam TTS (`SARVAM_API_KEY`), AWS S3 cloud object storage (`AWS_S3_BUCKET`), and remote HTTPS hosting require provisioning external credentials/infrastructure before live cloud use.

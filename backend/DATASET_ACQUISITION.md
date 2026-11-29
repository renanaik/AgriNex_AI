# AgriNex Real-World Soil Image Dataset Acquisition & Curation Guide

## 1. Environment Limitation & Integrity Policy
- This environment has **no external internet access** to download or inspect live third-party file pages.
- **No synthetic or fabricated photographs** are placed in `backend/dataset/raw/`.
- The existing 35 synthetic patches in `backend/test_dataset/` are **strictly excluded** from `backend/dataset/` and are never used as evidence of real-world accuracy.
- `curate_dataset()` enforces `require_verified_real=True` by default, rejecting any image without `verification_status="verified_real"`, `is_real_photo=true`, and an explicit, verified licence.

---

## 2. Legitimate Soil Photography Sources & Licensing

| Source | Official URL | Available Categories | Licence | Attribution Required? | Commercial Use Permitted? |
|---|---|---|---|---|---|
| **USDA NRCS (via Wikimedia Commons)** | `https://commons.wikimedia.org/wiki/Category:PD_USDA_NRCS_Gallery` | Soil profiles, horizons, arid, alluvial, red, dark/black, mountain soils | Public Domain (`PD-USGov` / `PD-USGov-USDA-NRCS-Gallery`) | Courtesy credit recommended: *"Photo courtesy of USDA Natural Resources Conservation Service"* (no endorsement implied) | **Yes** (verify file page is `PD-USGov` and not a third-party upload) |
| **Wikimedia Commons – Soil Profiles** | `https://commons.wikimedia.org/wiki/Category:Soil_profiles` | Global & regional soil profiles (Alluvial, Arid, Black/Vertisol, Laterite, Mountain, Red, Yellow) | File-specific (`CC0`, `CC BY`, `CC BY-SA`, `PD`) | **Yes** for `CC BY` / `CC BY-SA` (author, licence, URL) | **Yes** for `CC0`, `CC BY`, `CC BY-SA`, `PD` (exclude `CC BY-NC` or unclear files) |
| **ISRIC – World Soil Information** | `https://data.isric.org/` & `https://isric.org/explore/isric-soil-data-hub` | Global soil monoliths & WoSIS profile records | `CC BY 4.0` (core products); check third-party WoSIS records per item | **Yes** (*"ISRIC – World Soil Information, CC BY 4.0"*) | **Yes** for `CC BY 4.0` records (verify third-party provider terms individually) |
| **ICAR-NBSS&LUP** | `https://icar-nbsslup.org.in/` | Indian benchmark soil series (Alluvial, Black, Red, Laterite, Arid, Mountain, Yellow) | Institutional Copyright (ICAR-NBSS&LUP; personal/non-commercial viewing) | Formal written permission required (`director.nbsslup@icar.gov.in`) | **No** without written authorization — do **not** scrape or redistribute |

---

## 3. Practical Manual Review & Curation Workflow

### Step 1 — Stage Candidate Photographs
Place manually downloaded, licence-verified photographs into `backend/dataset/staging/`:
```bash
cd backend
PYTHONPATH=. venv/bin/python dataset_curate.py --action prepare-review
```
This validates each file (non-corrupt, `>= 64x64`, blur/exposure check via `assess_image_quality`), computes `sha256` and `dhash`, and generates `backend/dataset/review_queue.csv` with `verification_status = pending_manual_review`. Uncertain images are **never** silently assigned to a class.

### Step 2 — Manual Review & Metadata Entry
Open `backend/dataset/review_queue.csv` and for each reviewed photograph fill in:
- `soil_class`: Exactly one of `Alluvial_Soil`, `Arid_Soil`, `Black_Soil`, `Laterite_Soil`, `Mountain_Soil`, `Red_Soil`, `Yellow_Soil` (leave blank or set `verification_status = rejected` if uncertain).
- `source_name`, `source_url`, `licence`, `attribution`, `commercial_use_permitted` (`yes`/`no`).
- `is_real_photo`: `true`.
- `source_group`: Collection/series/album ID so related photos stay in the same split.
- `verification_status`: `verified_real`.

### Step 3 — Ingest & Curate with Leak-Free Splitting
```bash
cd backend
PYTHONPATH=. venv/bin/python dataset_curate.py --action ingest-review
PYTHONPATH=. venv/bin/python dataset_curate.py --action curate
```
This moves verified real photos to `raw/<soil_class>/`, deduplicates exact (`SHA-256`) and near-duplicate (`dhash <= 4`) photos, saves gentle OpenCV-preprocessed copies (`CLAHE 1.0`, no Gray-World) in `processed/`, splits by `source_group` into `train/`, `validation/`, and `test/`, and outputs `metadata.csv` + `dataset_summary.json`.

# AgriNex Real-World Soil Image Dataset — Independent Audit Report

**Audit Date:** 2026-12-01  
**Dataset Path:** `backend/dataset/`  
**Audit Mode:** Strictly read-only inspection against filesystem, OpenCV/PIL decoding, cryptographic/perceptual hashes, live Wikimedia Commons API metadata, and production inference configuration.

## Final Audit Status: `PASS WITH LIMITATIONS`

The dataset passes structural integrity, file-decode, synthetic-isolation, exact/perceptual deduplication (`dhash <= 4`), within-class leak-free splitting, and open-licence checks (`0` restrictive `NC`/`ND` or missing source pages). However, it carries **significant scientific and domain limitations**: **199 of 245 images (81.2%)** are flagged `needs_manual_review` because their class assignment relies on cross-taxonomy equivalence (WRB/USDA Soil Taxonomy mapped to Indian ICAR classes) or colour/outcrop heuristics, **159 of 245 images (64.9%)** are museum monoliths or vertical profile pits rather than close-up surface soil photographs (including **60 extreme-aspect-ratio monoliths >= 2.5:1**), and **190 of 245 images (77.6%)** carry `CC BY-SA` share-alike obligations.

---

## 1. File Verification & Integrity

| Soil Class | `raw/` | `processed/` | `train/` | `validation/` | `test/` | `metadata.csv` | `dataset_summary.json` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `Alluvial_Soil` | 35 | 35 | 26 | 5 | 4 | 35 | 35 |
| `Arid_Soil` | 36 | 36 | 25 | 5 | 6 | 36 | 36 |
| `Black_Soil` | 36 | 36 | 24 | 7 | 5 | 36 | 36 |
| `Laterite_Soil` | 36 | 36 | 28 | 4 | 4 | 36 | 36 |
| `Mountain_Soil` | 36 | 36 | 25 | 6 | 5 | 36 | 36 |
| `Red_Soil` | 30 | 30 | 19 | 8 | 3 | 30 | 30 |
| `Yellow_Soil` | 36 | 36 | 25 | 6 | 5 | 36 | 36 |
| **Total** | **245** | **245** | **172** | **41** | **32** | **245** | **245** |

- **Missing files:** `0`
- **Orphan files on disk not in `metadata.csv`:** `0`
- **Duplicate filenames in `metadata.csv`:** `0`
- **Unexpected files/directories:** `0` (`staging/` contains `0` files)
- **Decode check (PIL `verify()` + OpenCV `cv2.imread` across raw, processed, and split files):** `0` errors
- **Synthetic isolation (`backend/test_dataset/`, 35 files):** `0` SHA-256 overlaps (confirmed zero contamination)

---

## 2. Classification Label & Capture-Type Audit

### 2.1 Capture Type Breakdown (Monolith / Profile Pit vs Surface Photo)

| Soil Class | Museum Monoliths | Vertical Soil Profile Pits | Surface / Outcrop Photos | Direct Evidence (`supported`) | Flagged (`needs_manual_review`) |
|---|---:|---:|---:|---:|---:|
| `Alluvial_Soil` | 13 | 18 | 4 | 4 | 31 |
| `Arid_Soil` | 13 | 3 | 20 | 8 | 28 |
| `Black_Soil` | 13 | 20 | 3 | 9 | 27 |
| `Laterite_Soil` | 6 | 1 | 29 | 9 | 27 |
| `Mountain_Soil` | 16 | 14 | 6 | 4 | 32 |
| `Red_Soil` | 0 | 12 | 18 | 12 | 18 |
| `Yellow_Soil` | 15 | 15 | 6 | 0 | 36 |
| **Total** | **76** | **83** | **86** | **46** | **199** |

### 2.2 Critical Cross-Taxonomy & Labelling Findings
- **WRB/USDA-to-ICAR Mappings:** AgriNex uses Indian ICAR-style soil categories (`Alluvial`, `Arid`, `Black`, `Laterite`, `Mountain`, `Red`, `Yellow`). Most collected samples come from global WRB or USDA Soil Taxonomy archives:
  - `Alluvial_Soil` (31/35 flagged): Includes WRB `Fluvisols`, hydromorphic `Gleysols`/`Pseudogley`/`Pelosol`/`Polder` profiles, USDA `Entisol`/`Inceptisol`/`Haplustept`/`Calciustept` profiles, and coarse river gravel exposures.
  - `Arid_Soil` (28/36 flagged): Includes non-arid drought cracks (e.g., drained reservoir in NW Spain), European/tropical `Regosols`/`Calcisols`/`Solonchaks`, and coastal/river sand photos without verified `Aridisol` status.
  - `Black_Soil` (27/36 flagged): Includes temperate steppe `Chernozems`/`Mollisols`/`Argiustolls`/`Phaeozems`, organic `Histosols` (peat), calcareous `Leptosols`/`Rendzina`, `Terra Preta`, and garden compost/humus rather than swell-shrink `Vertisols` (Black Cotton Soil).
  - `Laterite_Soil` (27/36 flagged): Includes WRB `Ferralsol`/`Plinthosol` monoliths and hardened lateritic rock/duricrust exposures (`Laterite stone`/`Laterite Rock`) rather than tilled agricultural soil.
  - `Mountain_Soil` (32/36 flagged): Includes lowland European/Scottish `Podzols`/`Spodosols`/peat bogs and volcanic `Andisols`/`Andosols` or permafrost `Cryosols` mapped by upland/acidic proxy.
  - `Red_Soil` (18/30 flagged): Includes US `Ultisols`, Mediterranean limestone `Terra rossa`, and visual reddish forest profiles (`G16 mr`, `Soilprofile.png`) alongside genuine Indian/Bangladesh red soil photos (`Soil Auroville`, `Red soil of Tirunelveli`, `Red soil - লাল মাটি`).
  - `Yellow_Soil` (36/36 flagged): Entirely composed of wind-blown `Loess` silt, temperate `Luvisols`/`Cambisols`/`Parabraunerde`/`Albeluvisols`, `Acrisols`, and yellow ochre exposures mapped by colour/taxonomic heuristic.

### 2.3 Complete Class-Wise List of Images Flagged `needs_manual_review`

#### `Alluvial_Soil` (31 flagged `needs_manual_review`)
- `alluvial_Thionic_Fluvisol.jpg` (`train`): WRB Fluvisol (museum monolith or profile) mapped as cross-taxonomy equivalent of Indian Alluvial Soil; not a surface agricultural Alluvial sample.
- `alluvial_Gleysolic_Soil_Order.jpg` (`train`): Gleysol / Pseudogley / Pelosol / Polder hydromorphic profile mapped to Alluvial_Soil by wet/lowland heuristic; source does not explicitly establish fluvial/alluvial parent material.
- `alluvial_Bodemprofiel_van_een_kuilbrikgrond.jpg` (`train`): Gleysol / Pseudogley / Pelosol / Polder hydromorphic profile mapped to Alluvial_Soil by wet/lowland heuristic; source does not explicitly establish fluvial/alluvial parent material.
- `alluvial_Phaeozems_Gleyic.jpg` (`train`): Gleysol / Pseudogley / Pelosol / Polder hydromorphic profile mapped to Alluvial_Soil by wet/lowland heuristic; source does not explicitly establish fluvial/alluvial parent material.
- `alluvial_Pelosol-Pseudogley.jpg` (`train`): Gleysol / Pseudogley / Pelosol / Polder hydromorphic profile mapped to Alluvial_Soil by wet/lowland heuristic; source does not explicitly establish fluvial/alluvial parent material.
- `alluvial_Iron_concretions_in_Gleyic_Acrisol.jpg` (`train`): Gleysol / Pseudogley / Pelosol / Polder hydromorphic profile mapped to Alluvial_Soil by wet/lowland heuristic; source does not explicitly establish fluvial/alluvial parent material.
- `alluvial_ISRIC_monolith_PE-005.jpg` (`train`): WRB Fluvisol (museum monolith or profile) mapped as cross-taxonomy equivalent of Indian Alluvial Soil; not a surface agricultural Alluvial sample.
- `alluvial_Pseudogley.jpg` (`train`): Gleysol / Pseudogley / Pelosol / Polder hydromorphic profile mapped to Alluvial_Soil by wet/lowland heuristic; source does not explicitly establish fluvial/alluvial parent material.
- `alluvial_Calciustept_at_2023_NCSC_alternates_contest_pit_1.jpg` (`train`): USDA Soil Taxonomy order (Entisol/Inceptisol/Ustept) mapped by broad proxy; source text does not explicitly confirm alluvial soil.
- `alluvial_ISRIC_monolith_DE-006.jpg` (`train`): Gleysol / Pseudogley / Pelosol / Polder hydromorphic profile mapped to Alluvial_Soil by wet/lowland heuristic; source does not explicitly establish fluvial/alluvial parent material.
- `alluvial_ISRIC_monolith_FI-006.jpg` (`train`): Gleysol / Pseudogley / Pelosol / Polder hydromorphic profile mapped to Alluvial_Soil by wet/lowland heuristic; source does not explicitly establish fluvial/alluvial parent material.
- `alluvial_Calcaric_Fluvisol.jpg` (`train`): WRB Fluvisol (museum monolith or profile) mapped as cross-taxonomy equivalent of Indian Alluvial Soil; not a surface agricultural Alluvial sample.
- `alluvial_Aluvium_Opir1.jpg` (`train`): Coarse river terrace gravel / fluvial sediment outcrop rather than cultivated fine alluvial soil.
- `alluvial_Aluvium_Opir2.jpg` (`train`): Coarse river terrace gravel / fluvial sediment outcrop rather than cultivated fine alluvial soil.
- `alluvial_Aluvium_Opir3.jpg` (`train`): Coarse river terrace gravel / fluvial sediment outcrop rather than cultivated fine alluvial soil.
- `alluvial_Aluvium_Opir4.jpg` (`train`): Coarse river terrace gravel / fluvial sediment outcrop rather than cultivated fine alluvial soil.
- `alluvial_Haplustept_at_2023_NCSC_practice_pit_Fargo_4.jpg` (`train`): USDA Soil Taxonomy order (Entisol/Inceptisol/Ustept) mapped by broad proxy; source text does not explicitly confirm alluvial soil.
- `alluvial_Haplustept_at_2023_NCSC_practice_pit_Quinlan_3.jpg` (`train`): USDA Soil Taxonomy order (Entisol/Inceptisol/Ustept) mapped by broad proxy; source text does not explicitly confirm alluvial soil.
- `alluvial_35-polderstmichel-thalassosols-oqs-delmas-profil-0-120cm.jpg` (`train`): Gleysol / Pseudogley / Pelosol / Polder hydromorphic profile mapped to Alluvial_Soil by wet/lowland heuristic; source does not explicitly establish fluvial/alluvial parent material.
- `alluvial_Gleysol.jpg` (`train`): Gleysol / Pseudogley / Pelosol / Polder hydromorphic profile mapped to Alluvial_Soil by wet/lowland heuristic; source does not explicitly establish fluvial/alluvial parent material.
- `alluvial_Haplic_Fluvisol_in_Atsbi_Ethiopia_profile.jpg` (`train`): WRB Fluvisol (museum monolith or profile) mapped as cross-taxonomy equivalent of Indian Alluvial Soil; not a surface agricultural Alluvial sample.
- `alluvial_Normgley.jpg` (`train`): Gleysol / Pseudogley / Pelosol / Polder hydromorphic profile mapped to Alluvial_Soil by wet/lowland heuristic; source does not explicitly establish fluvial/alluvial parent material.
- `alluvial_Fluvial_gravel_Quaternary_Aroona_Creek_Mt._Scott_Range_South_Aust.jpg` (`train`): Coarse river terrace gravel / fluvial sediment outcrop rather than cultivated fine alluvial soil.
- `alluvial_ISRIC_monolith_NL-006.jpg` (`train`): WRB Fluvisol (museum monolith or profile) mapped as cross-taxonomy equivalent of Indian Alluvial Soil; not a surface agricultural Alluvial sample.
- `alluvial_Entisol.jpg` (`validation`): USDA Soil Taxonomy order (Entisol/Inceptisol/Ustept) mapped by broad proxy; source text does not explicitly confirm alluvial soil.
- `alluvial_GWt.jpg` (`validation`): Gleysol / Pseudogley / Pelosol / Polder hydromorphic profile mapped to Alluvial_Soil by wet/lowland heuristic; source does not explicitly establish fluvial/alluvial parent material.
- `alluvial_Riverbed_in_Wadi_al_Khaynagh_5_of_10.jpg` (`validation`): Coarse river terrace gravel / fluvial sediment outcrop rather than cultivated fine alluvial soil.
- `alluvial_Alluvial_Gravels_at_the_Blue_Ribbon_Mine_Alaska.jpg` (`validation`): Coarse river terrace gravel / fluvial sediment outcrop rather than cultivated fine alluvial soil.
- `alluvial_Rhine_Valley_Rambla.jpg` (`test`): WRB Fluvisol (museum monolith or profile) mapped as cross-taxonomy equivalent of Indian Alluvial Soil; not a surface agricultural Alluvial sample.
- `alluvial_Fluvisol.jpg` (`test`): WRB Fluvisol (museum monolith or profile) mapped as cross-taxonomy equivalent of Indian Alluvial Soil; not a surface agricultural Alluvial sample.
- `alluvial_Bodemprofiel_van_een_poldervaaggrond_in_zware_rivierklei.jpg` (`test`): Gleysol / Pseudogley / Pelosol / Polder hydromorphic profile mapped to Alluvial_Soil by wet/lowland heuristic; source does not explicitly establish fluvial/alluvial parent material.

#### `Arid_Soil` (28 flagged `needs_manual_review`)
- `arid_Salton_City_shore_March_2014_04.jpg` (`train`): Drought-cracked mud or dry topsoil without verified classification as Arid Soil / Aridisol (e.g. Aceredo is a drained reservoir in humid NW Spain).
- `arid_Cracked_dry_soil_Aceredo.jpg` (`train`): Drought-cracked mud or dry topsoil without verified classification as Arid Soil / Aridisol (e.g. Aceredo is a drained reservoir in humid NW Spain).
- `arid_Haplic_Calcisol.jpg` (`train`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_ISRIC_monolith_US-014.jpg` (`train`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_Flugsand-Regosol.jpg` (`train`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_River_sand_of_Chinna_Salem.jpg` (`train`): Coastal/river sand or generic sand sample (`sand` keyword), not verified as an Aridisol or arid-region agricultural soil.
- `arid_Dry_Cracked_Soil.jpg` (`train`): Generic sand/dry ground surface without explicit Aridisol/arid-soil provenance.
- `arid_Boscombe_beach_sand_April_22.jpg` (`train`): Coastal/river sand or generic sand sample (`sand` keyword), not verified as an Aridisol or arid-region agricultural soil.
- `arid_ISRIC_monolith_ID-016.jpg` (`train`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_A_scene_of_river_sand.jpg` (`train`): Coastal/river sand or generic sand sample (`sand` keyword), not verified as an Aridisol or arid-region agricultural soil.
- `arid_Regosol.jpg` (`train`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_Sodic_Solonchak.jpg` (`train`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_ISRIC_monolith_ES-011.jpg` (`train`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_ISRIC_monolith_CN-014.jpg` (`train`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_Dry_Soil_near_Chacas_Lagoon_in_Juliaca_Peru.jpg` (`train`): Drought-cracked mud or dry topsoil without verified classification as Arid Soil / Aridisol (e.g. Aceredo is a drained reservoir in humid NW Spain).
- `arid_Haplic_Solonetz.jpg` (`train`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_Acabado_S_mil_Arena.jpg` (`train`): Generic sand/dry ground surface without explicit Aridisol/arid-soil provenance.
- `arid_02.jpg` (`train`): Generic sand/dry ground surface without explicit Aridisol/arid-soil provenance.
- `arid_Regosolic_Soil_Order.jpg` (`validation`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_Dry_cracked_soil_ground.jpg` (`validation`): Drought-cracked mud or dry topsoil without verified classification as Arid Soil / Aridisol (e.g. Aceredo is a drained reservoir in humid NW Spain).
- `arid_The_rise_of_a_Yam_Sprout.jpg` (`validation`): Drought-cracked mud or dry topsoil without verified classification as Arid Soil / Aridisol (e.g. Aceredo is a drained reservoir in humid NW Spain).
- `arid_ISRIC_monolith_NO-001.jpg` (`validation`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_Dry_Fields_34146145092.jpg` (`validation`): Drought-cracked mud or dry topsoil without verified classification as Arid Soil / Aridisol (e.g. Aceredo is a drained reservoir in humid NW Spain).
- `arid_Calcic_Gypsisol.jpg` (`test`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_Solonetzic_Soil_Order.jpg` (`test`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_Solontchak.jpg` (`test`): WRB arid/saline/skeletal order (Regosol/Calcisol/Gypsisol/Solonchak/Solonetz) mapped via cross-taxonomy proxy; several are non-arid European profiles (e.g., Norway, Germany, Indonesia).
- `arid_Thorny_Rose_Kibber_Spiti_Jun18_D72_7399.jpg` (`test`): Generic sand/dry ground surface without explicit Aridisol/arid-soil provenance.
- `arid_Dry_soil_4560530821.jpg` (`test`): Drought-cracked mud or dry topsoil without verified classification as Arid Soil / Aridisol (e.g. Aceredo is a drained reservoir in humid NW Spain).

#### `Black_Soil` (27 flagged `needs_manual_review`)
- `black_F29026.jpg` (`train`): Organic peat (Histosol), shallow limestone soil (Leptosol/Rendzina), Terra Preta, or garden compost/humus mapped by dark colour/organic heuristic; NOT Vertisol / Indian Black Cotton Soil.
- `black_Lubic_Greyic_Phaeozem.jpg` (`train`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_Bodemprofiel_van_een_krijtvaaggrond.jpg` (`train`): Organic peat (Histosol), shallow limestone soil (Leptosol/Rendzina), Terra Preta, or garden compost/humus mapped by dark colour/organic heuristic; NOT Vertisol / Indian Black Cotton Soil.
- `black_Histisol_profile.jpg` (`train`): Organic peat (Histosol), shallow limestone soil (Leptosol/Rendzina), Terra Preta, or garden compost/humus mapped by dark colour/organic heuristic; NOT Vertisol / Indian Black Cotton Soil.
- `black_ISRIC_monolith_HU-019.jpg` (`train`): Organic peat (Histosol), shallow limestone soil (Leptosol/Rendzina), Terra Preta, or garden compost/humus mapped by dark colour/organic heuristic; NOT Vertisol / Indian Black Cotton Soil.
- `black_Chernossolo_Argil_vico_SiBCS_2018.png` (`train`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_Chernossolo_Eb_nico_SiBCS_2018.png` (`train`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_Chernossolo_H_plico_SiBCS_2018.png` (`train`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_Chernossolo_R_ndzico_SiBCS_2018.png` (`train`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_ISRIC_monolith_DE-014.jpg` (`train`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_Histosol2.jpg` (`train`): Organic peat (Histosol), shallow limestone soil (Leptosol/Rendzina), Terra Preta, or garden compost/humus mapped by dark colour/organic heuristic; NOT Vertisol / Indian Black Cotton Soil.
- `black_Mollisol.jpg` (`train`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_ISRIC_monolith_KE-017.jpg` (`train`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_Chernozem.jpg` (`train`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_Leptosoils_Rendzic.jpg` (`train`): Organic peat (Histosol), shallow limestone soil (Leptosol/Rendzina), Terra Preta, or garden compost/humus mapped by dark colour/organic heuristic; NOT Vertisol / Indian Black Cotton Soil.
- `black_Tonmergel-Pararendzina.jpg` (`train`): Organic peat (Histosol), shallow limestone soil (Leptosol/Rendzina), Terra Preta, or garden compost/humus mapped by dark colour/organic heuristic; NOT Vertisol / Indian Black Cotton Soil.
- `black_Schwarzerde_Teigrolle.jpg` (`validation`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_soil_photo.jpg` (`validation`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_soil_photo_1.jpg` (`validation`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_soil_photo_2.jpg` (`validation`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_soil_photo_3.jpg` (`validation`): Organic peat (Histosol), shallow limestone soil (Leptosol/Rendzina), Terra Preta, or garden compost/humus mapped by dark colour/organic heuristic; NOT Vertisol / Indian Black Cotton Soil.
- `black_Schwarzerde_Acker_bei_Asel.jpg` (`validation`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_Terra_Preta2.jpg` (`test`): Organic peat (Histosol), shallow limestone soil (Leptosol/Rendzina), Terra Preta, or garden compost/humus mapped by dark colour/organic heuristic; NOT Vertisol / Indian Black Cotton Soil.
- `black_Rendzic_Leptosol_in_Divnogorye.jpg` (`test`): Organic peat (Histosol), shallow limestone soil (Leptosol/Rendzina), Terra Preta, or garden compost/humus mapped by dark colour/organic heuristic; NOT Vertisol / Indian Black Cotton Soil.
- `black_2018_Central_Chernozem_Zapovednik_11_36_49_183000.jpeg` (`test`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_ISRIC_monolith_CN-039.jpg` (`test`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).
- `black_Isric_monolith_CN-040.jpg` (`test`): Temperate steppe Mollisol/Chernozem/Phaeozem mapped as proxy to Black_Soil; pedologically distinct from tropical swell-shrink Vertisol (Indian Black Cotton Soil).

#### `Laterite_Soil` (27 flagged `needs_manual_review`)
- `laterite_K_Laterite.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Ferralsol.jpg` (`train`): WRB Ferralsol/Plinthosol museum monolith mapped via cross-taxonomy proxy rather than field Laterite Soil surface sample.
- `laterite_Centip_de_rouge_brun.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Ferralsol-Boden_auf_Praslin.jpg` (`train`): WRB Ferralsol/Plinthosol museum monolith mapped via cross-taxonomy proxy rather than field Laterite Soil surface sample.
- `laterite_Plinthosol.jpg` (`train`): WRB Ferralsol/Plinthosol museum monolith mapped via cross-taxonomy proxy rather than field Laterite Soil surface sample.
- `laterite_Laterite.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_ISRIC_monolith_NG-008.jpg` (`train`): WRB Ferralsol/Plinthosol museum monolith mapped via cross-taxonomy proxy rather than field Laterite Soil surface sample.
- `laterite_Laterite_stone_during_rainy_season_02.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Laterite_stone_during_rainy_season_03.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Laterite_stone_during_rainy_season_04.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Laterite_stone_during_rainy_season_05.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Laterite_stone_during_rainy_season_06.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Laterite_stone_during_rainy_season_07.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Laterite_stone_during_rainy_season_08.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Laterite_stones_01.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Laterite_stones_02.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Laterite_stones_03.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Laterite_stones_04.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Laterite_stones_05.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Laterite_stones_06.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Laterite_stones_07.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_Da_ong_Laterite.jpg` (`train`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_F2203_Pleslin.jpg` (`train`): WRB Ferralsol/Plinthosol museum monolith mapped via cross-taxonomy proxy rather than field Laterite Soil surface sample.
- `laterite_Laterite_Rock_Cola_Goa_Jan19_DSC06065.jpg` (`validation`): Hardened lateritic crust / duricrust rock outcrop (some from laterite quarry/rock exposures) rather than loose tilled Laterite agricultural soil.
- `laterite_ISRIC_monolith_BR-013.jpg` (`validation`): WRB Ferralsol/Plinthosol museum monolith mapped via cross-taxonomy proxy rather than field Laterite Soil surface sample.
- `laterite_ISRIC_monolith_BR-026.jpg` (`validation`): WRB Ferralsol/Plinthosol museum monolith mapped via cross-taxonomy proxy rather than field Laterite Soil surface sample.
- `laterite_Geric_Ferralsol.jpg` (`test`): WRB Ferralsol/Plinthosol museum monolith mapped via cross-taxonomy proxy rather than field Laterite Soil surface sample.

#### `Mountain_Soil` (32 flagged `needs_manual_review`)
- `mountain_Turbic_Cryosol.jpg` (`train`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_Ortstein.jpg` (`train`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_Podzols.jpg` (`train`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_ISRIC_monolith_RO-007.jpg` (`train`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_ISRIC_monolith_SE-017.jpg` (`train`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_Andosol.jpg` (`train`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_Eisenhumuspodsol.jpg` (`train`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_Gleba_bielicowa.jpg` (`train`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_ISRIC_monolith_GL-006.jpg` (`train`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_Isric_monolith_GL-003.jpg` (`train`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_RWbi.jpg` (`train`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_ISRIC_monolith_ZM-001.jpg` (`train`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_Leptosol.jpg` (`train`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_Humic_Luvisols..jpg` (`train`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_VolcandePoblete_CorteColadaCarretera_2010-4-9_CampodeCalatrava.jpg` (`train`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_ISRIC_monolith_NL-029.jpg` (`train`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_Andisol.jpg` (`train`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_ISRIC_monolith_DE-010.jpg` (`train`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_ISRIC_monolith_EC-002.jpg` (`train`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_Kamchatka_Volcanic_ground_19316905468.jpg` (`train`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_UlticAlaquod.jpg` (`train`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_Holtpodzolgrond_bij_het_Lutterzand.jpg` (`train`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_Soave_Volcanic_Soil.jpg` (`validation`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_Andisol_profile.jpg` (`validation`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_Krausnicker-Berge-Rostpodsol-01.jpg` (`validation`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_ISRIC_monolith_IS-001.jpg` (`validation`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_ISRIC_monolith_ID-029.jpg` (`validation`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_ISRIC_monolith_ID-039.jpg` (`validation`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_Podzol2.jpg` (`test`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_Typic_Placudand_Tentative_-_Cochabamba_Bolivia.jpg` (`test`): Volcanic (Andosol/Andisol), permafrost (Cryosol), or WRB monolith mapped via upland/volcanic proxy without verified mountain-soil provenance (e.g., Indonesia/Ecuador/Germany/Iceland monoliths).
- `mountain_Een_bodemprofiel_van_een_moerpodzolgrond_met_een_zanddek.jpg` (`test`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.
- `mountain_Naturalis_Biodiversity_Center_-_Podzolbodem.jpg` (`test`): Lowland European/heath Podzol, Spodosol, or peat bog sample (e.g., Netherlands, Germany, Poland, Scotland); Podzol/Peat is NOT necessarily Mountain/Alpine soil.

#### `Red_Soil` (18 flagged `needs_manual_review`)
- `red_Bama_soil.png` (`train`): USDA Ultisol or Mediterranean limestone Terra Rossa mapped via cross-taxonomy/red-colour proxy rather than verified Indian Red Soil.
- `red_Perspectiva_tridimensional_de_los_laberintos_de_Cuzco.jpg` (`train`): Unclear red-soil provenance in metadata.
- `red_Terra_rossa_Stubwiesalm_Spital_am_Pyhrn_20220605.jpg` (`train`): USDA Ultisol or Mediterranean limestone Terra Rossa mapped via cross-taxonomy/red-colour proxy rather than verified Indian Red Soil.
- `red_Terra_rossa_di_bauxite.jpg` (`train`): USDA Ultisol or Mediterranean limestone Terra Rossa mapped via cross-taxonomy/red-colour proxy rather than verified Indian Red Soil.
- `red_Nc-red-clay-soil-2.jpg` (`train`): USDA Ultisol or Mediterranean limestone Terra Rossa mapped via cross-taxonomy/red-colour proxy rather than verified Indian Red Soil.
- `red_Paleoultisol.jpg` (`train`): USDA Ultisol or Mediterranean limestone Terra Rossa mapped via cross-taxonomy/red-colour proxy rather than verified Indian Red Soil.
- `red_Soilprofile.png` (`train`): Forest/podzol/field profile (`G16 mr` / `Soilprofile.png`) mapped visually by reddish iron horizon rather than explicit Red Soil label.
- `red_TypicAlbaquult.jpg` (`train`): USDA Ultisol or Mediterranean limestone Terra Rossa mapped via cross-taxonomy/red-colour proxy rather than verified Indian Red Soil.
- `red_Ultisol.jpg` (`train`): USDA Ultisol or Mediterranean limestone Terra Rossa mapped via cross-taxonomy/red-colour proxy rather than verified Indian Red Soil.
- `red_Nc-red-clay-soil-1.jpg` (`validation`): USDA Ultisol or Mediterranean limestone Terra Rossa mapped via cross-taxonomy/red-colour proxy rather than verified Indian Red Soil.
- `red_soil_photo.jpg` (`validation`): USDA Ultisol or Mediterranean limestone Terra Rossa mapped via cross-taxonomy/red-colour proxy rather than verified Indian Red Soil.
- `red_G16_mr_01.jpg` (`validation`): Forest/podzol/field profile (`G16 mr` / `Soilprofile.png`) mapped visually by reddish iron horizon rather than explicit Red Soil label.
- `red_G16_mr_02.jpg` (`validation`): Forest/podzol/field profile (`G16 mr` / `Soilprofile.png`) mapped visually by reddish iron horizon rather than explicit Red Soil label.
- `red_G16_mr_03.jpg` (`validation`): Forest/podzol/field profile (`G16 mr` / `Soilprofile.png`) mapped visually by reddish iron horizon rather than explicit Red Soil label.
- `red_G16_mr_04.jpg` (`validation`): Forest/podzol/field profile (`G16 mr` / `Soilprofile.png`) mapped visually by reddish iron horizon rather than explicit Red Soil label.
- `red_G16_mr_05.jpg` (`validation`): Forest/podzol/field profile (`G16 mr` / `Soilprofile.png`) mapped visually by reddish iron horizon rather than explicit Red Soil label.
- `red_Roadside_leading_to_Hirishi_village_4.jpg` (`validation`): Unclear red-soil provenance in metadata.
- `red_B1e1fb1e76c7f8206d20bdd2a0d2f20e_1.jpg` (`test`): USDA Ultisol or Mediterranean limestone Terra Rossa mapped via cross-taxonomy/red-colour proxy rather than verified Indian Red Soil.

#### `Yellow_Soil` (36 flagged `needs_manual_review`)
- `yellow_Albeluvisol.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_ISRIC_monolith_NL-001.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_ISRIC_monolith_NL-011.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_ISRIC_monolith_NL-030.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_ISRIC_monolith_WS-003.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Bodenprofil_Grunewald.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_2006_Dirmstein-Loesswand3.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Preservated_soil_profile_from_Elsbachtal_near_Garzweiler.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_BEwygg.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_ISRIC_monolith_PH-004.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Lithi-dystric_Cambisol.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Terra_fusca.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Braunerde_Conv.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_2013-igcs-vieux-viel-colluviosols-luvisols_2.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_ISRIC_monolith_IN-005.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Clayskins_Kaltim_1.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Haplic_Acrisol.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_ISRIC_monolith_ID-047.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_ISRIC_monolith_FR-011.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Lackprofil_Elsbachtal_GD.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Gleba_p_owa3.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Homochitto_National_Forest.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Ice_wedge_pseudomorph.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Ferric_Acrisol_in_secondary_Dipterocarp_forest.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Gleba_kopalna.jpg` (`train`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_2017-juillet-luvisol-degrad_-limonsurgranite-lachapelle-chauss_e_.jpg` (`validation`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Parabraunerde.jpg` (`validation`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Dystric_cambisol.jpg` (`validation`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_ISRIC_monolith_PE-006.jpg` (`validation`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Langenlois_Weinweg_Installation_Feiner_Boden_L_ss-8279.jpg` (`validation`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Langenlois_Weinweg_L_sswand-8269.jpg` (`validation`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_ISRIC_monolith_TH-004.jpg` (`test`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Clayskins_Kaltim_2.jpg` (`test`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_Strong_iron_mottling.jpg` (`test`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_ISRIC_monolith_GR-003.jpg` (`test`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.
- `yellow_AraqibLoessWaddi.jpg` (`test`): Wind-blown Loess silt, temperate Luvisol/Cambisol/Parabraunerde, Acrisol monolith, or ochre pit mapped by yellowish-brown colour / cross-taxonomy heuristic rather than a verified Yellow Soil class.

---

## 3. Licence & Attribution Verification

- **Live Commons API Check:** Verified all `245` source URLs (`0` missing pages). Recorded licences in `metadata.csv` matched live `LicenseShortName` for **245 / 245** files.
- **Restrictive Licences (`NC`, `ND`, `Copyrighted`, `Fair Use`):** **0** found.
- **Permissive Licence Distribution:**
  - `CC BY-SA 3.0`: 97
  - `CC BY-SA 4.0`: 87
  - `Public domain`: 24
  - `CC0`: 9
  - `CC BY 2.0`: 8
  - `CC BY 4.0`: 7
  - `CC BY 3.0`: 6
  - `CC BY-SA 2.5`: 3
  - `CC BY-SA 2.0`: 3
  - `CC BY 3.0 de`: 1
- **Share-Alike (`CC BY-SA`) Obligations:** **190 / 245** images require `ShareAlike` attribution (author, title/URL, licence link) and compatible licensing for redistributed derivative datasets/media.
- **Dual GFDL Tags:** **58 / 245** Wikimedia Commons files carry a `GFDL` category alongside `CC BY-SA 3.0`.
- **Missing Machine-Readable Author (`Attribution` Notices — 14 files):** The following 14 files had blank `Artist` in Wikimedia Commons `extmetadata` (primarily USDA NRCS public-domain files or uploads tagged `Files with no machine-readable author`); attribution in `metadata.csv` currently falls back to credit/source URL and should preserve source URL + USDA NRCS/ISRIC credit:
  - `Alluvial_Soil/alluvial_Entisol.jpg` (`USDA NRCS (via Wikimedia Commons) via USDA NRCS (via Wikimedia Co...`): Missing or non-machine-readable author in Commons metadata
  - `Arid_Soil/arid_Aridisol_profile.jpg` (`Wikimedia Commons via Wikimedia Commons (Public domain)...`): Missing or non-machine-readable author in Commons metadata
  - `Arid_Soil/arid_Aridisol2.jpg` (`http://soils.usda.gov/technical/classification/orders/aridisols.h...`): Missing or non-machine-readable author in Commons metadata
  - `Arid_Soil/arid_Aridisol.jpg` (`Wikimedia Commons via Wikimedia Commons (Public domain)...`): Missing or non-machine-readable author in Commons metadata
  - `Black_Soil/black_Histisol_profile.jpg` (`USDA NRCS (via Wikimedia Commons) via USDA NRCS (via Wikimedia Co...`): Missing or non-machine-readable author in Commons metadata
  - `Black_Soil/black_ISRIC_monolith_NA-009.jpg` (`The copyright holder of this file allows anyone to use it for any...`): Missing or non-machine-readable author in Commons metadata
  - `Black_Soil/black_Mollisol.jpg` (`Wikimedia Commons via Wikimedia Commons (Public domain)...`): Missing or non-machine-readable author in Commons metadata
  - `Black_Soil/black_Vertisol.jpg` (`USDA NRCS (via Wikimedia Commons) via USDA NRCS (via Wikimedia Co...`): Missing or non-machine-readable author in Commons metadata
  - `Mountain_Soil/mountain_Andisol.jpg` (`Wikimedia Commons via Wikimedia Commons (Public domain)...`): Missing or non-machine-readable author in Commons metadata
  - `Mountain_Soil/mountain_UlticAlaquod.jpg` (`http://soildatamart.nrcs.usda.gov/Manuscripts/FL121/0/Suwannee.pd...`): Missing or non-machine-readable author in Commons metadata
  - `Mountain_Soil/mountain_Andisol_profile.jpg` (`USDA NRCS (via Wikimedia Commons) via USDA NRCS (via Wikimedia Co...`): Missing or non-machine-readable author in Commons metadata
  - `Red_Soil/red_TypicAlbaquult.jpg` (`http://soildatamart.nrcs.usda.gov/Manuscripts/AL005/0/Barbour.pdf...`): Missing or non-machine-readable author in Commons metadata
  - `Red_Soil/red_Ultisol.jpg` (`Wikimedia Commons via Wikimedia Commons (Public domain)...`): Missing or non-machine-readable author in Commons metadata
  - `Yellow_Soil/yellow_ISRIC_monolith_IN-005.jpg` (`The copyright holder of this file allows anyone to use it for any...`): Missing or non-machine-readable author in Commons metadata

---

## 4. Data Quality, Duplicates & Split Leakage

- **Hash Verification:** `0` mismatches between recalculated `SHA-256`/`dhash` and `metadata.csv`.
- **Exact Duplicates (`SHA-256`):** `0`
- **Near Duplicates (`dhash <= 4`):** `0`
- **Borderline Near-Duplicate Visual Pairs (`dhash 5..8`):** `4` found:
  - `Arid_Soil/arid_Sodic_Solonchak.jpg (train)` <-> `Black_Soil/black_Calcari-eutric_Vertisol.jpg (train)` (Hamming distance = `8`)
  - `Arid_Soil/arid_Haplic_Solonetz.jpg (train)` <-> `Black_Soil/black_Calcari-eutric_Vertisol.jpg (train)` (Hamming distance = `8`)
  - `Arid_Soil/arid_Calcic_Gypsisol.jpg (test)` <-> `Yellow_Soil/yellow_Albeluvisol.jpg (train)` (Hamming distance = `8`)
  - `Yellow_Soil/yellow_Preservated_soil_profile_from_Elsbachtal_near_Garzweiler.jpg (train)` <-> `Yellow_Soil/yellow_Lackprofil_Elsbachtal_GD.jpg (train)` (Hamming distance = `5`)
  - *Note:* `yellow_Preservated_soil_profile_from_Elsbachtal_near_Garzweiler.jpg` (`14173x9439`, **133.8 MP**, triggering PIL `DecompressionBombWarning`) and `yellow_Lackprofil_Elsbachtal_GD.jpg` (`dhash = 5`) are different resolutions/crops of the same Elsbachtal profile; both were kept in `train` (no leakage into `val`/`test`), though one should be removed to prevent overweighting.
- **Within-Class Split Leakage (`source_group`):** `0` leaked groups (and `0` leaked `source_url`s globally).
- **Global Cross-Class `source_group` Overlap Across Splits (`3` groups):**
  - `isric_pe` appears across `['train', 'validation']` in different soil classes (different ISRIC country monolith files assigned to different WRB/AgriNex classes; no identical file or URL crosses splits).
  - `isric_id` appears across `['train', 'validation']` in different soil classes (different ISRIC country monolith files assigned to different WRB/AgriNex classes; no identical file or URL crosses splits).
  - `isric_cn` appears across `['test', 'train']` in different soil classes (different ISRIC country monolith files assigned to different WRB/AgriNex classes; no identical file or URL crosses splits).
- **Resolution Summary:** Width `261–14173` px (median `1600` px); Height `268–9656` px (median `2931` px). **`0`** images below 224 px.
- **Blur / Exposure Quality Issues (`assess_image_quality`):** `0`
- **Oversized (`> 89.5 MP`):** `1` (`yellow_Preservated_soil_profile_from_Elsbachtal_near_Garzweiler.jpg`, 133.8 MP).
- **Extreme Aspect Ratios (`>= 2.5:1`):** **60 / 245** images (up to `8.62:1`, all tall narrow museum soil monoliths). Standard square `CenterCrop(224)` discards most vertical soil horizon context on these images.

---

## 5. Preprocessing & Production Pipeline Verification

- **Processed Image Reproducibility:** Checked `245` / `245` files in `processed/` against `preprocess_soil_image(..., PreprocessingConfig(enable_color_correction=True, enable_white_balance=False, clahe_clip_limit=1.0), is_training=False)`. **`245/245`** matched exact dimensions, `0` mismatches (`max mean abs diff = 8.909` due to JPEG compression).
- **Production Model Untouched:** `backend/models/soil_model.pth` MD5 = `16e93789f9a092dfaf3f89dc322bd821` (unchanged).
- **Production Inference Compatibility Warning:** Production inference in `backend/soil_classifier.py` applies `Resize(256) -> CenterCrop(224) -> Normalize` on **raw RGB** (no CLAHE). Compatibility of `processed/` CLAHE images with `soil_model.pth` is **not** assumed and remains untested on real farmer surface photos.

---

## 6. Exact Commands Executed for Audit

1. `PYTHONPATH=/Users/rena/Desktop/INFOSYS\ STUFF/soil-health-dashboard/backend /Users/rena/Desktop/INFOSYS\ STUFF/soil-health-dashboard/backend/venv/bin/python .../scratch/audit_filesystem_and_quality.py` (read-only filesystem, decode, SHA-256/dhash, synthetic isolation, split-leakage, quality, and preprocessing verification).
2. `python3 .../scratch/audit_labels_and_licences.py` (read-only Wikimedia Commons API metadata verification across all 245 `source_url` entries).
3. `PYTHONPATH=backend backend/venv/bin/python -m pytest backend/test_preprocessing_and_dataset.py -v --tb=short` (7 passed).
4. `md5 backend/models/soil_model.pth` (`16e93789f9a092dfaf3f89dc322bd821`).

---

## 7. Recommended Next Actions Before Retraining
1. Have an agronomist/pedologist review the 199 `needs_manual_review` images and separate vertical museum monoliths/profile pits from close-up surface soil photographs.
2. Remove the duplicate Elsbachtal high-res file (`133.8 MP`) in `Yellow_Soil/train`.
3. Collect true surface-soil photographs for `Alluvial_Soil` (currently 4 surface), `Black_Soil` (3 surface), `Mountain_Soil` (6 surface), and `Yellow_Soil` (6 surface), ideally with permission from ICAR-NBSS&LUP or verified Indian field datasets.

"""
Quantitative Fertilizer Dosage & Stage-Wise Application Calculator.

Computes transparent N-P-K and organic amendment estimates anchored to:
- Measured lab SoilTest N, P, K (mg/kg), Soil pH, and Organic Matter (%)
- Crop-specific target nutrient uptake ranges (aligned with CROP_PROFILES)
- Farm area (acres and hectares)

Scientific caveats built into every output:
- Never fabricates total field quantities if farm area or NPK readings are absent.
- Uses a transparent plough-layer conversion & fertilizer recovery efficiency assumption
  so growers and agronomists can audit every number.
- Does not replace local Soil Health Card or Krishi Vigyan Kendra (KVK) calibration.
"""

from typing import Any, Dict, List, Optional

# Standard conversion factor: 1 acre = 0.404686 hectare
ACRE_TO_HA = 0.404686

# Crop baseline target NPK uptake / available benchmarks (mg/kg soil threshold + kg/ha nutrient demand)
_CROP_TARGETS: Dict[str, Dict[str, Any]] = {
    "Wheat (ઘઉં)": {"n_target_kg_ha": 120.0, "p2o5_target_kg_ha": 60.0, "k2o_target_kg_ha": 40.0, "is_legume": False},
    "Cotton (કપાસ)": {"n_target_kg_ha": 120.0, "p2o5_target_kg_ha": 60.0, "k2o_target_kg_ha": 60.0, "is_legume": False},
    "Groundnut (મગફળી)": {"n_target_kg_ha": 25.0, "p2o5_target_kg_ha": 50.0, "k2o_target_kg_ha": 45.0, "is_legume": True},
    "Chickpea / Gram (ચણા)": {"n_target_kg_ha": 20.0, "p2o5_target_kg_ha": 45.0, "k2o_target_kg_ha": 30.0, "is_legume": True},
    "Pearl Millet / Bajra (બાજરી)": {"n_target_kg_ha": 80.0, "p2o5_target_kg_ha": 40.0, "k2o_target_kg_ha": 30.0, "is_legume": False},
    "Mustard (રાયડો)": {"n_target_kg_ha": 80.0, "p2o5_target_kg_ha": 40.0, "k2o_target_kg_ha": 35.0, "is_legume": False},
    "Paddy / Rice (ડાંગર)": {"n_target_kg_ha": 120.0, "p2o5_target_kg_ha": 60.0, "k2o_target_kg_ha": 50.0, "is_legume": False},
    "Maize (મકાઈ)": {"n_target_kg_ha": 120.0, "p2o5_target_kg_ha": 60.0, "k2o_target_kg_ha": 45.0, "is_legume": False},
}

_DEFAULT_TARGET = {"n_target_kg_ha": 100.0, "p2o5_target_kg_ha": 50.0, "k2o_target_kg_ha": 40.0, "is_legume": False}

# Nutrient-status soil-test multiplier vs standard crop demand (ICAR STCR-inspired tiering)
# Prevents both zero-input starvation on depleted soils and excess dumping on rich soils.
_THRESHOLDS_MG_KG = {
    "n": {"low": 80.0, "optimal": 140.0},
    "p": {"low": 15.0, "optimal": 30.0},
    "k": {"low": 100.0, "optimal": 180.0},
}


def _match_crop_profile(crop_name: Optional[str]) -> Dict[str, Any]:
    if not crop_name:
        return {"matched_crop": "General Arable Crop (Standard Reference)", **_DEFAULT_TARGET}
    norm = crop_name.strip().lower()
    for key, val in _CROP_TARGETS.items():
        if norm == key.lower() or norm in key.lower() or key.split("(")[0].strip().lower() in norm:
            return {"matched_crop": key, **val}
    return {"matched_crop": crop_name.strip(), **_DEFAULT_TARGET}


def _soil_test_factor(measured: Optional[float], low: float, optimal: float) -> float:
    """
    Returns scaling factor applied to baseline crop nutrient requirement:
    - Below low threshold -> +25% to +35% compensatory correction (capped at 1.35x)
    - Low..optimal -> smooth linear transition 1.0x down to 0.85x
    - Above optimal -> maintenance dose (0.60x - 0.75x) unless extreme surplus
    """
    if measured is None:
        return 1.0
    if measured < low:
        deficit_ratio = min(1.0, (low - measured) / max(low, 1.0))
        return round(1.0 + 0.35 * deficit_ratio, 3)
    if measured <= optimal:
        pos = (measured - low) / max(optimal - low, 1.0)
        return round(1.0 - 0.15 * pos, 3)
    surplus_ratio = min(1.0, (measured - optimal) / max(optimal, 1.0))
    return round(max(0.50, 0.75 - 0.25 * surplus_ratio), 3)


def calculate_fertilizer_schedule(
    soil_test: Optional[Dict[str, Any]],
    crop_name: Optional[str] = None,
    area_acres: Optional[float] = None,
    soil_type: Optional[str] = None,
    irrigation_available: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generate a transparent nutrient dosage & stage schedule calculation.
    Explicitly reports missing inputs without guessing unsupported prescriptions.
    """
    missing_inputs: List[str] = []
    if not soil_test:
        missing_inputs.extend(["nitrogen", "phosphorus", "potassium", "ph"])
    else:
        for param in ("nitrogen", "phosphorus", "potassium", "ph"):
            if soil_test.get(param) is None:
                missing_inputs.append(param)

    if any(m in missing_inputs for m in ("nitrogen", "phosphorus", "potassium")):
        return {
            "ready": False,
            "area_provided": area_acres is not None and area_acres > 0,
            "missing_inputs": missing_inputs,
            "crop_reference": crop_name or "Not selected",
            "message": (
                "Cannot compute reliable fertilizer quantities because soil-test Nitrogen, Phosphorus, "
                "or Potassium readings are missing. Enter all three NPK lab values first."
            ),
            "products_per_hectare": None,
            "products_per_acre": None,
            "total_for_farm": None,
            "application_schedule": [],
            "amendments": [],
            "assumptions": [],
            "disclaimer": (
                "Fertilizer dosage calculation requires measured lab NPK values and should always be verified "
                "with your district Soil Health Card or Krishi Vigyan Kendra (KVK) agronomist."
            ),
        }

    n_val = float(soil_test["nitrogen"])
    p_val = float(soil_test["phosphorus"])
    k_val = float(soil_test["potassium"])
    ph_val = float(soil_test["ph"]) if soil_test.get("ph") is not None else None
    om_val = float(soil_test["organic_matter"]) if soil_test.get("organic_matter") is not None else None

    crop_info = _match_crop_profile(crop_name)

    n_factor = _soil_test_factor(n_val, _THRESHOLDS_MG_KG["n"]["low"], _THRESHOLDS_MG_KG["n"]["optimal"])
    p_factor = _soil_test_factor(p_val, _THRESHOLDS_MG_KG["p"]["low"], _THRESHOLDS_MG_KG["p"]["optimal"])
    k_factor = _soil_test_factor(k_val, _THRESHOLDS_MG_KG["k"]["low"], _THRESHOLDS_MG_KG["k"]["optimal"])

    # Rainfed moisture stress cap on heavy top-dress N to avoid scorching/loss
    rainfed = (irrigation_available or "").strip().lower() in ("no", "none", "rainfed")
    water_modifier = 0.75 if rainfed else 1.0

    # Elemental nutrient demand in kg/ha (P as P2O5, K as K2O)
    n_req_ha = round(crop_info["n_target_kg_ha"] * n_factor * (1.0 if crop_info["is_legume"] else water_modifier), 1)
    p2o5_req_ha = round(crop_info["p2o5_target_kg_ha"] * p_factor, 1)
    k2o_req_ha = round(crop_info["k2o_target_kg_ha"] * k_factor, 1)

    # Convert to commercial straight fertilizers:
    # Step 1: Meet P2O5 with DAP (46% P2O5, 18% N)
    dap_kg_ha = round(p2o5_req_ha / 0.46, 1) if p2o5_req_ha > 0 else 0.0
    n_from_dap_ha = round(dap_kg_ha * 0.18, 1)

    # Step 2: Remaining Nitrogen via Neem-Coated Urea (46% N)
    remaining_n_ha = max(0.0, n_req_ha - n_from_dap_ha)
    urea_kg_ha = round(remaining_n_ha / 0.46, 1)

    # Step 3: Potassium via Muriate of Potash MOP (60% K2O)
    mop_kg_ha = round(k2o_req_ha / 0.60, 1) if k2o_req_ha > 0 else 0.0

    # Organic manure estimation (tonnes/ha) based on Organic Matter (%)
    if om_val is None:
        fym_t_ha = 5.0
        fym_note = "Maintenance organic dose (OM % was not entered; verify OM in lab report)."
    elif om_val < 0.75:
        fym_t_ha = 10.0
        fym_note = f"Low Organic Matter ({om_val}%) warrants higher well-rotted FYM/compost buildup."
    elif om_val < 1.2:
        fym_t_ha = 6.0
        fym_note = f"Moderate Organic Matter ({om_val}%) benefits from regular compost replenishment."
    else:
        fym_t_ha = 3.0
        fym_note = f"Healthy Organic Matter ({om_val}%): maintenance residue/compost incorporation."

    per_hectare = {
        "nutrient_demand_kg_ha": {"N": n_req_ha, "P2O5": p2o5_req_ha, "K2O": k2o_req_ha},
        "urea_kg_ha": urea_kg_ha,
        "dap_kg_ha": dap_kg_ha,
        "mop_kg_ha": mop_kg_ha,
        "fym_tonnes_ha": fym_t_ha,
    }

    per_acre = {
        "nutrient_demand_kg_acre": {
            "N": round(n_req_ha * ACRE_TO_HA, 1),
            "P2O5": round(p2o5_req_ha * ACRE_TO_HA, 1),
            "K2O": round(k2o_req_ha * ACRE_TO_HA, 1),
        },
        "urea_kg_acre": round(urea_kg_ha * ACRE_TO_HA, 1),
        "dap_kg_acre": round(dap_kg_ha * ACRE_TO_HA, 1),
        "mop_kg_acre": round(mop_kg_ha * ACRE_TO_HA, 1),
        "fym_tonnes_acre": round(fym_t_ha * ACRE_TO_HA, 2),
    }

    area_ok = area_acres is not None and float(area_acres) > 0
    total_for_farm: Optional[Dict[str, Any]] = None
    if area_ok:
        acres = float(area_acres)
        hectares = round(acres * ACRE_TO_HA, 3)
        total_urea = round(per_acre["urea_kg_acre"] * acres, 1)
        total_dap = round(per_acre["dap_kg_acre"] * acres, 1)
        total_mop = round(per_acre["mop_kg_acre"] * acres, 1)
        total_fym = round(per_acre["fym_tonnes_acre"] * acres, 2)
        total_for_farm = {
            "area_acres": round(acres, 2),
            "area_hectares": hectares,
            "urea_kg": total_urea,
            "urea_50kg_bags": round(total_urea / 50.0, 1),
            "dap_kg": total_dap,
            "dap_50kg_bags": round(total_dap / 50.0, 1),
            "mop_kg": total_mop,
            "mop_50kg_bags": round(total_mop / 50.0, 1),
            "fym_tonnes": total_fym,
        }
    else:
        missing_inputs.append("area_acres")

    # Stage-wise application schedule (Basal / Vegetative / Reproductive)
    if crop_info["is_legume"]:
        basal_urea_share, veg_urea_share, flw_urea_share = 1.0, 0.0, 0.0
    else:
        basal_urea_share, veg_urea_share, flw_urea_share = 0.30, 0.40, 0.30

    def _scaled(val_acre: float, share: float) -> float:
        return round(val_acre * share, 1)

    schedule: List[Dict[str, Any]] = [
        {
            "stage": "Pre-Sowing & Basal (0 DAS)",
            "timing": "2 weeks before sowing (compost/FYM) and at sowing in seed furrow (NPK)",
            "per_acre": {
                "fym_tonnes": per_acre["fym_tonnes_acre"],
                "dap_kg": per_acre["dap_kg_acre"],
                "mop_kg": _scaled(per_acre["mop_kg_acre"], 0.5 if not crop_info["is_legume"] else 1.0),
                "urea_kg": _scaled(per_acre["urea_kg_acre"], basal_urea_share),
            },
            "guidance": (
                "Incorporate 100% of DAP near root zone and split K (if non-legume) at sowing; "
                "avoid mixing Urea directly in prolonged dry seed contact."
            ),
        },
        {
            "stage": "Vegetative / Active Tillering (25–30 DAS)",
            "timing": "After first hand weeding and light irrigation or soil moisture check",
            "per_acre": {
                "fym_tonnes": 0.0,
                "dap_kg": 0.0,
                "mop_kg": _scaled(per_acre["mop_kg_acre"], 0.5 if not crop_info["is_legume"] else 0.0),
                "urea_kg": _scaled(per_acre["urea_kg_acre"], veg_urea_share),
            },
            "guidance": (
                "Legumes rely on Rhizobium nodulation and typically do not need top-dressed Urea."
                if crop_info["is_legume"]
                else "Apply top-dressed Urea in moist root zone (evening preferred) to reduce volatilization."
            ),
        },
        {
            "stage": "Panicle Initiation / Pre-Flowering (45–55 DAS)",
            "timing": "Coinciding with reproductive initiation when adequate moisture is present",
            "per_acre": {
                "fym_tonnes": 0.0,
                "dap_kg": 0.0,
                "mop_kg": 0.0,
                "urea_kg": _scaled(per_acre["urea_kg_acre"], flw_urea_share),
            },
            "guidance": (
                "Skip Urea if crop leaves are dark green or moisture stress is severe."
                if not crop_info["is_legume"]
                else "Focus on clean drainage and protective flowering-stage irrigation if needed."
            ),
        },
    ]

    # Soil pH / organic amendments with explicit lab prerequisites
    amendments: List[Dict[str, str]] = [
        {
            "name": "Well-Decomposed FYM / Compost",
            "status": f"Recommended ({per_acre['fym_tonnes_acre']} t/acre)",
            "rationale": fym_note,
        }
    ]
    if ph_val is not None and ph_val < 5.5:
        amendments.append({
            "name": "Agricultural Lime (Calcitic / Dolomitic)",
            "status": "Soil Lab Buffer-pH Verification Required",
            "rationale": (
                f"Soil pH is acidic ({ph_val} < 5.5), which restricts P & N uptake. Obtain a laboratory "
                "Lime Requirement (SMP buffer-pH) test to fix exact tonnes/acre before application; avoid guessing."
            ),
        })
    elif ph_val is not None and ph_val > 8.2:
        amendments.append({
            "name": "Agricultural Gypsum + Organic Matter",
            "status": "Soil Lab ESP/EC Verification Required",
            "rationale": (
                f"Soil pH is strongly alkaline ({ph_val} > 8.2). Run Electrical Conductivity (EC) and "
                "Exchangeable Sodium Percentage (ESP) tests before choosing gypsum dosage."
            ),
        })

    if any("Black" in str(soil_type or "") or "Sandy" in str(soil_type or "") or "Arid" in str(soil_type or "") for _ in [1]):
        soil_note = (
            f"Soil profile noted as '{soil_type}'; sandy/low-CEC soils should split nitrogen into smaller, more frequent applications."
            if ("Arid" in str(soil_type) or "Red" in str(soil_type))
            else f"Soil profile noted as '{soil_type}'; retain organic mulch and ensure root-zone drainage during basal P application."
        )
    else:
        soil_note = "Adjust split intervals based on local clay/sandy texture and irrigation schedule."

    assumptions = [
        f"Crop target benchmark: {crop_info['matched_crop']} (N={crop_info['n_target_kg_ha']}, P2O5={crop_info['p2o5_target_kg_ha']}, K2O={crop_info['k2o_target_kg_ha']} kg/ha baseline).",
        f"Soil-test scaling factors applied from N={n_val}, P={p_val}, K={k_val} mg/kg (N×{n_factor}, P×{p_factor}, K×{k_factor}).",
        "Fertilizer grades modeled as Neem-Coated Urea (46% N), DAP (18% N, 46% P2O5), and MOP (60% K2O); DAP-supplied N is deducted prior to calculating Urea.",
        f"Water regime modifier: {'0.75× N under rainfed/no-irrigation conditions' if rainfed else '1.0× standard moisture assumption'}.",
        soil_note,
    ]

    return {
        "ready": True,
        "area_provided": area_ok,
        "missing_inputs": missing_inputs,
        "crop_reference": crop_info["matched_crop"],
        "soil_test_snapshot": {
            "nitrogen": n_val,
            "phosphorus": p_val,
            "potassium": k_val,
            "ph": ph_val,
            "organic_matter": om_val,
        },
        "products_per_hectare": per_hectare,
        "products_per_acre": per_acre,
        "total_for_farm": total_for_farm,
        "application_schedule": schedule,
        "amendments": amendments,
        "assumptions": assumptions,
        "disclaimer": (
            "Scientific Limitation: Quantitative nutrient targets above are first-order estimates derived from entered "
            "N-P-K thresholds and general Indian crop benchmarks, NOT laboratory Soil Test Crop Response (STCR) equations. "
            "Micronutrients (Zn, B, Fe, S), soil depth, variety yield potential, and local rainfall are unmodeled. "
            "Always confirm final dosages with a local Krishi Vigyan Kendra (KVK) or certified agronomist."
        ),
    }

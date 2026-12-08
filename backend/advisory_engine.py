"""
AgriNex Combined AI Soil Health & Crop Advisory Engine.

Combines:
1. Visual surface observations from OpenCV + MobileNetV3-Small classification.
2. Quantitative soil test measurements (NPK, pH, organic matter, moisture).
3. Grounded agronomic rules (ICAR / FAO reference ranges) for cross-source
   synthesis, crop suitability ranking, and safe soil improvement guidance.
"""

import os
from typing import Dict, Any, List, Optional
import cv2
import numpy as np

from soil_classifier import SOIL_INFO, MODEL_NAME, MODEL_VERSION
from nutrient_classifier import nutrient_classifier_service
from fertilizer_calculator import calculate_fertilizer_schedule

ADVISORY_VERSION = "1.0.0-agronomic-rules"


# ── OpenCV Visual Surface Feature Extraction ──────────────────────────────────

def extract_visual_observations(
    image_path: Optional[str],
    predicted_soil_type: Optional[str],
    confidence: Optional[float],
) -> Dict[str, Any]:
    """
    Extract honest, non-chemical surface observations from a soil photograph using OpenCV.
    Explicitly avoids inferring chemical NPK, pH, or exact organic matter from RGB pixels.
    """
    if not image_path or not os.path.isfile(image_path):
        return {
            "image_analyzed": False,
            "predicted_soil_type": predicted_soil_type,
            "predicted_soil_name": (
                SOIL_INFO[predicted_soil_type]["name_en"]
                if predicted_soil_type and predicted_soil_type in SOIL_INFO
                else (predicted_soil_type.replace("_", " ") if predicted_soil_type else None)
            ),
            "confidence": confidence,
            "colour_appearance": "Not available (no accessible soil photograph provided).",
            "surface_texture": "Not available.",
            "moisture_visual_cue": "Not available.",
            "crusting_compaction_cue": "Not available.",
            "debris_stones_cue": "Not available.",
            "visual_warnings": [],
            "limitation_note": (
                "An RGB soil photograph cannot measure chemical NPK concentrations, soil pH, "
                "or exact organic matter percentages. Visual cues are possibilities only."
            ),
        }

    bgr = cv2.imread(image_path)
    if bgr is None:
        return extract_visual_observations(None, predicted_soil_type, confidence)

    # Resize for consistent feature statistics
    resized = cv2.resize(bgr, (256, 256))
    rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
    hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)

    mean_r, mean_g, mean_b = [float(x) for x in np.mean(rgb, axis=(0, 1))]
    mean_h, mean_s, mean_v = [float(x) for x in np.mean(hsv, axis=(0, 1))]
    brightness_std = float(np.std(gray))
    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    edges = cv2.Canny(gray, 60, 150)
    edge_density = float(np.mean(edges > 0))  # 0..1

    # 1. Colour & appearance
    if mean_v < 75 and brightness_std < 45:
        colour_desc = "Dark brown to black surface tone (commonly seen in basaltic/humus-rich soils, though dark colour alone does not confirm high nitrogen or fertility)."
    elif mean_r > mean_g * 1.18 and mean_r > mean_b * 1.35:
        colour_desc = "Reddish to rusty brown tone (visually consistent with iron-oxide-rich soils such as Red or Laterite soils)."
    elif mean_r > 135 and mean_g > 110 and mean_b < 95 and (mean_r - mean_g) < 35:
        colour_desc = "Yellowish-brown to ochre surface tone (often associated with hydrated iron oxides or silty deposits)."
    elif mean_v > 155 and mean_s < 55:
        colour_desc = "Light grey, pale tan, or ash-coloured surface (typical of dry sandy or light alluvial silt surfaces)."
    else:
        colour_desc = "Medium brown to earthy loamy tone."

    # 2. Surface texture & particle characteristics
    if laplacian_var > 250 and edge_density > 0.14:
        texture_desc = "Coarse, granular, or cloddy surface texture with high micro-relief."
    elif laplacian_var < 60 and edge_density < 0.05:
        texture_desc = "Relatively smooth or fine-grained surface with low visible aggregation."
    else:
        texture_desc = "Moderately aggregated loamy/crumbly surface texture."

    # 3. Visible dryness or excessive moisture indicators (possibilities only)
    visual_warnings: List[str] = []
    if mean_v > 150 and mean_s < 65:
        moisture_cue = "Surface appears dry and pale; possible low surface moisture (visual indicator only — verify with moisture reading)."
        visual_warnings.append("Possible surface dryness")
    elif mean_v < 70 and np.percentile(gray, 98) > 200:
        moisture_cue = "Dark surface with specular highlights suggests possible high surface moisture or wetness."
        visual_warnings.append("Possible high surface moisture")
    else:
        moisture_cue = "No extreme surface dryness or waterlogging sheen is visually obvious."

    # 4. Surface crusting or compaction indicators
    if laplacian_var < 55 and brightness_std < 30 and mean_v > 115:
        crusting_cue = "Smooth, uniform, light-toned surface suggests possible surface crusting or sealing (confirm in field by checking infiltration)."
        visual_warnings.append("Possible surface crusting or compaction")
    elif edge_density > 0.18 and laplacian_var > 400:
        crusting_cue = "Pronounced cracks or hard clod edges visible; possible compaction or shrink-swell cracking."
        visual_warnings.append("Possible surface cracking or clod compaction")
    else:
        crusting_cue = "No strong visual signs of severe surface crusting."

    # 5. Visible stones, debris, or organic residue
    if brightness_std > 52 and edge_density > 0.15:
        debris_cue = "High visual contrast across surface patches suggests possible gravel, stones, or mixed crop residue."
    else:
        debris_cue = "Surface appears fairly uniform without heavy coarse stone scatter."

    soil_name = (
        SOIL_INFO[predicted_soil_type]["name_en"]
        if predicted_soil_type and predicted_soil_type in SOIL_INFO
        else (predicted_soil_type.replace("_", " ") if predicted_soil_type else "Unclassified")
    )

    return {
        "image_analyzed": True,
        "predicted_soil_type": predicted_soil_type,
        "predicted_soil_name": soil_name,
        "confidence": round(confidence, 2) if confidence is not None else None,
        "colour_appearance": colour_desc,
        "surface_texture": texture_desc,
        "moisture_visual_cue": moisture_cue,
        "crusting_compaction_cue": crusting_cue,
        "debris_stones_cue": debris_cue,
        "visual_warnings": visual_warnings,
        "metrics": {
            "mean_brightness": round(mean_v, 1),
            "texture_sharpness": round(laplacian_var, 1),
            "edge_density": round(edge_density, 3),
        },
        "limitation_note": (
            "Important: An ordinary RGB soil photograph cannot measure chemical NPK nutrient levels, "
            "soil pH, or exact organic matter percentages. Visual observations represent surface possibilities "
            "only and are combined below with your actual soil test measurements."
        ),
    }


# ── Soil Test Interpretation (ICAR / FAO General Agronomic Ranges) ────────────

def interpret_soil_test(soil_test: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Interpret actual farmer-entered soil test readings using general agronomic ranges.
    Never invents missing readings.
    """
    if not soil_test:
        return {
            "test_provided": False,
            "parameters": {},
            "deficiencies": [],
            "excesses": [],
            "concerns": ["No laboratory or field soil test readings were provided."],
            "missing_parameters": ["Nitrogen (N)", "Phosphorus (P)", "Potassium (K)", "Soil pH", "Organic Matter", "Moisture"],
            "reference_note": "Ranges follow general ICAR Soil Health Card / FAO guidelines (mg/kg for N, P, K; % for OM and moisture).",
        }

    n = soil_test.get("nitrogen")
    p = soil_test.get("phosphorus")
    k = soil_test.get("potassium")
    ph = soil_test.get("ph")
    om = soil_test.get("organic_matter")
    moisture = soil_test.get("moisture")

    params: Dict[str, Any] = {}
    deficiencies: List[str] = []
    excesses: List[str] = []
    concerns: List[str] = []
    missing: List[str] = []

    # Nitrogen (mg/kg)
    if n is None:
        missing.append("Nitrogen (N)")
        params["nitrogen"] = {"value": None, "unit": "mg/kg", "status": "Not provided", "note": "Not provided."}
    elif n < 50:
        params["nitrogen"] = {"value": n, "unit": "mg/kg", "status": "Very Low / Deficient", "note": "Severely low available nitrogen; limits leaf and vegetative growth."}
        deficiencies.append("nitrogen_deficient")
        concerns.append(f"Severe Nitrogen deficiency ({n} mg/kg; general adequate range 100–280 mg/kg).")
    elif n < 100:
        params["nitrogen"] = {"value": n, "unit": "mg/kg", "status": "Low", "note": "Below optimal range; supplementary nitrogen or legume rotation is needed."}
        deficiencies.append("nitrogen_low")
        concerns.append(f"Low Nitrogen ({n} mg/kg; optimal 100–280 mg/kg).")
    elif n <= 280:
        params["nitrogen"] = {"value": n, "unit": "mg/kg", "status": "Optimal", "note": "Adequate available nitrogen for most field crops."}
    else:
        params["nitrogen"] = {"value": n, "unit": "mg/kg", "status": "High / Excessive", "note": "Excessive nitrogen increases lodging, pest susceptibility, and leaching risk."}
        excesses.append("nitrogen_excess")
        concerns.append(f"Excessive Nitrogen ({n} mg/kg; >280 mg/kg risks leaching and excessive vegetative growth).")

    # Phosphorus (mg/kg)
    if p is None:
        missing.append("Phosphorus (P)")
        params["phosphorus"] = {"value": None, "unit": "mg/kg", "status": "Not provided", "note": "Not provided."}
    elif p < 15:
        params["phosphorus"] = {"value": p, "unit": "mg/kg", "status": "Deficient", "note": "Low phosphorus restricts root development, flowering, and seed set."}
        deficiencies.append("phosphorus_deficient")
        concerns.append(f"Phosphorus deficiency ({p} mg/kg; optimal 25–50 mg/kg).")
    elif p < 25:
        params["phosphorus"] = {"value": p, "unit": "mg/kg", "status": "Low", "note": "Moderately low phosphorus; starter P management recommended."}
        deficiencies.append("phosphorus_low")
        concerns.append(f"Low Phosphorus ({p} mg/kg; optimal 25–50 mg/kg).")
    elif p <= 60:
        params["phosphorus"] = {"value": p, "unit": "mg/kg", "status": "Optimal", "note": "Adequate phosphorus availability."}
    else:
        params["phosphorus"] = {"value": p, "unit": "mg/kg", "status": "High / Excessive", "note": "Excessive phosphorus can tie up zinc and iron micronutrients."}
        excesses.append("phosphorus_excess")
        concerns.append(f"High/Excessive Phosphorus ({p} mg/kg; >60 mg/kg may induce zinc/iron lockup).")

    # Potassium (mg/kg)
    if k is None:
        missing.append("Potassium (K)")
        params["potassium"] = {"value": None, "unit": "mg/kg", "status": "Not provided", "note": "Not provided."}
    elif k < 80:
        params["potassium"] = {"value": k, "unit": "mg/kg", "status": "Deficient", "note": "Low potassium weakens drought tolerance, disease resistance, and grain filling."}
        deficiencies.append("potassium_deficient")
        concerns.append(f"Potassium deficiency ({k} mg/kg; optimal 120–250 mg/kg).")
    elif k < 120:
        params["potassium"] = {"value": k, "unit": "mg/kg", "status": "Low", "note": "Slightly low potassium; monitor for potassium-demanding crops."}
        deficiencies.append("potassium_low")
        concerns.append(f"Low Potassium ({k} mg/kg; optimal 120–250 mg/kg).")
    elif k <= 300:
        params["potassium"] = {"value": k, "unit": "mg/kg", "status": "Optimal", "note": "Adequate potassium for crop water regulation and quality."}
    else:
        params["potassium"] = {"value": k, "unit": "mg/kg", "status": "High / Excessive", "note": "Very high potassium can compete with magnesium/calcium uptake."}
        excesses.append("potassium_excess")
        concerns.append(f"Excessive Potassium ({k} mg/kg; >300 mg/kg may antagonize Mg/Ca uptake).")

    # Soil pH
    if ph is None:
        missing.append("Soil pH")
        params["ph"] = {"value": None, "unit": "pH", "status": "Not provided", "note": "Not provided."}
    elif ph < 5.5:
        params["ph"] = {"value": ph, "unit": "pH", "status": "Strongly Acidic", "note": "Strongly acidic soil reduces P, Ca, Mg availability and risks aluminium toxicity."}
        concerns.append(f"Acidic soil (pH {ph}; optimal 6.5–7.5).")
    elif ph < 6.2:
        params["ph"] = {"value": ph, "unit": "pH", "status": "Slightly Acidic", "note": "Mildly acidic; suitable for acid-tolerant crops but monitor P availability."}
        concerns.append(f"Slightly acidic soil (pH {ph}).")
    elif ph <= 7.5:
        params["ph"] = {"value": ph, "unit": "pH", "status": "Neutral (Optimal)", "note": "Ideal pH range for maximum nutrient availability across most crops."}
    elif ph <= 8.2:
        params["ph"] = {"value": ph, "unit": "pH", "status": "Slightly Alkaline", "note": "Mildly alkaline; iron, zinc, and phosphorus availability may be reduced."}
        concerns.append(f"Slightly alkaline soil (pH {ph}).")
    else:
        params["ph"] = {"value": ph, "unit": "pH", "status": "Strongly Alkaline", "note": "Strongly alkaline (pH > 8.2); high risk of micronutrient lockup and possible sodicity."}
        concerns.append(f"Strongly alkaline soil (pH {ph}; test EC/ESP before applying amendments).")

    # Organic Matter (%)
    if om is None:
        missing.append("Organic Matter (%)")
        params["organic_matter"] = {"value": None, "unit": "%", "status": "Not provided", "note": "Organic matter percentage was not entered."}
    elif om < 0.75:
        params["organic_matter"] = {"value": om, "unit": "%", "status": "Very Low", "note": "Very low organic matter limits water retention, microbial activity, and soil structure."}
        concerns.append(f"Very low Organic Matter ({om}%; target >1.5%).")
    elif om < 1.5:
        params["organic_matter"] = {"value": om, "unit": "%", "status": "Low", "note": "Low organic matter; adding compost/FYM will improve fertility and moisture holding."}
        concerns.append(f"Low Organic Matter ({om}%; target >1.5%).")
    elif om <= 4.0:
        params["organic_matter"] = {"value": om, "unit": "%", "status": "Optimal", "note": "Healthy organic matter supporting soil structure and nutrient cycling."}
    else:
        params["organic_matter"] = {"value": om, "unit": "%", "status": "High", "note": "Rich organic matter content."}

    # Moisture (%)
    if moisture is None:
        missing.append("Moisture (%)")
        params["moisture"] = {"value": None, "unit": "%", "status": "Not provided", "note": "Soil moisture percentage was not entered."}
    elif moisture < 15:
        params["moisture"] = {"value": moisture, "unit": "%", "status": "Low / Dry", "note": "Low moisture restricts nutrient uptake and seed germination."}
        concerns.append(f"Low Soil Moisture ({moisture}%; moisture conservation/irrigation needed).")
    elif moisture <= 55:
        params["moisture"] = {"value": moisture, "unit": "%", "status": "Adequate", "note": "Suitable moisture level for root activity."}
    else:
        params["moisture"] = {"value": moisture, "unit": "%", "status": "High / Waterlogged Risk", "note": "Excessive moisture reduces root aeration and increases root rot risk."}
        concerns.append(f"High Soil Moisture ({moisture}%; ensure adequate drainage).")

    return {
        "test_provided": True,
        "parameters": params,
        "deficiencies": deficiencies,
        "excesses": excesses,
        "concerns": concerns,
        "missing_parameters": missing,
        "reference_note": (
            "Interpretation uses general ICAR Soil Health Card & FAO agronomic reference ranges "
            "(N, P, K in mg/kg; Organic Matter & Moisture in %). Local soil texture and crop demand "
            "can shift exact thresholds."
        ),
    }


# ── Cross-Source Synthesis & Problem Identification ───────────────────────────

def synthesize_combined_assessment(
    visual: Dict[str, Any],
    test_interp: Dict[str, Any],
    farm: Dict[str, Any],
    season: Optional[str],
    irrigation: Optional[str],
) -> Dict[str, Any]:
    """
    Combine visual image observations with soil test readings to produce
    a unified assessment, explicit cross-source insights, and problem list.
    """
    problems: List[Dict[str, str]] = []
    cross_notes: List[str] = []
    uncertainties: List[str] = []

    pred_type = visual.get("predicted_soil_type")
    params = test_interp.get("parameters", {})
    n_val = params.get("nitrogen", {}).get("value")
    p_val = params.get("phosphorus", {}).get("value")
    k_val = params.get("potassium", {}).get("value")
    ph_val = params.get("ph", {}).get("value")
    om_val = params.get("organic_matter", {}).get("value")
    moist_val = params.get("moisture", {}).get("value")
    visual_warnings = visual.get("visual_warnings", [])

    # Cross-source insight 1: Dark soil colour vs actual N / OM
    if pred_type == "Black_Soil" or "Dark brown to black" in visual.get("colour_appearance", ""):
        if (n_val is not None and n_val < 100) or (om_val is not None and om_val < 1.5):
            cross_notes.append(
                "Colour vs. Fertility Check: Although the soil photograph shows a dark/Black Soil appearance, "
                "your soil test confirms low nitrogen or organic matter. Dark basaltic colour does NOT guarantee "
                "high available nutrients—fertilizer and organic matter management are still required."
            )

    # Cross-source insight 2: Dry/crusted surface + low OM / low moisture
    has_dry_visual = "Possible surface dryness" in visual_warnings
    has_crust_visual = any("crusting" in w.lower() or "compaction" in w.lower() or "cracking" in w.lower() for w in visual_warnings)
    if (has_dry_visual or has_crust_visual) and ((om_val is not None and om_val < 1.5) or (moist_val is not None and moist_val < 20)):
        cross_notes.append(
            "Moisture & Structure Alignment: Visual signs of surface dryness/crusting align with low organic matter "
            "or low measured moisture, indicating poor water-holding capacity and potential surface sealing."
        )
        problems.append({
            "code": "moisture_retention_structure",
            "title": "Poor Moisture Retention & Surface Crusting Risk",
            "severity": "High",
            "evidence": "Visual surface dryness/crusting combined with low organic matter/moisture reading.",
        })
    elif has_crust_visual:
        problems.append({
            "code": "compaction_crusting",
            "title": "Possible Surface Crusting or Compaction",
            "severity": "Moderate",
            "evidence": "Observed on soil surface image (confirm in field by testing water infiltration).",
        })

    # Cross-source insight 3: Laterite / Red soil + Acidic pH
    if pred_type in ("Laterite_Soil", "Red_Soil") and ph_val is not None and ph_val < 6.0:
        cross_notes.append(
            "Soil Type & pH Alignment: The visual classification (Red/Laterite iron-rich soil) aligns with "
            f"the acidic soil test (pH {ph_val}). Iron oxides in acidic soils can lock up phosphorus."
        )

    # Cross-source insight 4: Arid/Sandy visual + low OM/moisture
    if pred_type == "Arid_Soil" and ((om_val is not None and om_val < 1.5) or (moist_val is not None and moist_val < 20)):
        cross_notes.append(
            "Sandy/Arid Profile Alignment: Arid soil characteristics combined with low organic matter/moisture "
            "indicate rapid drainage and high nutrient leaching risk."
        )

    # Problems from Soil Test
    if n_val is not None and n_val < 100:
        problems.append({
            "code": "nitrogen_deficiency",
            "title": "Nitrogen Deficiency" if n_val < 50 else "Low Available Nitrogen",
            "severity": "High" if n_val < 50 else "Moderate",
            "evidence": f"Soil test Nitrogen = {n_val} mg/kg (below 100 mg/kg).",
        })
    elif n_val is not None and n_val > 280:
        problems.append({
            "code": "nitrogen_excess",
            "title": "Excessive Nitrogen",
            "severity": "Moderate",
            "evidence": f"Soil test Nitrogen = {n_val} mg/kg (above 280 mg/kg).",
        })

    if p_val is not None and p_val < 25:
        problems.append({
            "code": "phosphorus_deficiency",
            "title": "Phosphorus Deficiency" if p_val < 15 else "Low Available Phosphorus",
            "severity": "High" if p_val < 15 else "Moderate",
            "evidence": f"Soil test Phosphorus = {p_val} mg/kg (below 25 mg/kg).",
        })
    elif p_val is not None and p_val > 60:
        problems.append({
            "code": "phosphorus_excess",
            "title": "Excessive Phosphorus",
            "severity": "Moderate",
            "evidence": f"Soil test Phosphorus = {p_val} mg/kg (above 60 mg/kg).",
        })

    if k_val is not None and k_val < 120:
        problems.append({
            "code": "potassium_deficiency",
            "title": "Potassium Deficiency" if k_val < 80 else "Low Available Potassium",
            "severity": "High" if k_val < 80 else "Moderate",
            "evidence": f"Soil test Potassium = {k_val} mg/kg (below 120 mg/kg).",
        })
    elif k_val is not None and k_val > 300:
        problems.append({
            "code": "potassium_excess",
            "title": "Excessive Potassium",
            "severity": "Moderate",
            "evidence": f"Soil test Potassium = {k_val} mg/kg (above 300 mg/kg).",
        })

    if ph_val is not None and ph_val < 6.0:
        problems.append({
            "code": "acidic_soil",
            "title": "Acidic Soil Condition",
            "severity": "High" if ph_val < 5.5 else "Moderate",
            "evidence": f"Soil test pH = {ph_val} (below 6.0).",
        })
    elif ph_val is not None and ph_val > 7.8:
        problems.append({
            "code": "alkaline_soil",
            "title": "Alkaline Soil Condition",
            "severity": "High" if ph_val > 8.2 else "Moderate",
            "evidence": f"Soil test pH = {ph_val} (above 7.8).",
        })

    if om_val is not None and om_val < 1.5:
        problems.append({
            "code": "low_organic_matter",
            "title": "Low Organic Matter",
            "severity": "High" if om_val < 0.75 else "Moderate",
            "evidence": f"Soil test Organic Matter = {om_val}% (below 1.5%).",
        })

    if moist_val is not None and moist_val < 15:
        if not any(p["code"] == "moisture_retention_structure" for p in problems):
            problems.append({
                "code": "low_moisture",
                "title": "Low Soil Moisture",
                "severity": "Moderate",
                "evidence": f"Soil test Moisture = {moist_val}% (below 15%).",
            })
    elif moist_val is not None and moist_val > 55:
        problems.append({
            "code": "excess_moisture",
            "title": "Excess Soil Moisture / Drainage Concern",
            "severity": "Moderate",
            "evidence": f"Soil test Moisture = {moist_val}% (above 55%).",
        })

    # Overall qualitative status (no arbitrary numeric score)
    high_count = sum(1 for p in problems if p["severity"] == "High")
    total_count = len(problems)
    if high_count >= 2 or total_count >= 5:
        overall_status = "Critical"
    elif high_count == 1 or total_count >= 3:
        overall_status = "Needs Attention"
    elif total_count >= 1:
        overall_status = "Moderate"
    else:
        overall_status = "Healthy"

    # Uncertainties & Missing Info
    if not visual.get("image_analyzed"):
        uncertainties.append("No accessible soil image was analyzed; surface texture and crusting could not be visually inspected.")
    elif (visual.get("confidence") or 0) < 50:
        uncertainties.append(
            f"Visual soil classification confidence is moderate ({visual.get('confidence')}%). "
            "Surface lighting or angle may blur visual distinction between similar soil types."
        )
    if not test_interp.get("test_provided"):
        uncertainties.append("No soil test readings were provided; chemical fertility (NPK, pH) remains unconfirmed.")
    elif test_interp.get("missing_parameters"):
        uncertainties.append(f"Missing soil test parameters: {', '.join(test_interp['missing_parameters'])}.")

    if not farm.get("location"):
        uncertainties.append("Farm location/region was not specified; regional climate suitability could not be tailored.")
    if not season:
        uncertainties.append("Target cropping season (Kharif/Rabi/Summer) was not specified.")
    if not irrigation:
        uncertainties.append("Irrigation availability was not specified; water-intensive crops are qualified accordingly.")

    if ph_val is not None and ph_val > 8.2:
        uncertainties.append("For pH > 8.2, Electrical Conductivity (EC) and Exchangeable Sodium Percentage (ESP) tests are needed to check salinity/sodicity.")
    if ph_val is not None and ph_val < 5.5:
        uncertainties.append("For pH < 5.5, a laboratory Lime Requirement (buffer pH) test is needed before applying agricultural lime.")

    if not cross_notes:
        if visual.get("image_analyzed") and test_interp.get("test_provided"):
            cross_notes.append(
                "The image classifier identifies the broader soil category and surface structure, while your "
                "soil test confirms the exact chemical nutrient and pH profile required for crop and amendment planning."
            )
        else:
            cross_notes.append(
                "Combining both an uploaded soil photograph and laboratory soil test readings provides the most complete assessment."
            )

    summary = (
        f"Overall soil health is rated '{overall_status}' based on {len(problems)} identified issue(s). "
        + (f"Visual classification indicates {visual.get('predicted_soil_name')} ({visual.get('confidence')}% confidence). " if visual.get("image_analyzed") else "")
        + ("Chemical readings were evaluated from your entered soil test." if test_interp.get("test_provided") else "Chemical readings were not provided.")
    )

    return {
        "overall_status": overall_status,
        "summary": summary,
        "image_evidence": [
            visual.get("colour_appearance"),
            visual.get("surface_texture"),
            visual.get("moisture_visual_cue"),
            visual.get("crusting_compaction_cue"),
        ],
        "soil_test_evidence": test_interp.get("concerns", []) or ["All provided soil test parameters are within optimal ranges."],
        "cross_source_synthesis": cross_notes,
        "problems": problems,
        "uncertainties_and_additional_tests": uncertainties,
    }


# ── Crop Recommendation Engine ────────────────────────────────────────────────

CROP_PROFILES = [
    {
        "name": "Wheat (ઘઉં)",
        "seasons": ["Rabi"],
        "preferred_classes": ["Alluvial_Soil", "Black_Soil", "Mountain_Soil"],
        "ideal_ph": (6.0, 7.5),
        "min_n": 90,
        "min_p": 25,
        "min_k": 100,
        "water_need": "Medium",
        "nutrient_req": "Medium-High N, adequate P for tillering, moderate K.",
    },
    {
        "name": "Cotton (કપાસ)",
        "seasons": ["Kharif"],
        "preferred_classes": ["Black_Soil", "Alluvial_Soil", "Red_Soil"],
        "ideal_ph": (6.0, 8.0),
        "min_n": 100,
        "min_p": 30,
        "min_k": 120,
        "water_need": "Medium-High",
        "nutrient_req": "High N & K demand; balanced P for boll development.",
    },
    {
        "name": "Groundnut (મગફળી)",
        "seasons": ["Kharif", "Summer"],
        "preferred_classes": ["Red_Soil", "Alluvial_Soil", "Arid_Soil", "Yellow_Soil"],
        "ideal_ph": (6.0, 7.5),
        "min_n": 35,
        "min_p": 25,
        "min_k": 90,
        "water_need": "Medium",
        "nutrient_req": "Low N (legume fixes nitrogen); requires adequate P, Ca, and well-drained soil.",
    },
    {
        "name": "Chickpea / Gram (ચણા)",
        "seasons": ["Rabi"],
        "preferred_classes": ["Black_Soil", "Alluvial_Soil", "Red_Soil", "Yellow_Soil"],
        "ideal_ph": (6.0, 8.0),
        "min_n": 25,
        "min_p": 25,
        "min_k": 80,
        "water_need": "Low",
        "nutrient_req": "Low N (fixes atmospheric nitrogen); moderate P for root nodulation.",
    },
    {
        "name": "Pearl Millet / Bajra (બાજરી)",
        "seasons": ["Kharif", "Summer"],
        "preferred_classes": ["Arid_Soil", "Red_Soil", "Alluvial_Soil"],
        "ideal_ph": (6.0, 8.5),
        "min_n": 45,
        "min_p": 20,
        "min_k": 70,
        "water_need": "Low",
        "nutrient_req": "Low-to-moderate NPK; resilient in sandy and low-moisture soils.",
    },
    {
        "name": "Mustard (રાયડો)",
        "seasons": ["Rabi"],
        "preferred_classes": ["Alluvial_Soil", "Arid_Soil", "Yellow_Soil"],
        "ideal_ph": (6.0, 7.8),
        "min_n": 70,
        "min_p": 25,
        "min_k": 85,
        "water_need": "Low-Medium",
        "nutrient_req": "Moderate N & P plus sulfur for oilseed development.",
    },
    {
        "name": "Paddy / Rice (ડાંગર)",
        "seasons": ["Kharif"],
        "preferred_classes": ["Alluvial_Soil", "Black_Soil", "Yellow_Soil"],
        "ideal_ph": (5.5, 7.2),
        "min_n": 100,
        "min_p": 30,
        "min_k": 110,
        "water_need": "High",
        "nutrient_req": "High N and steady water supply; moderate P and K.",
    },
    {
        "name": "Maize (મકાઈ)",
        "seasons": ["Kharif", "Rabi"],
        "preferred_classes": ["Alluvial_Soil", "Red_Soil", "Mountain_Soil"],
        "ideal_ph": (5.8, 7.5),
        "min_n": 110,
        "min_p": 35,
        "min_k": 110,
        "water_need": "Medium",
        "nutrient_req": "High N feeder; requires good drainage and balanced P & K.",
    },
    {
        "name": "Sorghum / Jowar (જુવાર)",
        "seasons": ["Kharif", "Rabi"],
        "preferred_classes": ["Black_Soil", "Red_Soil", "Arid_Soil"],
        "ideal_ph": (5.8, 8.2),
        "min_n": 55,
        "min_p": 20,
        "min_k": 80,
        "water_need": "Low",
        "nutrient_req": "Moderate NPK; drought-hardy and tolerant of mild alkalinity.",
    },
    {
        "name": "Cashew / Tea / Acid-Tolerant Millets (રાગી/કાજુ)",
        "seasons": ["Kharif"],
        "preferred_classes": ["Laterite_Soil", "Mountain_Soil", "Red_Soil"],
        "ideal_ph": (4.8, 6.5),
        "min_n": 40,
        "min_p": 20,
        "min_k": 70,
        "water_need": "Medium",
        "nutrient_req": "Tolerant of acidic, iron-rich lateritic soils; responds well to organic compost.",
    },
]


def recommend_crops(
    visual: Dict[str, Any],
    test_interp: Dict[str, Any],
    farm: Dict[str, Any],
    season: Optional[str],
    irrigation: Optional[str],
) -> Dict[str, Any]:
    """Rank and explain crops using combined soil class, NPK, pH, OM, moisture, season, and irrigation."""
    pred_class = visual.get("predicted_soil_type")
    params = test_interp.get("parameters", {})
    n_val = params.get("nitrogen", {}).get("value")
    p_val = params.get("phosphorus", {}).get("value")
    k_val = params.get("potassium", {}).get("value")
    ph_val = params.get("ph", {}).get("value")
    om_val = params.get("organic_matter", {}).get("value")
    moist_val = params.get("moisture", {}).get("value")

    qualifications: List[str] = []
    if not farm.get("location"):
        qualifications.append("Farm location is not set; regional climate suitability should be confirmed locally.")
    if not season:
        qualifications.append("Cropping season was not specified; recommendations span Kharif/Rabi options.")
    if not irrigation:
        qualifications.append("Irrigation availability was not specified; water-intensive crops require assured irrigation.")

    scored: List[Dict[str, Any]] = []

    for crop in CROP_PROFILES:
        points = 0
        supporting: List[str] = []
        affecting: List[str] = []
        pre_improvements: List[str] = []

        # 1. Soil class fit
        if pred_class and pred_class in crop["preferred_classes"]:
            points += 25
            supporting.append(f"Predicted {pred_type_label(pred_class)} matches preferred soil profile.")
        elif pred_class:
            points += 8
            affecting.append(f"{pred_type_label(pred_class)} is not the top natural match, requiring careful management.")

        # 2. pH fit
        lo_ph, hi_ph = crop["ideal_ph"]
        if ph_val is not None:
            if lo_ph <= ph_val <= hi_ph:
                points += 25
                supporting.append(f"Measured pH ({ph_val}) is within the ideal range ({lo_ph}–{hi_ph}).")
            elif abs(ph_val - lo_ph) <= 0.6 or abs(ph_val - hi_ph) <= 0.6:
                points += 12
                affecting.append(f"Measured pH ({ph_val}) is slightly outside ideal ({lo_ph}–{hi_ph}).")
            else:
                points -= 5
                affecting.append(f"Measured pH ({ph_val}) is outside ideal ({lo_ph}–{hi_ph}), reducing nutrient uptake.")
                pre_improvements.append("Address soil pH imbalance (based on lab lime/sodicity testing) before sowing.")

        # 3. NPK fit
        if n_val is not None:
            if n_val >= crop["min_n"]:
                points += 15
                supporting.append(f"Available Nitrogen ({n_val} mg/kg) meets baseline requirement.")
            else:
                affecting.append(f"Low Nitrogen ({n_val} mg/kg vs ~{crop['min_n']} mg/kg need).")
                pre_improvements.append("Supplement nitrogen via split applications or organic manure.")

        if p_val is not None:
            if p_val >= crop["min_p"]:
                points += 10
                supporting.append(f"Phosphorus ({p_val} mg/kg) supports early root establishment.")
            else:
                affecting.append(f"Low Phosphorus ({p_val} mg/kg vs ~{crop['min_p']} mg/kg need).")
                pre_improvements.append("Apply basal phosphorus based on local soil-test guidance.")

        if k_val is not None:
            if k_val >= crop["min_k"]:
                points += 10
                supporting.append(f"Potassium ({k_val} mg/kg) supports stress tolerance.")
            else:
                affecting.append(f"Low Potassium ({k_val} mg/kg vs ~{crop['min_k']} mg/kg need).")
                pre_improvements.append("Incorporate potassium-rich sources or crop residue ash/compost.")

        # 4. Season match
        if season:
            if any(s.lower() == season.lower() for s in crop["seasons"]):
                points += 15
                supporting.append(f"Matches selected {season} season.")
            else:
                points -= 15
                affecting.append(f"Typically grown in {', '.join(crop['seasons'])}, not {season}.")

        # 5. Irrigation & Moisture match
        if irrigation:
            irr_l = irrigation.lower()
            if irr_l in ("no", "none", "rainfed") and crop["water_need"] == "High":
                points -= 25
                affecting.append("High water requirement is unsuitable without assured irrigation.")
            elif irr_l in ("no", "none", "rainfed") and crop["water_need"] == "Low":
                points += 10
                supporting.append("Low water demand fits rainfed/limited-water conditions.")
        if moist_val is not None and moist_val < 15 and crop["water_need"] == "High":
            points -= 15
            affecting.append(f"Current low soil moisture ({moist_val}%) conflicts with high water demand.")

        if om_val is not None and om_val < 1.0:
            pre_improvements.append("Incorporate well-decomposed compost/FYM to improve water and nutrient retention.")

        # Suitability tier
        if points >= 65 and not any("High water requirement is unsuitable" in a for a in affecting):
            suitability = "High"
        elif points >= 40:
            suitability = "Moderate"
        else:
            suitability = "Low"

        why = (
            f"Rated {suitability} suitability based on "
            + (", ".join(supporting[:2]) if supporting else "partial compatibility with current soil conditions.")
        )

        scored.append({
            "crop_name": crop["name"],
            "suitability": suitability,
            "why_suitable": why,
            "supporting_characteristics": supporting or ["General adaptability to regional farming systems."],
            "affecting_problems": affecting or ["No major soil constraints detected for this crop."],
            "nutrient_requirements": crop["nutrient_req"],
            "pre_cultivation_improvements": list(dict.fromkeys(pre_improvements)) or ["Standard seedbed preparation and balanced basal nutrition."],
            "seasons": crop["seasons"],
            "water_requirement": crop["water_need"],
            "_sort_score": points,
        })

    scored.sort(key=lambda x: x["_sort_score"], reverse=True)
    top_crops = [{k: v for k, v in item.items() if k != "_sort_score"} for item in scored[:6]]

    return {
        "crops": top_crops,
        "qualifications": qualifications,
        "disclaimer": (
            "Crop suitability reflects current soil test and visual observations under general agronomic rules. "
            "It is not a guarantee of yield or crop success; local weather, seed variety, and pest management also govern outcomes."
        ),
    }


def pred_type_label(pred_class: Optional[str]) -> str:
    if not pred_class:
        return "Unclassified Soil"
    return SOIL_INFO.get(pred_class, {}).get("name_en", pred_class.replace("_", " "))


# ── Soil Improvement Plan Generator ───────────────────────────────────────────

def generate_improvement_plan(problems: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """Generate actionable, safe soil improvement steps for every identified problem."""
    plan: List[Dict[str, str]] = []
    seen_codes = set()

    for prob in problems:
        code = prob["code"]
        if code in seen_codes:
            continue
        seen_codes.add(code)

        if code == "low_organic_matter":
            plan.append({
                "problem": prob["title"],
                "what_to_do": "Apply well-decomposed farmyard manure (FYM) or compost, incorporate crop residues, and grow green manure crops (e.g., sunnhemp or dhaincha) or cover crops.",
                "why_needed": prob["evidence"],
                "how_it_helps": "Increases soil organic carbon, improves water-holding capacity, feeds beneficial microbes, and reduces nutrient leaching.",
                "when_to_do": "2–3 weeks before sowing during primary land preparation.",
                "precautions": "Ensure manure/compost is fully decomposed so it does not immobilize nitrogen or introduce weed seeds.",
            })
        elif code == "nitrogen_deficiency":
            plan.append({
                "problem": prob["title"],
                "what_to_do": "Use split nitrogen applications guided by local agricultural recommendations, rotate with leguminous crops (chickpea, groundnut, pulses) for biological nitrogen fixation, and combine with compost.",
                "why_needed": prob["evidence"],
                "how_it_helps": "Restores available nitrogen for healthy leaf canopy development and grain filling.",
                "when_to_do": "Basal dose at sowing followed by split top-dressings during active vegetative growth.",
                "precautions": "Do not apply excessive nitrogen at once; consult your local KVK/agronomist for crop-specific dosage calculations.",
            })
        elif code == "nitrogen_excess":
            plan.append({
                "problem": prob["title"],
                "what_to_do": "Pause nitrogen fertilizer applications and plant high-N-demanding or cover crops to absorb residual nitrogen.",
                "why_needed": prob["evidence"],
                "how_it_helps": "Prevents groundwater nitrate leaching, excessive leafy growth, and crop lodging.",
                "when_to_do": "Immediately in the upcoming cropping cycle.",
                "precautions": "Avoid urea or ammonium top-dressing until a follow-up soil test shows N has normalized.",
            })
        elif code == "phosphorus_deficiency":
            plan.append({
                "problem": prob["title"],
                "what_to_do": "Apply soil-test-based phosphorus fertilizers (such as SSP or DAP) placed near the root zone, or use phosphorus-solubilizing biofertilizers (PSB) with organic matter.",
                "why_needed": prob["evidence"],
                "how_it_helps": "Strengthens early root growth, flowering, and pod/grain formation.",
                "when_to_do": "At sowing as a basal band placement.",
                "precautions": "In acidic or highly alkaline soils, correct pH constraints first so phosphorus does not become chemically locked up. Obtain local dosage calculation before applying.",
            })
        elif code == "phosphorus_excess":
            plan.append({
                "problem": prob["title"],
                "what_to_do": "Skip phosphorus fertilizers for the current season and monitor crops for zinc or iron deficiency symptoms.",
                "why_needed": prob["evidence"],
                "how_it_helps": "Prevents micronutrient antagonism and phosphorus runoff.",
                "when_to_do": "Before and during the next sowing season.",
                "precautions": "Avoid DAP or phosphate-heavy blends until re-testing.",
            })
        elif code == "potassium_deficiency":
            plan.append({
                "problem": prob["title"],
                "what_to_do": "Incorporate potassium-bearing fertilizers (e.g., MOP/SOP where appropriate) based on soil-test and crop demand, and retain potassium-rich crop residues.",
                "why_needed": prob["evidence"],
                "how_it_helps": "Improves crop drought tolerance, stalk strength, and disease resistance.",
                "when_to_do": "During basal fertilization prior to sowing.",
                "precautions": "Use Sulphate of Potash (SOP) rather than MOP for chloride-sensitive crops, and confirm exact rates with local extension guidance.",
            })
        elif code == "potassium_excess":
            plan.append({
                "problem": prob["title"],
                "what_to_do": "Withhold potassium fertilizers and monitor calcium/magnesium balance.",
                "why_needed": prob["evidence"],
                "how_it_helps": "Prevents potassium from blocking magnesium and calcium uptake.",
                "when_to_do": "Current and next cropping cycle.",
                "precautions": "Re-test soil before resuming potash applications.",
            })
        elif code == "acidic_soil":
            plan.append({
                "problem": prob["title"],
                "what_to_do": "Consider agricultural lime ONLY after performing a laboratory Lime Requirement (buffer pH) test, and increase organic matter buffering.",
                "why_needed": prob["evidence"],
                "how_it_helps": "Raises soil pH toward neutral, unlocking phosphorus and reducing aluminium toxicity.",
                "when_to_do": "Several weeks before sowing so lime can react with moist soil.",
                "precautions": "Never apply arbitrary lime quantities; over-liming can lock up iron, zinc, and manganese.",
            })
        elif code == "alkaline_soil":
            plan.append({
                "problem": prob["title"],
                "what_to_do": "Test Electrical Conductivity (EC) and Exchangeable Sodium Percentage (ESP) to determine whether alkalinity is due to salinity, sodicity, or calcareous parent material. Apply gypsum ONLY if sodicity is confirmed.",
                "why_needed": prob["evidence"],
                "how_it_helps": "Prevents wasted amendments and targets the true cause of high pH while organic matter helps buffer alkalinity.",
                "when_to_do": "Prior to monsoon or pre-sowing irrigation if sodicity is confirmed.",
                "precautions": "Do not apply gypsum without confirming sodicity and ensuring adequate drainage to leach displaced sodium.",
            })
        elif code in ("low_moisture", "moisture_retention_structure"):
            plan.append({
                "problem": prob["title"],
                "what_to_do": "Apply organic surface mulching, adopt efficient irrigation (drip/sprinkler where feasible), and build organic matter.",
                "why_needed": prob["evidence"],
                "how_it_helps": "Reduces evaporation, breaks surface crust impact from rain, and increases water storage.",
                "when_to_do": "Mulch immediately after crop emergence; apply organic matter before sowing.",
                "precautions": "Avoid leaving bare, pulverized soil exposed to intense sun and wind.",
            })
        elif code == "excess_moisture":
            plan.append({
                "problem": prob["title"],
                "what_to_do": "Improve field surface drainage, use raised beds or ridge-furrow planting, and avoid over-irrigation.",
                "why_needed": prob["evidence"],
                "how_it_helps": "Restores oxygen around plant roots and prevents root rot.",
                "when_to_do": "Before monsoon or sowing.",
                "precautions": "Do not drive heavy machinery or plough while soil is saturated.",
            })
        elif code == "compaction_crusting":
            plan.append({
                "problem": prob["title"],
                "what_to_do": "Minimize unnecessary tillage and traffic on wet soil, add compost/organic matter, and use light surface crust-breaking if seedlings struggle to emerge.",
                "why_needed": prob["evidence"],
                "how_it_helps": "Improves soil porosity, rainfall infiltration, and root penetration.",
                "when_to_do": "When soil is at workable (friable) moisture, never when waterlogged.",
                "precautions": "Over-tilling dry soil worsens crusting after the next rain.",
            })

    if not plan:
        plan.append({
            "problem": "Maintenance of Healthy Soil",
            "what_to_do": "Maintain crop rotation (including legumes), return crop residues, and re-test soil every 1–2 years.",
            "why_needed": "Current visual and soil test indicators are balanced.",
            "how_it_helps": "Sustains long-term soil organic carbon and nutrient equilibrium.",
            "when_to_do": "Annually across cropping seasons.",
            "precautions": "Continue avoiding excessive single-nutrient applications.",
        })

    return plan


# ── Main Entrypoint ───────────────────────────────────────────────────────────

def generate_combined_advisory(
    farm: Dict[str, Any],
    image_path: Optional[str],
    predicted_soil_type: Optional[str],
    confidence: Optional[float],
    soil_test: Optional[Dict[str, Any]],
    season: Optional[str] = None,
    irrigation_available: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generate the complete 8-section Unified AI Soil Health & Crop Advisory Report.
    """
    visual = extract_visual_observations(image_path, predicted_soil_type, confidence)
    test_interp = interpret_soil_test(soil_test)

    ml_nutrient_deficiency = None
    if soil_test and nutrient_classifier_service.is_loaded:
        try:
            ml_nutrient_deficiency = nutrient_classifier_service.predict_deficiency(soil_test)
        except Exception:
            ml_nutrient_deficiency = None

    combined = synthesize_combined_assessment(visual, test_interp, farm, season, irrigation_available)
    crops = recommend_crops(visual, test_interp, farm, season, irrigation_available)
    improvement_plan = generate_improvement_plan(combined["problems"])
    crop_list = crops.get("crops", []) if isinstance(crops, dict) else (crops or [])
    top_crop_name = crop_list[0]["crop_name"] if crop_list else None
    fertilizer_schedule = calculate_fertilizer_schedule(
        soil_test=soil_test,
        crop_name=top_crop_name,
        area_acres=farm.get("area"),
        soil_type=visual.get("predicted_soil_name") or farm.get("soil_type"),
        irrigation_available=irrigation_available,
    )

    soil_overview = {
        "farm_name": farm.get("farm_name"),
        "field_name": farm.get("field_name"),
        "location": farm.get("location"),
        "area_acres": farm.get("area"),
        "recorded_soil_type": farm.get("soil_type"),
        "ai_predicted_soil_type": visual.get("predicted_soil_name"),
        "ai_confidence": visual.get("confidence"),
        "nutrient_deficiency_prediction": (
            ml_nutrient_deficiency["predicted_category"] if ml_nutrient_deficiency else None
        ),
        "nutrient_deficiency_confidence": (
            ml_nutrient_deficiency["confidence"] if ml_nutrient_deficiency else None
        ),
        "season": season or "Not specified",
        "irrigation_available": irrigation_available or "Not specified",
        "overall_status": combined["overall_status"],
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "advisory_version": ADVISORY_VERSION,
    }

    report_data = {
        "soil_overview": soil_overview,
        "image_observations": visual,
        "soil_test_interpretation": test_interp,
        "ml_nutrient_deficiency": ml_nutrient_deficiency,
        "combined_assessment": combined,
        "identified_problems": combined["problems"],
        "recommended_crops": crops,
        "soil_improvement_plan": improvement_plan,
        "fertilizer_schedule": fertilizer_schedule,
        "additional_info_needed": combined["uncertainties_and_additional_tests"],
    }

    return {
        "overall_status": combined["overall_status"],
        "advisory_version": ADVISORY_VERSION,
        "model_version": MODEL_VERSION if visual.get("image_analyzed") else None,
        "report_data": report_data,
    }

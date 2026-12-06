"""
AgriNex Hybrid Multi-Modal Soil Fusion Service.

Implements a decision-level multi-modal late fusion engine combining:
  1. Visual soil classification (`classifier_service` — MobileNetV3-Small across 7 soil classes)
  2. Structured chemical deficiency classification (`nutrient_classifier_service` —
     GradientBoostingClassifier across 5 nutrient-deficiency categories)

Important Scientific Methodological Distinction:
  - Image probabilities (7 soil taxonomy categories) and structured probabilities (5 nutrient
    deficiency categories) address DIFFERENT classification tasks over disjoint label spaces.
  - Therefore, instead of mathematically invalid probability averaging or naive string concatenation,
    this service fuses both predictions in a shared agronomic decision & risk space using:
      (a) Shannon-entropy reliability estimation from genuine model probabilities,
      (b) a pedogenic soil-context prior matrix linking soil texture/parent material to
          leaching, pH-lockup, and organic-matter vulnerability, and
      (c) cross-modal consistency & remediation synthesis (combining visual/surface findings
          with chemical deficiency predictions when both modalities are present, and degrading
          safely without fabrication when only one modality is supplied).
  - Combining these complementary assessments yields broader agronomic guidance, NOT a
    scientifically validated accuracy improvement over the standalone models, because no paired
    real-world dataset with matched soil photos, lab NPK assays, and field yield truth exists.
"""

import logging
import math
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageOps, UnidentifiedImageError

from soil_classifier import classifier_service, SOIL_INFO
from nutrient_classifier import nutrient_classifier_service
from advisory_engine import extract_visual_observations, interpret_soil_test

logger = logging.getLogger(__name__)

FUSION_STRATEGY_NAME = (
    "Entropy-Calibrated Decision-Level Late Fusion with Pedogenic Constraint Alignment"
)
FUSION_VERSION = "1.0.0-hybrid-late-fusion"

SCIENTIFIC_VALIDATION_NOTE = (
    "Complementary Multi-Modal Assessment (Not Accuracy-Validated Over Single Models): "
    "MobileNetV3 classifies 7 visual soil taxonomy types while Gradient Boosting classifies "
    "5 chemical nutrient deficiency categories. Because no paired real-world benchmark dataset "
    "(containing matched soil photographs, chemical laboratory readings, and field-trial labels "
    "for the same samples) is available, this hybrid fusion improves diagnostic completeness "
    "across visual and chemical dimensions rather than claiming a proven statistical accuracy gain."
)

# Pedogenic risk and nutrient-interaction priors for the 7 MobileNetV3 soil classes
SOIL_PEDOGENIC_PRIORS: Dict[str, Dict[str, Any]] = {
    "Alluvial_Soil": {
        "drainage": "Moderate to well-drained loamy silt",
        "key_risk": "Intensive multi-cropping depletes available Nitrogen and Organic Matter",
        "p_fixation_risk": False,
        "leaching_risk": "moderate",
        "structural_advice": "Maintain residue incorporation and split NPK schedules along alluvial textures.",
    },
    "Arid_Soil": {
        "drainage": "Excessively porous sandy texture",
        "key_risk": "High nutrient leaching and low moisture retention; elevated salt/alkaline risk",
        "p_fixation_risk": False,
        "leaching_risk": "high",
        "structural_advice": "Prioritize frequent split nutrient doses, organic mulching, and drip irrigation to prevent leaching.",
    },
    "Black_Soil": {
        "drainage": "Slow-draining expansive clay (shrink-swell)",
        "key_risk": "Dark basaltic colour can mask low Nitrogen/Organic Matter; prone to cracking when dry and waterlogging when wet",
        "p_fixation_risk": False,
        "leaching_risk": "low",
        "structural_advice": "Manage root-zone drainage during monsoon and do not assume dark soil colour equals high nitrogen.",
    },
    "Laterite_Soil": {
        "drainage": "Coarse, porous leached profile",
        "key_risk": "Intense tropical leaching and Fe/Al-oxide phosphorus fixation in acidic conditions",
        "p_fixation_risk": True,
        "leaching_risk": "high",
        "structural_advice": "Check buffer pH before applying phosphate so iron/aluminium oxides do not lock up Phosphorus.",
    },
    "Mountain_Soil": {
        "drainage": "Well-drained sloped/valley loam",
        "key_risk": "Slope runoff loss of N/K and mild-to-strong acidity despite surface humus",
        "p_fixation_risk": True,
        "leaching_risk": "moderate",
        "structural_advice": "Use contour/mulch conservation to protect topsoil humus and nutrients from slope wash.",
    },
    "Red_Soil": {
        "drainage": "Porous, friable ferric-oxide profile",
        "key_risk": "Typically low Nitrogen, Phosphorus, humus, and moisture buffering",
        "p_fixation_risk": True,
        "leaching_risk": "high",
        "structural_advice": "Pair NPK dosing with FYM/compost and PSB biofertilizer to curb rapid percolation losses.",
    },
    "Yellow_Soil": {
        "drainage": "Moderately fine valley loam with hydrated iron oxides",
        "key_risk": "Mild acidity and moderate micronutrient/phosphorus tie-up",
        "p_fixation_risk": True,
        "leaching_risk": "moderate",
        "structural_advice": "Combine organic compost/biofertilizers with pH monitoring for balanced nutrient release.",
    },
}


def _normalized_entropy_reliability(probabilities_pct: Optional[Dict[str, float]]) -> Tuple[float, float]:
    """
    Compute normalized Shannon entropy H_norm in [0, 1] and reliability (1 - H_norm)
    from a class probability map expressed in percentages (0..100).
    """
    if not probabilities_pct:
        return 1.0, 0.0
    probs = [max(0.0, float(v) / 100.0) for k, v in probabilities_pct.items() if not str(k).startswith("_")]
    k = len(probs)
    if k <= 1:
        return 0.0, 1.0
    total = sum(probs)
    if total <= 0:
        return 1.0, 0.0
    probs = [p / total for p in probs]
    entropy = -sum(p * math.log(p) for p in probs if p > 1e-12)
    h_norm = min(1.0, max(0.0, entropy / math.log(k)))
    reliability = max(0.0, min(1.0, 1.0 - h_norm))
    return round(h_norm, 4), round(reliability, 4)


class HybridSoilFusionService:
    """Fuses MobileNetV3 soil classification with Gradient Boosting nutrient deficiency prediction."""

    def __init__(
        self,
        image_classifier=classifier_service,
        nutrient_classifier=nutrient_classifier_service,
    ):
        self.image_classifier = image_classifier
        self.nutrient_classifier = nutrient_classifier

    def predict_hybrid(
        self,
        *,
        image_path: Optional[str] = None,
        pil_image: Optional[Image.Image] = None,
        soil_test: Optional[Dict[str, Any]] = None,
        precomputed_image_result: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Execute multi-modal or single-modality assessment without fabricating missing modalities.
        """
        has_image_input = precomputed_image_result is not None or pil_image is not None or bool(image_path)
        has_test_input = bool(
            soil_test
            and any(
                soil_test.get(k) is not None
                for k in ("nitrogen", "phosphorus", "potassium", "ph", "organic_matter", "moisture")
            )
        )

        if not has_image_input and not has_test_input:
            raise ValueError("Provide a soil image and/or structured soil test readings for fusion.")

        # ── 1. Image Modality Inference ───────────────────────────────────────
        image_res: Optional[Dict[str, Any]] = None
        if has_image_input:
            if precomputed_image_result is not None:
                image_res = precomputed_image_result
            else:
                if not self.image_classifier.is_loaded:
                    raise RuntimeError("MobileNetV3 image classification model is not loaded.")
                if pil_image is not None:
                    try:
                        normalized_img = ImageOps.exif_transpose(pil_image).convert("RGB")
                    except (UnidentifiedImageError, OSError) as img_err:
                        raise ValueError("Invalid or unreadable soil image input.") from img_err
                    image_res = self.image_classifier.classify_image(normalized_img)
                elif image_path is not None:
                    try:
                        with Image.open(image_path) as loaded_img:
                            normalized_img = ImageOps.exif_transpose(loaded_img).convert("RGB")
                            image_res = self.image_classifier.classify_image(normalized_img)
                    except (UnidentifiedImageError, OSError) as img_err:
                        raise ValueError("Invalid or unreadable soil image file.") from img_err

        # ── 2. Structured Soil Test Modality Inference ────────────────────────
        nutrient_res: Optional[Dict[str, Any]] = None
        if has_test_input:
            if not self.nutrient_classifier.is_loaded:
                raise RuntimeError("Gradient Boosting nutrient deficiency model is not loaded.")
            nutrient_res = self.nutrient_classifier.predict_deficiency(soil_test)

        # Extract auxiliary OpenCV cues and agronomic test interpretation cleanly
        visual_obs = (
            extract_visual_observations(
                image_path=image_path,
                predicted_soil_type=image_res.get("predicted_soil") if image_res else None,
                confidence=image_res.get("confidence") if image_res else None,
            )
            if image_res
            else None
        )
        test_interp = interpret_soil_test(soil_test) if has_test_input else None

        # ── 3. Decision-Level Late Fusion ─────────────────────────────────────
        modalities_used: List[str] = []
        if image_res is not None:
            modalities_used.append("image")
        if nutrient_res is not None:
            modalities_used.append("soil_test")

        if image_res is not None and nutrient_res is not None:
            mode = "hybrid"
        elif image_res is not None:
            mode = "image_only"
        else:
            mode = "soil_test_only"

        img_probs = image_res.get("probabilities") if image_res else None
        nutr_probs = nutrient_res.get("probabilities") if nutrient_res else None

        img_h, img_rel = _normalized_entropy_reliability(img_probs)
        nutr_h, nutr_rel = _normalized_entropy_reliability(nutr_probs)

        if mode == "hybrid":
            # Chemical nutrient testing carries primary weight for fertility management,
            # modulated by each model's normalized entropy reliability.
            raw_img_score = max(0.05, 0.35 * (0.4 + 0.6 * img_rel))
            raw_nutr_score = max(0.05, 0.65 * (0.4 + 0.6 * nutr_rel))
            denom = raw_img_score + raw_nutr_score
            image_weight = round(raw_img_score / denom, 3)
            structured_weight = round(1.0 - image_weight, 3)
        elif mode == "image_only":
            image_weight = 1.0
            structured_weight = 0.0
        else:
            image_weight = 0.0
            structured_weight = 1.0

        pred_soil = image_res.get("predicted_soil") if image_res else None
        pred_soil_name = image_res.get("predicted_soil_name") if image_res else None
        pred_nutrient = nutrient_res.get("predicted_category") if nutrient_res else None

        prior = SOIL_PEDOGENIC_PRIORS.get(pred_soil or "", {})
        cross_modal_findings: List[str] = []
        integrated_actions: List[str] = []
        cross_modal_agreement = "single_modality"

        if mode == "hybrid" and pred_soil and pred_nutrient:
            flags = nutrient_res.get("agronomic_threshold_flags", [])
            n_val = soil_test.get("nitrogen") if soil_test else None
            p_val = soil_test.get("phosphorus") if soil_test else None
            ph_val = soil_test.get("ph") if soil_test else None
            om_val = soil_test.get("organic_matter") if soil_test else None
            moist_val = soil_test.get("moisture") if soil_test else None

            divergences = 0
            alignments = 0

            # Interaction 1: Black Soil masking N/OM deficiency
            if pred_soil == "Black_Soil" and (
                "Nitrogen" in pred_nutrient
                or pred_nutrient == "Multiple nutrient deficiencies"
                or (n_val is not None and float(n_val) < 100.0)
                or (om_val is not None and float(om_val) < 1.5)
            ):
                divergences += 1
                cross_modal_findings.append(
                    "Colour vs. Nutrient Check: The image model identified Black Soil, yet structured readings confirm low nitrogen/organic matter. Dark basalt colour does not indicate adequate fertility."
                )

            # Interaction 2: Laterite/Red/Yellow Fe/Al P-fixation alignment
            if prior.get("p_fixation_risk") and (
                "Phosphorus" in pred_nutrient
                or pred_nutrient == "Multiple nutrient deficiencies"
                or (ph_val is not None and float(ph_val) < 6.0)
                or (p_val is not None and float(p_val) < 25.0)
            ):
                alignments += 1
                cross_modal_findings.append(
                    f"Soil Chemistry Alignment: {pred_soil_name} naturally tends toward iron/aluminium phosphorus tie-up; combined with your test profile, phosphorus availability should be paired with pH and organic buffering."
                )

            # Interaction 3: High-leaching soils + N/K/moisture deficiency
            if prior.get("leaching_risk") == "high" and (
                pred_nutrient != "No major nutrient deficiency"
                or (moist_val is not None and float(moist_val) < 15.0)
            ):
                alignments += 1
                cross_modal_findings.append(
                    f"Leaching & Moisture Interaction: {pred_soil_name} typically drains quickly ({prior.get('drainage', '')}), increasing nutrient leaching risk alongside the detected deficiency ({pred_nutrient})."
                )

            # Interaction 4: Visual cues from OpenCV
            if visual_obs and visual_obs.get("visual_warnings"):
                cross_modal_findings.append(
                    "Visual Surface Cues: OpenCV surface check noted "
                    + ", ".join(visual_obs["visual_warnings"]).lower()
                    + "."
                )

            if not cross_modal_findings:
                if pred_nutrient == "No major nutrient deficiency":
                    alignments += 1
                    cross_modal_findings.append(
                        f"Consistent Profile: Visual soil type ({pred_soil_name}) aligns cleanly with adequate structured NPK/pH levels."
                    )
                else:
                    cross_modal_findings.append(
                        f"Complementary Findings: Image classification specifies the soil class ({pred_soil_name}: {prior.get('drainage', 'standard drainage')}) while structured testing isolates '{pred_nutrient}'."
                    )

            if divergences > 0:
                cross_modal_agreement = "cautionary_mismatch"
            elif alignments > 0:
                cross_modal_agreement = "consistent"
            else:
                cross_modal_agreement = "complementary"

            if prior.get("structural_advice"):
                integrated_actions.append(prior["structural_advice"])
            for act in nutrient_res.get("recommended_actions", []):
                if act not in integrated_actions:
                    integrated_actions.append(act)

        elif mode == "image_only" and image_res is not None:
            cross_modal_findings.append(
                f"Image-Only Assessment: Visual classifier predicted {pred_soil_name} ({image_res['confidence']}% confidence). No soil test measurements were provided, so chemical NPK deficiency status was NOT predicted."
            )
            if prior.get("key_risk"):
                cross_modal_findings.append(f"Typical Profile Consideration: {prior['key_risk']}.")
            if prior.get("structural_advice"):
                integrated_actions.append(prior["structural_advice"])
            integrated_actions.append("Add laboratory or Soil Health Card N, P, K, and pH readings to unlock structured nutrient deficiency and SHAP analysis.")

        elif mode == "soil_test_only" and nutrient_res is not None:
            cross_modal_findings.append(
                f"Structured-Data-Only Assessment: Gradient Boosting predicted '{pred_nutrient}' ({nutrient_res['confidence']}% confidence). No soil photograph was provided, so soil taxonomy and Grad-CAM visual attribution were NOT generated."
            )
            integrated_actions.extend(nutrient_res.get("recommended_actions", []))
            integrated_actions.append("Upload or capture a clear soil surface photo to enable hybrid visual soil type + Grad-CAM explainability.")

        # Determine overall combined health tier without arbitrary point scores
        if mode == "image_only":
            overall_tier = "Visual Screening Only"
        elif pred_nutrient == "Multiple nutrient deficiencies":
            overall_tier = "Critical"
        elif pred_nutrient in ("Nitrogen deficiency", "Phosphorus deficiency", "Potassium deficiency"):
            concern_count = len(test_interp.get("concerns", [])) if test_interp else 0
            overall_tier = "Critical" if (prior.get("leaching_risk") == "high" and concern_count >= 3) else "Needs Attention"
        else:
            # No major NPK deficiency, check secondary soil test constraints (pH/OM/moisture)
            concern_count = len(test_interp.get("concerns", [])) if test_interp else 0
            overall_tier = "Moderate" if concern_count > 0 else "Healthy"

        # Human-readable fused summary
        if mode == "hybrid":
            summary = (
                f"Combined assessment integrates {pred_soil_name} ({image_res['confidence']}% image confidence) "
                f"with {pred_nutrient} ({nutrient_res['confidence']}% soil-test model confidence). "
                f"Overall status is '{overall_tier}'. "
                f"Image features guide soil texture and water-retention care, while structured measurements guide exact NPK replenishment."
            )
        elif mode == "image_only":
            summary = (
                f"Visual assessment identified {pred_soil_name} ({image_res['confidence']}% confidence). "
                "Provide soil test readings (N, P, K, pH) for a complete combined soil health and nutrient prediction."
            )
        else:
            summary = (
                f"Structured soil-test analysis indicates '{pred_nutrient}' ({nutrient_res['confidence']}% confidence). "
                "Upload a soil photograph to combine physical soil-type context with your chemical results."
            )

        soil_info = SOIL_INFO.get(pred_soil or "", {})

        return {
            "mode": mode,
            "modalities_used": modalities_used,
            "fusion_strategy": FUSION_STRATEGY_NAME,
            "fusion_version": FUSION_VERSION,
            # Individual image model outputs (genuine or None)
            "predicted_soil_type": pred_soil,
            "predicted_soil_name": pred_soil_name,
            "image_confidence": image_res["confidence"] if image_res else None,
            "image_probabilities": img_probs,
            "soil_info": soil_info if pred_soil else None,
            # Individual structured model outputs (genuine or None)
            "predicted_nutrient_category": pred_nutrient,
            "nutrient_confidence": nutrient_res["confidence"] if nutrient_res else None,
            "nutrient_probabilities": nutr_probs,
            "agronomic_threshold_flags": nutrient_res.get("agronomic_threshold_flags", []) if nutrient_res else [],
            "imputed_features": nutrient_res.get("imputed_features", []) if nutrient_res else [],
            # Fused decision-level assessment
            "fused_assessment": {
                "overall_health_tier": overall_tier,
                "cross_modal_agreement": cross_modal_agreement,
                "summary": summary,
                "cross_modal_findings": cross_modal_findings,
                "integrated_actions": integrated_actions[:6],
                "modality_contributions": {
                    "image_weight": image_weight,
                    "structured_weight": structured_weight,
                    "image_entropy_normalized": img_h if image_res else None,
                    "image_reliability": img_rel if image_res else None,
                    "structured_entropy_normalized": nutr_h if nutrient_res else None,
                    "structured_reliability": nutr_rel if nutrient_res else None,
                    "explanation": (
                        "Structured soil test measurements carry primary authority for chemical NPK "
                        "deficiencies and dosing, while the image model contributes pedogenic soil-type "
                        "context (drainage, P-fixation tendency, and leaching risk). Weights are modulated "
                        "by normalized Shannon entropy certainty of available model probability distributions."
                    ),
                },
                "scientific_validation_note": SCIENTIFIC_VALIDATION_NOTE,
            },
        }


hybrid_fusion_service = HybridSoilFusionService()

"""
AgriNex Hybrid Fusion & Explainability API Router.

Provides authenticated, ownership-verified endpoints for:
  - Hybrid Multi-Modal Soil Fusion (`POST /api/fusion/predict`)
  - Grad-CAM Image Explainability (`GET /api/images/{image_id}/gradcam`, `/gradcam/image`)
  - SHAP Structured-Data Explainability (`POST /api/soil-tests/explain-shap`, `GET /api/soil-tests/{test_id}/shap`)

Never exposes internal server file paths in error messages or JSON payloads.
"""

import logging
import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from database import get_db
from dependencies import get_current_user
from models import User, Farm, SoilImage, SoilTest
from routers.image_router import get_user_from_header_or_query
from schemas import (
    GradCAMResponse,
    HybridFusionRequest,
    HybridFusionResponse,
    ShapExplainRequest,
    ShapExplanationResponse,
)
from soil_classifier import classifier_service
from nutrient_classifier import nutrient_classifier_service
from explainability_gradcam import gradcam_service
from explainability_shap import shap_explainer_service
from fusion_service import hybrid_fusion_service

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Hybrid Fusion & Model Explainability"])


def _resolve_owned_image_path(
    image: SoilImage,
    use_processed: bool,
) -> tuple[str, str]:
    """Validate and resolve disk path internally without exposing paths in errors."""
    if use_processed:
        if not image.processed_path or not os.path.isfile(image.processed_path):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Processed image version is unavailable for this soil photo.",
            )
        return image.processed_path, "processed"
    if not image.file_path or not os.path.isfile(image.file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Original soil image content is unavailable.",
        )
    return image.file_path, "original"


def _soil_test_to_payload(test: SoilTest) -> dict:
    return {
        "nitrogen": test.nitrogen,
        "phosphorus": test.phosphorus,
        "potassium": test.potassium,
        "ph": test.ph,
        "organic_matter": test.organic_matter,
        "moisture": test.moisture,
    }


# ── Grad-CAM Endpoints ────────────────────────────────────────────────────────

@router.get("/api/images/{image_id}/gradcam", response_model=GradCAMResponse)
@router.get("/api/images/{image_id}/gradcam/", response_model=GradCAMResponse, include_in_schema=False)
def explain_image_gradcam(
    image_id: int,
    use_processed: bool = Query(False),
    target_class: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate Grad-CAM overlay + metadata for an owned soil image."""
    image = db.query(SoilImage).filter(
        SoilImage.id == image_id, SoilImage.user_id == current_user.id
    ).first()
    if not image:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Soil image not found or not owned by you.",
        )

    if not classifier_service.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MobileNetV3 soil classification model is currently unavailable.",
        )

    target_path, version_used = _resolve_owned_image_path(image, use_processed)

    try:
        result = gradcam_service.generate_gradcam_from_path(
            target_path, target_class=target_class
        )
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(val_err))
    except FileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Soil image file could not be located.",
        )
    except Exception as exc:
        logger.error("Grad-CAM generation failed for image_id=%s: %s", image_id, exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to generate Grad-CAM explanation for this soil image.",
        )

    return GradCAMResponse(
        soil_image_id=image.id,
        image_version_used=version_used,
        predicted_soil=result["predicted_soil"],
        predicted_soil_name=result["predicted_soil_name"],
        target_class=result["target_class"],
        confidence=result["confidence"],
        target_layer=result["target_layer"],
        feature_map_shape=result["feature_map_shape"],
        image_width=result["image_width"],
        image_height=result["image_height"],
        overlay_width=result["overlay_width"],
        overlay_height=result["overlay_height"],
        hotspot_region=result["hotspot_region"],
        high_activation_area_pct=result["high_activation_area_pct"],
        explanation=result["explanation"],
        overlay_image_base64=result["overlay_image_base64"],
    )


@router.get("/api/images/{image_id}/gradcam/image")
@router.get("/api/images/{image_id}/gradcam/image/", include_in_schema=False)
def get_image_gradcam_png(
    image_id: int,
    use_processed: bool = Query(False),
    target_class: Optional[str] = Query(None),
    current_user: User = Depends(get_user_from_header_or_query),
    db: Session = Depends(get_db),
):
    """Serve rendered Grad-CAM heatmap overlay as PNG bytes (supports header or ?token=)."""
    image = db.query(SoilImage).filter(
        SoilImage.id == image_id, SoilImage.user_id == current_user.id
    ).first()
    if not image:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Soil image not found or not owned by you.",
        )

    if not classifier_service.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MobileNetV3 soil classification model is currently unavailable.",
        )

    target_path, _ = _resolve_owned_image_path(image, use_processed)

    try:
        result = gradcam_service.generate_gradcam_from_path(
            target_path, target_class=target_class
        )
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(val_err))
    except Exception as exc:
        logger.error("Grad-CAM image endpoint failed for image_id=%s: %s", image_id, exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to render Grad-CAM overlay image.",
        )

    return Response(content=result["png_bytes"], media_type="image/png")


# ── SHAP Endpoints ────────────────────────────────────────────────────────────

@router.post("/api/soil-tests/explain-shap", response_model=ShapExplanationResponse)
@router.post("/api/soil-tests/explain-shap/", response_model=ShapExplanationResponse, include_in_schema=False)
def explain_soil_test_shap_post(
    data: ShapExplainRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compute SHAP feature attributions for an owned soil test record or inline readings."""
    if not nutrient_classifier_service.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Nutrient deficiency Gradient Boosting model is currently unavailable.",
        )

    resolved_test_id = None
    if data.soil_test_id is not None:
        test = db.query(SoilTest).filter(
            SoilTest.id == data.soil_test_id, SoilTest.user_id == current_user.id
        ).first()
        if not test:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Soil test not found or not owned by you.",
            )
        payload = _soil_test_to_payload(test)
        resolved_test_id = test.id
    else:
        payload = {
            "nitrogen": data.nitrogen,
            "phosphorus": data.phosphorus,
            "potassium": data.potassium,
            "ph": data.ph,
            "organic_matter": data.organic_matter,
            "moisture": data.moisture,
        }

    try:
        shap_res = shap_explainer_service.explain_prediction(
            payload,
            target_class=data.target_class,
            include_chart=data.include_chart,
        )
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(val_err))
    except Exception as exc:
        logger.error("SHAP explanation failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to compute SHAP explanation for this soil test.",
        )

    return ShapExplanationResponse(soil_test_id=resolved_test_id, **shap_res)


@router.get("/api/soil-tests/{test_id}/shap", response_model=ShapExplanationResponse)
@router.get("/api/soil-tests/{test_id}/shap/", response_model=ShapExplanationResponse, include_in_schema=False)
def explain_soil_test_shap_get(
    test_id: int,
    target_class: Optional[str] = Query(None),
    include_chart: bool = Query(True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compute SHAP explanation directly for an owned SoilTest ID."""
    test = db.query(SoilTest).filter(
        SoilTest.id == test_id, SoilTest.user_id == current_user.id
    ).first()
    if not test:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Soil test not found or not owned by you.",
        )
    if not nutrient_classifier_service.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Nutrient deficiency Gradient Boosting model is currently unavailable.",
        )

    try:
        shap_res = shap_explainer_service.explain_prediction(
            _soil_test_to_payload(test),
            target_class=target_class,
            include_chart=include_chart,
        )
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(val_err))
    except Exception as exc:
        logger.error("SHAP explanation failed for test_id=%s: %s", test_id, exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to compute SHAP explanation for this soil test.",
        )

    return ShapExplanationResponse(soil_test_id=test.id, **shap_res)


# ── Hybrid Fusion Endpoint ────────────────────────────────────────────────────

@router.post("/api/fusion/predict", response_model=HybridFusionResponse)
@router.post("/api/fusion/predict/", response_model=HybridFusionResponse, include_in_schema=False)
def predict_hybrid_fusion(
    data: HybridFusionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Combine MobileNetV3 soil image prediction and Gradient Boosting structured soil-test
    prediction via decision-level late fusion. Gracefully handles image-only or soil-test-only
    inputs without fabricating missing predictions.
    """
    if data.farm_id is not None:
        farm = db.query(Farm).filter(
            Farm.id == data.farm_id, Farm.user_id == current_user.id
        ).first()
        if not farm:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Farm not found or not owned by you.",
            )

    image_path: Optional[str] = None
    resolved_image_id: Optional[int] = None
    image_version_used = "original"

    if data.soil_image_id is not None:
        image = db.query(SoilImage).filter(
            SoilImage.id == data.soil_image_id, SoilImage.user_id == current_user.id
        ).first()
        if not image:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Soil image not found or not owned by you.",
            )
        if data.farm_id is not None and image.farm_id is not None and image.farm_id != data.farm_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected soil image belongs to a different farm.",
            )
        image_path, image_version_used = _resolve_owned_image_path(image, data.use_processed)
        resolved_image_id = image.id

    soil_test_payload: Optional[dict] = None
    resolved_test_id: Optional[int] = None

    if data.soil_test_id is not None:
        test = db.query(SoilTest).filter(
            SoilTest.id == data.soil_test_id, SoilTest.user_id == current_user.id
        ).first()
        if not test:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Soil test not found or not owned by you.",
            )
        if data.farm_id is not None and test.farm_id is not None and test.farm_id != data.farm_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected soil test belongs to a different farm.",
            )
        soil_test_payload = _soil_test_to_payload(test)
        resolved_test_id = test.id
    elif data.inline_soil_test is not None:
        st = data.inline_soil_test
        soil_test_payload = {
            "nitrogen": st.nitrogen,
            "phosphorus": st.phosphorus,
            "potassium": st.potassium,
            "ph": st.ph,
            "organic_matter": st.organic_matter,
            "moisture": st.moisture,
        }

    try:
        fusion_res = hybrid_fusion_service.predict_hybrid(
            image_path=image_path,
            soil_test=soil_test_payload,
        )
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(val_err))
    except RuntimeError as rt_err:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(rt_err))
    except Exception as exc:
        logger.error("Hybrid fusion prediction failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to generate hybrid soil assessment.",
        )

    gradcam_out = None
    shap_out = None
    if data.include_explainability:
        if image_path is not None and resolved_image_id is not None:
            try:
                g_res = gradcam_service.generate_gradcam_from_path(image_path)
                gradcam_out = GradCAMResponse(
                    soil_image_id=resolved_image_id,
                    image_version_used=image_version_used,
                    predicted_soil=g_res["predicted_soil"],
                    predicted_soil_name=g_res["predicted_soil_name"],
                    target_class=g_res["target_class"],
                    confidence=g_res["confidence"],
                    target_layer=g_res["target_layer"],
                    feature_map_shape=g_res["feature_map_shape"],
                    image_width=g_res["image_width"],
                    image_height=g_res["image_height"],
                    overlay_width=g_res["overlay_width"],
                    overlay_height=g_res["overlay_height"],
                    hotspot_region=g_res["hotspot_region"],
                    high_activation_area_pct=g_res["high_activation_area_pct"],
                    explanation=g_res["explanation"],
                    overlay_image_base64=g_res["overlay_image_base64"],
                )
            except Exception as exc:
                logger.warning("Grad-CAM skipped in hybrid response: %s", exc)
        if soil_test_payload is not None:
            try:
                s_res = shap_explainer_service.explain_prediction(soil_test_payload, include_chart=True)
                shap_out = ShapExplanationResponse(soil_test_id=resolved_test_id, **s_res)
            except Exception as exc:
                logger.warning("SHAP skipped in hybrid response: %s", exc)

    return HybridFusionResponse(
        soil_image_id=resolved_image_id,
        soil_test_id=resolved_test_id,
        gradcam=gradcam_out,
        shap_explanation=shap_out,
        **fusion_res,
    )

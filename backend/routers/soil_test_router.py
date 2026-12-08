from typing import List, Optional
import os
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from database import get_db
from models import User, Farm, SoilTest, SoilImage, SoilAnalysis
from schemas import (
    SoilTestCreate,
    SoilTestResponse,
    DashboardStats,
    NutrientDeficiencyPredictRequest,
    NutrientDeficiencyPredictionResponse,
)
from dependencies import get_current_user
from nutrient_classifier import nutrient_classifier_service
from i18n_ai import (
    localize_deficiency_model_info,
    localize_deficiency_prediction,
    localize_degradation_analysis,
    localize_fertilizer_schedule,
    localize_gradcam_output,
    localize_hybrid_fusion,
    localize_shap_output,
    localize_soil_analysis,
    normalize_lang,
)
from fertilizer_calculator import calculate_fertilizer_schedule
from degradation_service import analyze_soil_degradation
from pdf_report_service import build_soil_test_pdf
from explainability_shap import shap_explainer_service
from explainability_gradcam import gradcam_service
from fusion_service import hybrid_fusion_service
from soil_classifier import SOIL_INFO
import storage_service

router = APIRouter(prefix="/api/soil-tests", tags=["Soil Tests"])


def build_soil_test_response(test: SoilTest, lang: Optional[str] = None) -> SoilTestResponse:
    """Serialize SoilTest and attach Gradient Boosting nutrient deficiency prediction if loaded."""
    resp = SoilTestResponse.model_validate(test)
    if nutrient_classifier_service.is_loaded:
        try:
            pred = nutrient_classifier_service.predict_deficiency(
                {
                    "nitrogen": test.nitrogen,
                    "phosphorus": test.phosphorus,
                    "potassium": test.potassium,
                    "ph": test.ph,
                    "organic_matter": test.organic_matter,
                    "moisture": test.moisture,
                }
            )
            pred = localize_deficiency_prediction(pred, lang)
            resp.nutrient_deficiency = NutrientDeficiencyPredictionResponse(**pred)
        except Exception:
            resp.nutrient_deficiency = None
    return resp


def compute_status(ph: float, nitrogen: float) -> str:
    """Determine soil health status based on pH and nitrogen levels."""
    if ph < 5.0 or ph > 8.5 or nitrogen < 50:
        return "Poor"
    if ph < 5.5 or ph > 8.0 or nitrogen < 100:
        return "Needs Attention"
    return "Healthy"


@router.post("", response_model=SoilTestResponse, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=SoilTestResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_soil_test(
    data: SoilTestCreate,
    x_language: Optional[str] = Header(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new soil test. Status is auto-computed from pH and nitrogen."""
    # If farm_id provided, verify ownership
    if data.farm_id is not None:
        farm = db.query(Farm).filter(
            Farm.id == data.farm_id, Farm.user_id == current_user.id
        ).first()
        if not farm:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Farm not found or not owned by you",
            )

    # If soil_image_id provided, verify ownership
    if data.soil_image_id is not None:
        image = db.query(SoilImage).filter(
            SoilImage.id == data.soil_image_id, SoilImage.user_id == current_user.id
        ).first()
        if not image:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Soil image not found or not owned by you",
            )

    soil_test = SoilTest(
        user_id=current_user.id,
        farm_id=data.farm_id,
        soil_image_id=data.soil_image_id,
        nitrogen=data.nitrogen,
        phosphorus=data.phosphorus,
        potassium=data.potassium,
        ph=data.ph,
        organic_matter=data.organic_matter,
        moisture=data.moisture,
        status=compute_status(data.ph, data.nitrogen),
        notes=data.notes,
    )
    db.add(soil_test)
    db.commit()
    db.refresh(soil_test)
    return build_soil_test_response(soil_test, lang=x_language or current_user.language_preference)


@router.get("", response_model=List[SoilTestResponse])
@router.get("/", response_model=List[SoilTestResponse], include_in_schema=False)
def list_soil_tests(
    farm_id: Optional[int] = Query(None),
    x_language: Optional[str] = Header(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all soil tests for the current user, optionally filtered by farm_id."""
    query = db.query(SoilTest).filter(SoilTest.user_id == current_user.id)
    if farm_id is not None:
        query = query.filter(SoilTest.farm_id == farm_id)
    tests = query.all()
    lang = x_language or current_user.language_preference
    return [build_soil_test_response(t, lang=lang) for t in tests]


@router.get("/stats", response_model=DashboardStats)
@router.get("/stats/", response_model=DashboardStats, include_in_schema=False)
def get_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return dashboard statistics for the current user's soil tests."""
    tests = db.query(SoilTest).filter(SoilTest.user_id == current_user.id).all()

    total = len(tests)
    healthy = sum(1 for t in tests if t.status == "Healthy")
    attention = sum(1 for t in tests if t.status == "Needs Attention")
    poor = sum(1 for t in tests if t.status == "Poor")

    return DashboardStats(
        total_tests=total,
        healthy_count=healthy,
        attention_count=attention,
        poor_count=poor,
    )


@router.post("/predict-deficiency", response_model=NutrientDeficiencyPredictionResponse)
@router.post("/predict-deficiency/", response_model=NutrientDeficiencyPredictionResponse, include_in_schema=False)
def predict_nutrient_deficiency(
    data: NutrientDeficiencyPredictRequest,
    x_language: Optional[str] = Header(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Predict soil nutrient deficiency category from structured soil test readings
    (or an existing owned soil_test_id) using the trained Gradient Boosting classifier.
    """
    if not nutrient_classifier_service.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Nutrient deficiency Gradient Boosting model is not loaded.",
        )

    if data.soil_test_id is not None:
        test = db.query(SoilTest).filter(
            SoilTest.id == data.soil_test_id, SoilTest.user_id == current_user.id
        ).first()
        if not test:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Soil test not found or not owned by you",
            )
        payload = {
            "nitrogen": test.nitrogen,
            "phosphorus": test.phosphorus,
            "potassium": test.potassium,
            "ph": test.ph,
            "organic_matter": test.organic_matter,
            "moisture": test.moisture,
        }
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
        result = nutrient_classifier_service.predict_deficiency(payload)
        result = localize_deficiency_prediction(result, x_language or current_user.language_preference)
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(val_err),
        )
    return NutrientDeficiencyPredictionResponse(**result)


@router.get("/deficiency-model-info")
@router.get("/deficiency-model-info/", include_in_schema=False)
def get_deficiency_model_info(
    x_language: Optional[str] = Header(None),
    current_user: User = Depends(get_current_user),
):
    """Return metadata, agronomic thresholds, evaluation metrics, and limitations for the GB model."""
    meta = nutrient_classifier_service.get_model_metadata()
    if not meta:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nutrient deficiency model metadata not found.",
        )
    return localize_deficiency_model_info(meta, x_language or current_user.language_preference)


@router.get("/{test_id}/pdf")
@router.get("/{test_id}/pdf/", include_in_schema=False)
def download_soil_test_pdf(
    test_id: int,
    x_language: Optional[str] = Header(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate and stream a downloadable binary PDF soil report for an owned SoilTest."""
    test = db.query(SoilTest).filter(
        SoilTest.id == test_id, SoilTest.user_id == current_user.id
    ).first()
    if not test:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soil test not found")

    lang = normalize_lang(x_language or current_user.language_preference)

    farm = None
    degradation_data = None
    if test.farm_id is not None:
        farm = db.query(Farm).filter(Farm.id == test.farm_id, Farm.user_id == current_user.id).first()
        farm_tests = (
            db.query(SoilTest)
            .filter(SoilTest.farm_id == test.farm_id, SoilTest.user_id == current_user.id)
            .order_by(SoilTest.tested_at.asc())
            .all()
        )
        degradation_data = localize_degradation_analysis(analyze_soil_degradation(farm_tests), lang)

    farm_dict = (
        {
            "farm_name": farm.farm_name,
            "field_name": farm.field_name,
            "location": farm.location,
            "area": farm.area,
            "soil_type": farm.soil_type,
        }
        if farm
        else None
    )
    test_payload = {
        "id": test.id,
        "nitrogen": test.nitrogen,
        "phosphorus": test.phosphorus,
        "potassium": test.potassium,
        "ph": test.ph,
        "organic_matter": test.organic_matter,
        "moisture": test.moisture,
        "status": test.status,
        "tested_at": test.tested_at.isoformat() if test.tested_at else None,
        "notes": test.notes,
    }

    deficiency = None
    shap_data = None
    if nutrient_classifier_service.is_loaded:
        try:
            deficiency = localize_deficiency_prediction(
                nutrient_classifier_service.predict_deficiency(test_payload),
                lang,
            )
        except ValueError:
            deficiency = None
        try:
            shap_data = shap_explainer_service.explain_prediction(test_payload, include_chart=True)
        except (ValueError, RuntimeError):
            shap_data = None

    image_analysis = None
    gradcam_data = None
    fusion_data = None
    precomputed_img_res = None
    target_img_ref = None

    if test.soil_image_id is not None:
        img = db.query(SoilImage).filter(
            SoilImage.id == test.soil_image_id, SoilImage.user_id == current_user.id
        ).first()
        analysis = (
            db.query(SoilAnalysis)
            .filter(SoilAnalysis.soil_image_id == test.soil_image_id, SoilAnalysis.user_id == current_user.id)
            .order_by(SoilAnalysis.analyzed_at.desc())
            .first()
        )
        if analysis:
            clean_probs = {k: v for k, v in (analysis.probabilities or {}).items() if not str(k).startswith("_")}
            soil_info = SOIL_INFO.get(analysis.predicted_soil_type, {})
            image_analysis = {
                "predicted_soil_type": analysis.predicted_soil_type,
                "predicted_soil_name": soil_info.get("name_en", analysis.predicted_soil_type.replace("_", " ")),
                "confidence": analysis.confidence,
                "probabilities": clean_probs,
            }
            precomputed_img_res = {
                "predicted_soil": analysis.predicted_soil_type,
                "predicted_soil_name": image_analysis["predicted_soil_name"],
                "confidence": analysis.confidence,
                "probabilities": clean_probs,
            }
        if img:
            if storage_service.exists(img.processed_path):
                target_img_ref = img.processed_path
            elif storage_service.exists(img.file_path):
                target_img_ref = img.file_path

    if target_img_ref:
        with storage_service.materialize_local_path(target_img_ref) as local_img_path:
            if local_img_path:
                try:
                    gradcam_data = gradcam_service.generate_gradcam_from_path(local_img_path)
                except (ValueError, FileNotFoundError, RuntimeError):
                    gradcam_data = None
                try:
                    fusion_data = hybrid_fusion_service.predict_hybrid(
                        image_path=local_img_path,
                        soil_test=test_payload,
                        precomputed_image_result=precomputed_img_res,
                    )
                except (ValueError, RuntimeError):
                    fusion_data = None
    else:
        try:
            fusion_data = hybrid_fusion_service.predict_hybrid(
                soil_test=test_payload,
                precomputed_image_result=precomputed_img_res,
            )
        except (ValueError, RuntimeError):
            fusion_data = None

    fert_schedule = localize_fertilizer_schedule(
        calculate_fertilizer_schedule(
            soil_test=test_payload,
            crop_name=None,
            area_acres=farm.area if farm else None,
            soil_type=(image_analysis.get("predicted_soil_type") if image_analysis else None) or (farm.soil_type if farm else None),
        ),
        lang,
    )
    if image_analysis:
        image_analysis = localize_soil_analysis(image_analysis, lang)
    if gradcam_data:
        gradcam_data = localize_gradcam_output(gradcam_data, lang)
    if shap_data:
        shap_data = localize_shap_output(shap_data, lang)
    if fusion_data:
        fusion_data = localize_hybrid_fusion(fusion_data, lang)

    pdf_bytes = build_soil_test_pdf(
        user_name=current_user.full_name or current_user.email,
        farm=farm_dict,
        soil_test=test_payload,
        deficiency=deficiency,
        image_analysis=image_analysis,
        fusion=fusion_data,
        gradcam=gradcam_data,
        shap=shap_data,
        fertilizer_schedule=fert_schedule,
        degradation_analysis=degradation_data,
        lang=lang,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="agrinex-soil-report-{test_id}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/{test_id}", response_model=SoilTestResponse)
@router.get("/{test_id}/", response_model=SoilTestResponse, include_in_schema=False)
def get_soil_test(
    test_id: int,
    x_language: Optional[str] = Header(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a single soil test by ID. Check ownership."""
    test = db.query(SoilTest).filter(
        SoilTest.id == test_id, SoilTest.user_id == current_user.id
    ).first()
    if not test:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soil test not found")
    return build_soil_test_response(test, lang=x_language or current_user.language_preference)


@router.delete("/{test_id}", status_code=status.HTTP_200_OK)
@router.delete("/{test_id}/", status_code=status.HTTP_200_OK, include_in_schema=False)
def delete_soil_test(
    test_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a soil test. Check ownership."""
    test = db.query(SoilTest).filter(
        SoilTest.id == test_id, SoilTest.user_id == current_user.id
    ).first()
    if not test:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soil test not found")

    db.delete(test)
    db.commit()
    return {"message": "Soil test deleted successfully"}

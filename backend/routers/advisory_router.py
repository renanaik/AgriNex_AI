import os
from typing import List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy.orm import Session
from PIL import Image, ImageOps

from database import get_db
from models import User, Farm, SoilImage, SoilAnalysis, SoilTest, SoilAdvisory
from schemas import AdvisoryGenerateRequest, SoilAdvisoryResponse, FertilizerPlanRequest, TtsSpeakRequest
from dependencies import get_current_user
from routers.soil_test_router import compute_status
from soil_classifier import classifier_service, MODEL_NAME, MODEL_VERSION
from advisory_engine import generate_combined_advisory
from fertilizer_calculator import calculate_fertilizer_schedule
from degradation_service import analyze_soil_degradation
from i18n_ai import (
    localize_advisory_output,
    localize_degradation_analysis,
    localize_fertilizer_schedule,
    localize_gradcam_output,
    localize_shap_output,
    normalize_lang,
)
from pdf_report_service import build_advisory_pdf
from explainability_gradcam import gradcam_service
from explainability_shap import shap_explainer_service
from nutrient_classifier import nutrient_classifier_service
import storage_service
from sarvam_tts_service import (
    synthesize_speech,
    TtsNotConfiguredError,
    UnsupportedTtsLanguageError,
    TtsUpstreamError,
)

router = APIRouter(prefix="/api/advisory", tags=["AI Soil & Crop Advisory"])


def build_advisory_response(
    adv: SoilAdvisory,
    farm: Optional[Farm] = None,
    lang: Optional[str] = None,
) -> SoilAdvisoryResponse:
    f = farm or adv.farm
    report_data = adv.report_data
    if lang and normalize_lang(lang) != "en":
        localized = localize_advisory_output(
            {
                "overall_status": adv.overall_status,
                "report_data": adv.report_data,
            },
            lang,
        )
        report_data = localized.get("report_data", report_data)
    return SoilAdvisoryResponse(
        id=adv.id,
        user_id=adv.user_id,
        farm_id=adv.farm_id,
        farm_name=f.farm_name if f else None,
        field_name=f.field_name if f else None,
        location=f.location if f else None,
        soil_image_id=adv.soil_image_id,
        soil_analysis_id=adv.soil_analysis_id,
        soil_test_id=adv.soil_test_id,
        season=adv.season,
        irrigation_available=adv.irrigation_available,
        advisory_version=adv.advisory_version,
        model_version=adv.model_version,
        overall_status=adv.overall_status,
        report_data=report_data,
        created_at=adv.created_at,
    )


@router.post("/generate", response_model=SoilAdvisoryResponse, status_code=status.HTTP_201_CREATED)
@router.post("/generate/", response_model=SoilAdvisoryResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def generate_advisory(
    data: AdvisoryGenerateRequest,
    x_language: Optional[str] = Header(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Generate and persistently store a Unified AI Soil Health & Crop Advisory Report
    combining farm metadata, soil image + MobileNetV3/OpenCV analysis, and soil test readings.
    """
    # 1. Verify farm ownership
    farm = db.query(Farm).filter(
        Farm.id == data.farm_id, Farm.user_id == current_user.id
    ).first()
    if not farm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Farm not found or not owned by you.",
        )

    # 2. Validate soil_image_id (must belong to current_user AND same farm_id)
    target_image: Optional[SoilImage] = None
    if data.soil_image_id is not None:
        target_image = db.query(SoilImage).filter(
            SoilImage.id == data.soil_image_id, SoilImage.user_id == current_user.id
        ).first()
        if not target_image:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Soil image not found or not owned by you.",
            )
        if target_image.farm_id is not None and target_image.farm_id != farm.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected soil image belongs to a different farm.",
            )

    # 3. Validate or resolve soil_analysis_id
    target_analysis: Optional[SoilAnalysis] = None
    if data.soil_analysis_id is not None:
        target_analysis = db.query(SoilAnalysis).filter(
            SoilAnalysis.id == data.soil_analysis_id, SoilAnalysis.user_id == current_user.id
        ).first()
        if not target_analysis:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Soil analysis record not found or not owned by you.",
            )
        if target_analysis.farm_id is not None and target_analysis.farm_id != farm.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected image analysis belongs to a different farm.",
            )
        if target_image is None and target_analysis.soil_image_id:
            target_image = db.query(SoilImage).filter(
                SoilImage.id == target_analysis.soil_image_id, SoilImage.user_id == current_user.id
            ).first()
    elif target_image is not None:
        # Use latest existing analysis for this image, or run classifier if file exists
        if target_image.analyses and len(target_image.analyses) > 0:
            target_analysis = target_image.analyses[0]
        elif target_image.file_path and os.path.isfile(target_image.file_path) and classifier_service.is_loaded:
            with Image.open(target_image.file_path) as pil_img:
                transposed = ImageOps.exif_transpose(pil_img)
                res = classifier_service.classify_image(transposed)
            target_analysis = SoilAnalysis(
                soil_image_id=target_image.id,
                user_id=current_user.id,
                farm_id=farm.id,
                predicted_soil_type=res["predicted_soil"],
                confidence=res["confidence"],
                probabilities=res["probabilities"],
                model_name=MODEL_NAME,
                model_version=MODEL_VERSION,
                analysis_status="completed",
            )
            db.add(target_analysis)
            db.flush()

    # 4. Validate soil_test_id OR process inline_soil_test
    target_test: Optional[SoilTest] = None
    soil_test_dict = None

    if data.soil_test_id is not None:
        target_test = db.query(SoilTest).filter(
            SoilTest.id == data.soil_test_id, SoilTest.user_id == current_user.id
        ).first()
        if not target_test:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Soil test not found or not owned by you.",
            )
        if target_test.farm_id is not None and target_test.farm_id != farm.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected soil test belongs to a different farm.",
            )
        soil_test_dict = {
            "nitrogen": target_test.nitrogen,
            "phosphorus": target_test.phosphorus,
            "potassium": target_test.potassium,
            "ph": target_test.ph,
            "organic_matter": target_test.organic_matter,
            "moisture": target_test.moisture,
        }
    elif data.inline_soil_test is not None:
        st_in = data.inline_soil_test
        soil_test_dict = {
            "nitrogen": st_in.nitrogen,
            "phosphorus": st_in.phosphorus,
            "potassium": st_in.potassium,
            "ph": st_in.ph,
            "organic_matter": st_in.organic_matter,
            "moisture": st_in.moisture,
        }
        if data.save_inline_soil_test:
            target_test = SoilTest(
                user_id=current_user.id,
                farm_id=farm.id,
                soil_image_id=target_image.id if target_image else None,
                nitrogen=st_in.nitrogen,
                phosphorus=st_in.phosphorus,
                potassium=st_in.potassium,
                ph=st_in.ph,
                organic_matter=st_in.organic_matter,
                moisture=st_in.moisture,
                status=compute_status(st_in.ph, st_in.nitrogen),
                notes=st_in.notes,
            )
            db.add(target_test)
            db.flush()

    if target_image is None and target_analysis is None and soil_test_dict is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least a soil image/analysis or soil test readings to generate an advisory.",
        )

    # 5. Run combined advisory engine
    farm_dict = {
        "farm_name": farm.farm_name,
        "field_name": farm.field_name,
        "location": farm.location,
        "area": farm.area,
        "soil_type": farm.soil_type,
    }
    with storage_service.materialize_local_path(target_image.file_path if target_image else None) as resolved_img_path:
        adv_output = generate_combined_advisory(
            farm=farm_dict,
            image_path=resolved_img_path,
            predicted_soil_type=target_analysis.predicted_soil_type if target_analysis else None,
            confidence=target_analysis.confidence if target_analysis else None,
            soil_test=soil_test_dict,
            season=data.season,
            irrigation_available=data.irrigation_available,
        )
    # Persist canonical English report_data so subsequent language switches can localize cleanly
    advisory = SoilAdvisory(
        user_id=current_user.id,
        farm_id=farm.id,
        soil_image_id=target_image.id if target_image else None,
        soil_analysis_id=target_analysis.id if target_analysis else None,
        soil_test_id=target_test.id if target_test else None,
        season=data.season,
        irrigation_available=data.irrigation_available,
        advisory_version=adv_output["advisory_version"],
        model_version=adv_output["model_version"],
        overall_status=adv_output["overall_status"],
        report_data=adv_output["report_data"],
    )
    db.add(advisory)
    db.commit()
    db.refresh(advisory)
    return build_advisory_response(
        advisory,
        farm=farm,
        lang=x_language or current_user.language_preference,
    )


@router.get("", response_model=List[SoilAdvisoryResponse])
@router.get("/", response_model=List[SoilAdvisoryResponse], include_in_schema=False)
def list_advisories(
    farm_id: Optional[int] = Query(None),
    x_language: Optional[str] = Header(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all saved AI Soil Health & Crop Advisory reports for the authenticated user."""
    query = db.query(SoilAdvisory).filter(SoilAdvisory.user_id == current_user.id)
    if farm_id is not None:
        query = query.filter(SoilAdvisory.farm_id == farm_id)
    advisories = query.order_by(SoilAdvisory.created_at.desc()).all()
    lang = x_language or current_user.language_preference
    return [build_advisory_response(a, lang=lang) for a in advisories]


@router.post("/fertilizer-plan")
@router.post("/fertilizer-plan/", include_in_schema=False)
def compute_fertilizer_plan(
    data: FertilizerPlanRequest,
    x_language: Optional[str] = Header(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Compute a crop- and area-specific fertilizer dosage & split schedule plan
    using a saved SoilTest and/or explicit NPK readings, with scientific caveats.
    """
    farm = None
    if data.farm_id is not None:
        farm = db.query(Farm).filter(Farm.id == data.farm_id, Farm.user_id == current_user.id).first()
        if not farm:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found or not owned by you.")

    soil_test_dict = {
        "nitrogen": data.nitrogen,
        "phosphorus": data.phosphorus,
        "potassium": data.potassium,
        "ph": data.ph,
        "organic_matter": data.organic_matter,
    }
    if data.soil_test_id is not None:
        test_row = db.query(SoilTest).filter(
            SoilTest.id == data.soil_test_id, SoilTest.user_id == current_user.id
        ).first()
        if not test_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Soil test not found or not owned by you.")
        soil_test_dict = {
            "nitrogen": data.nitrogen if data.nitrogen is not None else test_row.nitrogen,
            "phosphorus": data.phosphorus if data.phosphorus is not None else test_row.phosphorus,
            "potassium": data.potassium if data.potassium is not None else test_row.potassium,
            "ph": data.ph if data.ph is not None else test_row.ph,
            "organic_matter": data.organic_matter if data.organic_matter is not None else test_row.organic_matter,
        }
        if farm is None and test_row.farm_id is not None:
            farm = db.query(Farm).filter(Farm.id == test_row.farm_id, Farm.user_id == current_user.id).first()

    area_val = data.area_acres if data.area_acres is not None else (farm.area if farm else None)
    soil_type_val = data.soil_type or (farm.soil_type if farm else None)
    plan = calculate_fertilizer_schedule(
        soil_test=soil_test_dict,
        crop_name=data.crop_name,
        area_acres=area_val,
        soil_type=soil_type_val,
        irrigation_available=data.irrigation_available,
    )
    return localize_fertilizer_schedule(plan, x_language or current_user.language_preference)


@router.post("/tts")
@router.post("/tts/", include_in_schema=False)
def advisory_text_to_speech(
    data: TtsSpeakRequest,
    x_language: Optional[str] = Header(None),
    current_user: User = Depends(get_current_user),
):
    """Synthesize spoken advisory audio in en/gu/hi/kn via Sarvam AI TTS."""
    target_lang = data.language or x_language or current_user.language_preference or "en"
    try:
        audio_bytes, media_type = synthesize_speech(data.text, target_lang)
    except UnsupportedTtsLanguageError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except TtsNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except TtsUpstreamError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    return Response(
        content=audio_bytes,
        media_type=media_type,
        headers={"Cache-Control": "private, max-age=600"},
    )


@router.get("/{advisory_id}/pdf")
@router.get("/{advisory_id}/pdf/", include_in_schema=False)
def download_advisory_pdf(
    advisory_id: int,
    x_language: Optional[str] = Header(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate and stream a downloadable binary PDF for an owned SoilAdvisory report."""
    advisory = db.query(SoilAdvisory).filter(
        SoilAdvisory.id == advisory_id, SoilAdvisory.user_id == current_user.id
    ).first()
    if not advisory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Advisory report not found or not owned by you.",
        )

    lang = normalize_lang(x_language or current_user.language_preference)
    farm = advisory.farm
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

    degradation_data = None
    if advisory.farm_id is not None:
        farm_tests = (
            db.query(SoilTest)
            .filter(SoilTest.farm_id == advisory.farm_id, SoilTest.user_id == current_user.id)
            .order_by(SoilTest.tested_at.asc())
            .all()
        )
        degradation_data = localize_degradation_analysis(analyze_soil_degradation(farm_tests), lang)

    gradcam_data = None
    if advisory.soil_image_id is not None:
        img = db.query(SoilImage).filter(
            SoilImage.id == advisory.soil_image_id, SoilImage.user_id == current_user.id
        ).first()
        img_ref = None
        if img:
            if storage_service.exists(img.processed_path):
                img_ref = img.processed_path
            elif storage_service.exists(img.file_path):
                img_ref = img.file_path
        if img_ref:
            try:
                with storage_service.materialize_local_path(img_ref) as local_img_path:
                    if local_img_path:
                        gradcam_data = gradcam_service.generate_gradcam_from_path(local_img_path)
            except Exception:
                gradcam_data = None

    shap_data = None
    if advisory.soil_test_id is not None and nutrient_classifier_service.is_loaded:
        test = db.query(SoilTest).filter(
            SoilTest.id == advisory.soil_test_id, SoilTest.user_id == current_user.id
        ).first()
        if test:
            try:
                shap_data = shap_explainer_service.explain_prediction(
                    {
                        "nitrogen": test.nitrogen,
                        "phosphorus": test.phosphorus,
                        "potassium": test.potassium,
                        "ph": test.ph,
                        "organic_matter": test.organic_matter,
                        "moisture": test.moisture,
                    },
                    include_chart=True,
                )
            except Exception:
                shap_data = None

    if gradcam_data:
        gradcam_data = localize_gradcam_output(gradcam_data, lang)
    if shap_data:
        shap_data = localize_shap_output(shap_data, lang)

    localized_adv = localize_advisory_output(
        {
            "id": advisory.id,
            "season": advisory.season,
            "irrigation_available": advisory.irrigation_available,
            "advisory_version": advisory.advisory_version,
            "overall_status": advisory.overall_status,
            "report_data": advisory.report_data,
        },
        lang,
    )
    pdf_bytes = build_advisory_pdf(
        user_name=current_user.full_name or current_user.email,
        advisory=localized_adv,
        farm=farm_dict,
        gradcam=gradcam_data,
        shap=shap_data,
        degradation_analysis=degradation_data,
        lang=lang,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="agrinex-advisory-{advisory_id}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/{advisory_id}", response_model=SoilAdvisoryResponse)
@router.get("/{advisory_id}/", response_model=SoilAdvisoryResponse, include_in_schema=False)
def get_advisory(
    advisory_id: int,
    x_language: Optional[str] = Header(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve a single persisted AI Advisory report. Enforces ownership."""
    advisory = db.query(SoilAdvisory).filter(
        SoilAdvisory.id == advisory_id, SoilAdvisory.user_id == current_user.id
    ).first()
    if not advisory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Advisory report not found or not owned by you.",
        )
    return build_advisory_response(advisory, lang=x_language or current_user.language_preference)


@router.delete("/{advisory_id}", status_code=status.HTTP_200_OK)
@router.delete("/{advisory_id}/", status_code=status.HTTP_200_OK, include_in_schema=False)
def delete_advisory(
    advisory_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete an advisory report. Enforces ownership."""
    advisory = db.query(SoilAdvisory).filter(
        SoilAdvisory.id == advisory_id, SoilAdvisory.user_id == current_user.id
    ).first()
    if not advisory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Advisory report not found or not owned by you.",
        )
    db.delete(advisory)
    db.commit()
    return {"message": "Advisory report deleted successfully"}

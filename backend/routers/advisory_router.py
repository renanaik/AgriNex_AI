import os
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from PIL import Image, ImageOps

from database import get_db
from models import User, Farm, SoilImage, SoilAnalysis, SoilTest, SoilAdvisory
from schemas import AdvisoryGenerateRequest, SoilAdvisoryResponse
from dependencies import get_current_user
from routers.soil_test_router import compute_status
from soil_classifier import classifier_service, MODEL_NAME, MODEL_VERSION
from advisory_engine import generate_combined_advisory

router = APIRouter(prefix="/api/advisory", tags=["AI Soil & Crop Advisory"])


def build_advisory_response(adv: SoilAdvisory, farm: Optional[Farm] = None) -> SoilAdvisoryResponse:
    f = farm or adv.farm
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
        report_data=adv.report_data,
        created_at=adv.created_at,
    )


@router.post("/generate", response_model=SoilAdvisoryResponse, status_code=status.HTTP_201_CREATED)
@router.post("/generate/", response_model=SoilAdvisoryResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def generate_advisory(
    data: AdvisoryGenerateRequest,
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
    adv_output = generate_combined_advisory(
        farm=farm_dict,
        image_path=target_image.file_path if target_image else None,
        predicted_soil_type=target_analysis.predicted_soil_type if target_analysis else None,
        confidence=target_analysis.confidence if target_analysis else None,
        soil_test=soil_test_dict,
        season=data.season,
        irrigation_available=data.irrigation_available,
    )

    # 6. Persist in PostgreSQL soil_advisories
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
    return build_advisory_response(advisory, farm=farm)


@router.get("", response_model=List[SoilAdvisoryResponse])
@router.get("/", response_model=List[SoilAdvisoryResponse], include_in_schema=False)
def list_advisories(
    farm_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all saved AI Soil Health & Crop Advisory reports for the authenticated user."""
    query = db.query(SoilAdvisory).filter(SoilAdvisory.user_id == current_user.id)
    if farm_id is not None:
        query = query.filter(SoilAdvisory.farm_id == farm_id)
    advisories = query.order_by(SoilAdvisory.created_at.desc()).all()
    return [build_advisory_response(a) for a in advisories]


@router.get("/{advisory_id}", response_model=SoilAdvisoryResponse)
@router.get("/{advisory_id}/", response_model=SoilAdvisoryResponse, include_in_schema=False)
def get_advisory(
    advisory_id: int,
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
    return build_advisory_response(advisory)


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

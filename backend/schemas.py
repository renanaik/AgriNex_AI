import math
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


# ── User Schemas ──────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=100)
    email: str = Field(..., min_length=1, max_length=150)
    password: str = Field(..., min_length=6)
    phone: Optional[str] = Field(None, max_length=20)
    language_preference: str = Field("en", max_length=10)


class UserLogin(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    phone: Optional[str] = None
    language_preference: str
    created_at: datetime


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=1, max_length=100)
    phone: Optional[str] = Field(None, max_length=20)
    language_preference: Optional[str] = Field(None, max_length=10)


class TokenResponse(BaseModel):
    user: UserResponse
    token: str


# ── Farm Schemas ──────────────────────────────────────────────────────────────

class FarmCreate(BaseModel):
    farm_name: str = Field(..., min_length=1, max_length=100)
    field_name: Optional[str] = Field(None, max_length=100)
    location: Optional[str] = Field(None, max_length=200)
    area: Optional[float] = Field(None, ge=0)
    soil_type: Optional[str] = Field(None, max_length=50)


class FarmUpdate(BaseModel):
    farm_name: Optional[str] = Field(None, min_length=1, max_length=100)
    field_name: Optional[str] = Field(None, max_length=100)
    location: Optional[str] = Field(None, max_length=200)
    area: Optional[float] = Field(None, ge=0)
    soil_type: Optional[str] = Field(None, max_length=50)


class FarmResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    farm_name: str
    field_name: Optional[str] = None
    location: Optional[str] = None
    area: Optional[float] = None
    soil_type: Optional[str] = None
    created_at: datetime


# ── Soil Test Schemas ─────────────────────────────────────────────────────────

class SoilTestCreate(BaseModel):
    farm_id: Optional[int] = None
    soil_image_id: Optional[int] = None
    nitrogen: float = Field(..., ge=0, le=500)
    phosphorus: float = Field(..., ge=0, le=500)
    potassium: float = Field(..., ge=0, le=500)
    ph: float = Field(..., ge=0, le=14)
    organic_matter: Optional[float] = Field(None, ge=0, le=100)
    moisture: Optional[float] = Field(None, ge=0, le=100)
    notes: Optional[str] = None


class NutrientDeficiencyPredictRequest(BaseModel):
    soil_test_id: Optional[int] = None
    nitrogen: Optional[float] = Field(None, ge=0, le=500)
    phosphorus: Optional[float] = Field(None, ge=0, le=500)
    potassium: Optional[float] = Field(None, ge=0, le=500)
    ph: Optional[float] = Field(None, ge=0, le=14)
    organic_matter: Optional[float] = Field(None, ge=0, le=100)
    moisture: Optional[float] = Field(None, ge=0, le=100)

    @model_validator(mode="after")
    def validate_inputs(self):
        vals = [
            self.nitrogen,
            self.phosphorus,
            self.potassium,
            self.ph,
            self.organic_matter,
            self.moisture,
        ]
        for v in vals:
            if v is not None and not math.isfinite(v):
                raise ValueError("Soil test readings must be finite numbers.")
        if self.soil_test_id is None and all(v is None for v in vals):
            raise ValueError(
                "Provide soil_test_id or at least one soil test parameter."
            )
        return self


class NutrientDeficiencyPredictionResponse(BaseModel):
    predicted_category: str
    confidence: float
    probabilities: Dict[str, float]
    imputed_features: List[str] = []
    agronomic_threshold_flags: List[str] = []
    recommended_actions: List[str] = []
    model_name: str
    model_version: str
    is_experimental: bool = True
    disclaimer: str


class SoilTestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    farm_id: Optional[int] = None
    soil_image_id: Optional[int] = None
    nitrogen: float
    phosphorus: float
    potassium: float
    ph: float
    organic_matter: Optional[float] = None
    moisture: Optional[float] = None
    status: str
    notes: Optional[str] = None
    tested_at: datetime
    nutrient_deficiency: Optional[NutrientDeficiencyPredictionResponse] = None


# ── Soil Analysis Schemas ─────────────────────────────────────────────────────

class SoilAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    soil_image_id: int
    user_id: int
    farm_id: Optional[int] = None
    predicted_soil_type: str
    predicted_soil_name: Optional[str] = None
    confidence: float
    probabilities: Dict[str, float]
    model_name: str
    model_version: Optional[str] = None
    analysis_status: str
    analyzed_at: datetime
    soil_info: Optional[Dict[str, Any]] = None
    disclaimer: Optional[str] = None
    quality_status: Optional[str] = None
    quality_warning: Optional[str] = None
    confidence_warning: Optional[str] = None
    image_version_used: Optional[str] = None


# ── Soil Image Schemas ────────────────────────────────────────────────────────

class ImageClassifyRequest(BaseModel):
    use_processed: bool = False


class ImageProcessRequest(BaseModel):
    flip_horizontal: bool = False
    flip_vertical: bool = False
    rotate_90_steps: int = Field(default=0, ge=0, le=3)
    brightness: int = Field(default=0, ge=-100, le=100)
    background_removal: bool = False
    apply_clahe: bool = True
    reset: bool = False


class SoilImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    farm_id: Optional[int] = None
    soil_test_id: Optional[int] = None
    original_filename: str
    stored_filename: str
    file_path: Optional[str] = None
    processed_path: Optional[str] = None
    file_url: Optional[str] = None
    processed_url: Optional[str] = None
    storage_backend: Optional[str] = "local"
    file_size: int
    mime_type: str
    uploaded_at: datetime
    file_available: bool = True
    processed_available: bool = False
    latest_analysis: Optional[SoilAnalysisResponse] = None


# ── Farm History Schemas ──────────────────────────────────────────────────────

class FarmHistoryItem(BaseModel):
    id: str
    type: str  # 'soil_test' | 'image_analysis'
    timestamp: datetime
    title: str
    summary: str
    details: Dict[str, Any]


class FarmHistoryResponse(BaseModel):
    farm: FarmResponse
    total_images: int
    total_tests: int
    total_analyses: int
    latest_analysis: Optional[SoilAnalysisResponse] = None
    images: List[SoilImageResponse]
    soil_tests: List[SoilTestResponse]
    analyses: List[SoilAnalysisResponse]
    timeline: List[FarmHistoryItem]
    degradation_analysis: Optional[Dict[str, Any]] = None


# ── Dashboard Schemas ─────────────────────────────────────────────────────────

class DashboardStats(BaseModel):
    total_tests: int
    healthy_count: int
    attention_count: int
    poor_count: int


# ── Combined AI Soil Health & Crop Advisory Schemas ──────────────────────────

class InlineSoilTestInput(BaseModel):
    nitrogen: float = Field(..., ge=0, le=500)
    phosphorus: float = Field(..., ge=0, le=500)
    potassium: float = Field(..., ge=0, le=500)
    ph: float = Field(..., ge=0, le=14)
    organic_matter: Optional[float] = Field(None, ge=0, le=100)
    moisture: Optional[float] = Field(None, ge=0, le=100)
    notes: Optional[str] = None


class AdvisoryGenerateRequest(BaseModel):
    farm_id: int
    soil_image_id: Optional[int] = None
    soil_analysis_id: Optional[int] = None
    soil_test_id: Optional[int] = None
    inline_soil_test: Optional[InlineSoilTestInput] = None
    save_inline_soil_test: bool = True
    season: Optional[str] = None
    irrigation_available: Optional[str] = None


class FertilizerPlanRequest(BaseModel):
    farm_id: Optional[int] = None
    soil_test_id: Optional[int] = None
    crop_name: Optional[str] = None
    area_acres: Optional[float] = Field(None, gt=0, le=50000)
    soil_type: Optional[str] = None
    irrigation_available: Optional[str] = None
    nitrogen: Optional[float] = Field(None, ge=0, le=500)
    phosphorus: Optional[float] = Field(None, ge=0, le=500)
    potassium: Optional[float] = Field(None, ge=0, le=500)
    ph: Optional[float] = Field(None, ge=0, le=14)
    organic_matter: Optional[float] = Field(None, ge=0, le=100)


class TtsSpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=3000)
    language: Optional[str] = None


class SoilAdvisoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    farm_id: int
    farm_name: Optional[str] = None
    field_name: Optional[str] = None
    location: Optional[str] = None
    soil_image_id: Optional[int] = None
    soil_analysis_id: Optional[int] = None
    soil_test_id: Optional[int] = None
    season: Optional[str] = None
    irrigation_available: Optional[str] = None
    advisory_version: str
    model_version: Optional[str] = None
    overall_status: str
    report_data: Dict[str, Any]
    created_at: datetime


# ── Hybrid Fusion & Model Explainability (Grad-CAM + SHAP) Schemas ────────────

class GradCAMResponse(BaseModel):
    soil_image_id: int
    image_version_used: str = "original"
    predicted_soil: str
    predicted_soil_name: str
    target_class: str
    confidence: float
    target_layer: str
    feature_map_shape: List[int]
    image_width: int
    image_height: int
    overlay_width: int
    overlay_height: int
    hotspot_region: str
    high_activation_area_pct: float
    explanation: str
    overlay_image_base64: str


class ShapFeatureContribution(BaseModel):
    feature: str
    label: str
    unit: str = ""
    value: Optional[float] = None
    effective_value: float
    is_imputed: bool = False
    shap_value: float
    shap_pct_points: float
    abs_shap_value: float
    direction: str  # 'positive' | 'negative' | 'neutral'


class ShapExplainRequest(BaseModel):
    soil_test_id: Optional[int] = None
    nitrogen: Optional[float] = Field(None, ge=0, le=500)
    phosphorus: Optional[float] = Field(None, ge=0, le=500)
    potassium: Optional[float] = Field(None, ge=0, le=500)
    ph: Optional[float] = Field(None, ge=0, le=14)
    organic_matter: Optional[float] = Field(None, ge=0, le=100)
    moisture: Optional[float] = Field(None, ge=0, le=100)
    target_class: Optional[str] = None
    include_chart: bool = True

    @model_validator(mode="after")
    def validate_shap_inputs(self):
        vals = [
            self.nitrogen,
            self.phosphorus,
            self.potassium,
            self.ph,
            self.organic_matter,
            self.moisture,
        ]
        for v in vals:
            if v is not None and not math.isfinite(v):
                raise ValueError("Soil test readings must be finite numbers.")
        if self.soil_test_id is None and all(v is None for v in vals):
            raise ValueError("Provide soil_test_id or at least one soil test parameter.")
        return self


class ShapExplanationResponse(BaseModel):
    soil_test_id: Optional[int] = None
    predicted_category: str
    explained_class: str
    confidence: float
    explained_class_probability: float
    base_value_pct: float
    additivity_delta: float
    probabilities: Dict[str, float]
    imputed_features: List[str] = []
    feature_contributions: List[ShapFeatureContribution]
    top_positive_features: List[str] = []
    top_negative_features: List[str] = []
    strongest_feature: str
    explanation_summary: str
    explainer_method: str
    model_name: str
    model_version: str
    causal_disclaimer: str
    chart_image_base64: Optional[str] = None


class HybridFusionRequest(BaseModel):
    farm_id: Optional[int] = None
    soil_image_id: Optional[int] = None
    use_processed: bool = False
    soil_test_id: Optional[int] = None
    inline_soil_test: Optional[InlineSoilTestInput] = None
    include_explainability: bool = False

    @model_validator(mode="after")
    def validate_modalities(self):
        if (
            self.soil_image_id is None
            and self.soil_test_id is None
            and self.inline_soil_test is None
        ):
            raise ValueError(
                "Provide soil_image_id, soil_test_id, or inline_soil_test for hybrid assessment."
            )
        return self


class ModalityContributionSchema(BaseModel):
    image_weight: float
    structured_weight: float
    image_entropy_normalized: Optional[float] = None
    image_reliability: Optional[float] = None
    structured_entropy_normalized: Optional[float] = None
    structured_reliability: Optional[float] = None
    explanation: str


class FusedAssessmentSchema(BaseModel):
    overall_health_tier: str
    cross_modal_agreement: str
    summary: str
    cross_modal_findings: List[str]
    integrated_actions: List[str]
    modality_contributions: ModalityContributionSchema
    scientific_validation_note: str


class HybridFusionResponse(BaseModel):
    mode: str  # 'hybrid' | 'image_only' | 'soil_test_only'
    modalities_used: List[str]
    fusion_strategy: str
    fusion_version: str
    soil_image_id: Optional[int] = None
    soil_test_id: Optional[int] = None
    predicted_soil_type: Optional[str] = None
    predicted_soil_name: Optional[str] = None
    image_confidence: Optional[float] = None
    image_probabilities: Optional[Dict[str, float]] = None
    soil_info: Optional[Dict[str, Any]] = None
    predicted_nutrient_category: Optional[str] = None
    nutrient_confidence: Optional[float] = None
    nutrient_probabilities: Optional[Dict[str, float]] = None
    agronomic_threshold_flags: List[str] = []
    imputed_features: List[str] = []
    fused_assessment: FusedAssessmentSchema
    gradcam: Optional[GradCAMResponse] = None
    shap_explanation: Optional[ShapExplanationResponse] = None

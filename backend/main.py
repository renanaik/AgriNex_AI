import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import UPLOAD_DIR, SOIL_IMAGES_DIR, PROCESSED_DIR, ALLOWED_ORIGINS
from database import engine, Base
from i18n_ai import localize_error_detail
from routers.auth_router import router as auth_router
from routers.farm_router import router as farm_router
from routers.soil_test_router import router as soil_test_router
from routers.image_router import router as image_router
from routers.soil_classifier_router import router as soil_classifier_router
from routers.advisory_router import router as advisory_router
from routers.explainability_fusion_router import router as explainability_fusion_router
from soil_classifier import classifier_service


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: create all tables, required directories, compatibility views, and verify ML model."""
    Base.metadata.create_all(bind=engine)
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    os.makedirs(SOIL_IMAGES_DIR, exist_ok=True)
    os.makedirs(PROCESSED_DIR, exist_ok=True)

    # Ensure SQL updatable views 'images' and 'analysis' exist for transparent table compatibility
    try:
        from sqlalchemy import text
        with engine.begin() as conn:
            conn.execute(text("CREATE OR REPLACE VIEW images AS SELECT * FROM soil_images;"))
            conn.execute(text("CREATE OR REPLACE VIEW analysis AS SELECT * FROM soil_analyses;"))
    except Exception as e:
        print(f"[Database] Warning creating compatibility views: {e}")

    if classifier_service.is_loaded:
        print(f"[AgriNex ML] MobileNetV3 Soil Classifier loaded successfully on {classifier_service.device}.")
    else:
        print("[AgriNex ML] Warning: Soil Classifier model could not be loaded on startup.")
    yield


app = FastAPI(
    title="AgriNex Soil Health API",
    lifespan=lifespan,
)

# CORS middleware — configured via ALLOWED_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router)
app.include_router(farm_router)
app.include_router(soil_test_router)
app.include_router(image_router)
app.include_router(soil_classifier_router)
app.include_router(advisory_router)
app.include_router(explainability_fusion_router)


@app.exception_handler(HTTPException)
async def localized_http_exception_handler(request: Request, exc: HTTPException):
    lang = request.headers.get("X-Language")
    localized_detail = localize_error_detail(exc.detail, lang)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": localized_detail},
        headers=exc.headers,
    )


@app.get("/")
def root():
    return {"message": "AgriNex Soil Health API"}


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "agrinex-api"}

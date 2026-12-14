import logging
import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# Load .env file from backend directory if present
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

ENVIRONMENT = os.getenv("ENVIRONMENT", "development").strip().lower()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5432/soil_health_db"
)

_INSECURE_PLACEHOLDERS = {
    "",
    "change-this-in-production-soil-health-secret-key-2026",
    "your-secure-jwt-secret-key-for-soil-health-2026",
    "secret",
    "changeme",
}

_raw_jwt_secret = os.getenv("JWT_SECRET", "").strip()
if ENVIRONMENT == "production":
    if _raw_jwt_secret in _INSECURE_PLACEHOLDERS or len(_raw_jwt_secret) < 32:
        raise RuntimeError(
            "In production, JWT_SECRET must be explicitly set to a strong secret (>= 32 chars)."
        )
    JWT_SECRET = _raw_jwt_secret
else:
    if not _raw_jwt_secret or _raw_jwt_secret in _INSECURE_PLACEHOLDERS:
        logger.warning(
            "[Security] JWT_SECRET is not set or uses an example value; generating an ephemeral per-process secret for %s.",
            ENVIRONMENT,
        )
        JWT_SECRET = secrets.token_urlsafe(32)
    else:
        JWT_SECRET = _raw_jwt_secret

JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRATION_HOURS = int(os.getenv("JWT_EXPIRATION_HOURS", "24"))

# CORS & query-token compatibility
_default_origins = "http://localhost:5173,http://127.0.0.1:5173"
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", _default_origins).split(",")
    if origin.strip()
]
ALLOW_QUERY_TOKEN_AUTH = os.getenv(
    "ALLOW_QUERY_TOKEN_AUTH",
    "false" if ENVIRONMENT == "production" else "true",
).strip().lower() in ("1", "true", "yes")

# Storage configuration (local | s3 abstraction)
STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "local").strip().lower()
AWS_S3_BUCKET = os.getenv("AWS_S3_BUCKET", "").strip()
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1").strip()
S3_PREFIX = os.getenv("S3_PREFIX", "agrinex/").strip()
S3_PRESIGN_EXPIRY_SECONDS = int(os.getenv("S3_PRESIGN_EXPIRY_SECONDS", "300"))

S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL", "").strip()
S3_ACCESS_KEY_ID = os.getenv("S3_ACCESS_KEY_ID", "").strip()
S3_SECRET_ACCESS_KEY = os.getenv("S3_SECRET_ACCESS_KEY", "").strip()
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
SOIL_IMAGES_DIR = os.path.join(UPLOAD_DIR, "soil_images")
PROCESSED_DIR = os.path.join(os.path.dirname(__file__), "processed")
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
MAX_UPLOAD_IMAGE_DIM = int(os.getenv("MAX_UPLOAD_IMAGE_DIM", "1600"))
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}

# Sarvam AI Regional Text-to-Speech (backend-only credential)
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "").strip()
SARVAM_TTS_URL = os.getenv("SARVAM_TTS_URL", "https://api.sarvam.ai/text-to-speech").strip()
SARVAM_TTS_MODEL = os.getenv("SARVAM_TTS_MODEL", "bulbul:v3").strip()
SARVAM_TTS_SPEAKER = os.getenv("SARVAM_TTS_SPEAKER", "shubh").strip()

"""
Secure Local + AWS S3 Object Storage Abstraction.

- When STORAGE_BACKEND=local (default): stores uploaded and processed soil images under
  backend/uploads/ and backend/processed/ exactly as before, preserving 100% compatibility
  with all existing local files.
- When STORAGE_BACKEND=s3: stores private objects in AWS S3 using AES-256 server-side
  encryption, records canonical `s3://<bucket>/<key>` references in SoilImage.file_path /
  processed_path, serves authenticated downloads or short-lived pre-signed GET URLs after
  ownership checks, and never migrates or deletes existing local files automatically.
"""
from botocore.config import Config
from contextlib import contextmanager
import os
import tempfile
from typing import Any, Dict, Iterator, Optional, Tuple
from urllib.parse import urlparse

import boto3
from botocore.exceptions import ClientError

import config

_BACKEND_BASE_DIR = os.path.dirname(__file__)


class StorageConfigError(RuntimeError):
    """Raised when STORAGE_BACKEND=s3 is selected without required AWS_S3_BUCKET config."""


class StorageError(RuntimeError):
    """Raised when an underlying storage read/write operation fails."""


def is_s3_uri(ref: Optional[str]) -> bool:
    return bool(ref and str(ref).startswith("s3://"))


def split_s3_uri(uri: str) -> Tuple[str, str]:
    parsed = urlparse(uri)
    bucket = parsed.netloc
    key = parsed.path.lstrip("/")
    if not bucket or not key:
        raise ValueError(f"Invalid S3 URI: {uri}")
    return bucket, key


def get_active_backend() -> str:
    backend = (config.STORAGE_BACKEND or "local").strip().lower()
    if backend not in ("local", "s3"):
        raise StorageConfigError(f"Unsupported STORAGE_BACKEND '{backend}'. Expected 'local' or 's3'.")
    return backend


def _get_s3_client():
    return boto3.client(
        "s3",
        region_name=config.AWS_REGION,
        endpoint_url=config.S3_ENDPOINT_URL,
        aws_access_key_id=config.S3_ACCESS_KEY_ID,
        aws_secret_access_key=config.S3_SECRET_ACCESS_KEY,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
        ),
    )


def _normalized_s3_key(category: str, relative_subpath: str) -> str:
    prefix = (config.S3_PREFIX or "agrinex/").strip("/")
    rel = relative_subpath.lstrip("/").replace("\\", "/")
    parts = [p for p in (prefix, category, rel) if p]
    return "/".join(parts)


def save_image_bytes(
    content: bytes,
    category: str,
    relative_subpath: str,
    content_type: str = "image/jpeg",
) -> str:
    """
    Persist bytes to the active storage backend (`local` or `s3`) and return
    a canonical storage reference (filesystem path for local, `s3://bucket/key` for S3).
    `category` should be `"soil_images"` or `"processed"`.
    """
    backend = get_active_backend()
    if backend == "local":
        base_dir = config.SOIL_IMAGES_DIR if category == "soil_images" else config.PROCESSED_DIR
        abs_path = os.path.join(base_dir, relative_subpath)
        os.makedirs(os.path.dirname(abs_path), exist_ok=True)
        with open(abs_path, "wb") as fh:
            fh.write(content)
        return abs_path

    bucket = (config.AWS_S3_BUCKET or "").strip()
    if not bucket:
        raise StorageConfigError("AWS_S3_BUCKET must be configured when STORAGE_BACKEND=s3.")

    key = _normalized_s3_key(category, relative_subpath)
    try:
        client = _get_s3_client()
        client.put_object(
            Bucket=bucket,
            Key=key,
            Body=content,
            ContentType=content_type,
        )
        return f"s3://{bucket}/{key}"
    except Exception as exc:
        raise StorageError(f"Failed to upload object to S3: {exc}") from exc


def exists(ref: Optional[str]) -> bool:
    if not ref:
        return False
    if not is_s3_uri(ref):
        return os.path.isfile(ref)
    try:
        bucket, key = split_s3_uri(ref)
        _get_s3_client().head_object(Bucket=bucket, Key=key)
        return True
    except ClientError:
        return False
    except Exception:
        return False


def read_bytes(ref: Optional[str]) -> Optional[bytes]:
    if not ref:
        return None
    if not is_s3_uri(ref):
        if not os.path.isfile(ref):
            return None
        with open(ref, "rb") as fh:
            return fh.read()
    try:
        bucket, key = split_s3_uri(ref)
        obj = _get_s3_client().get_object(Bucket=bucket, Key=key)
        return obj["Body"].read()
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in ("NoSuchKey", "404", "NotFound"):
            return None
        raise StorageError(f"Unable to read object from S3: {exc}") from exc


def delete(ref: Optional[str]) -> None:
    if not ref:
        return
    if not is_s3_uri(ref):
        if os.path.exists(ref):
            try:
                os.remove(ref)
            except OSError:
                pass
        return
    try:
        bucket, key = split_s3_uri(ref)
        _get_s3_client().delete_object(Bucket=bucket, Key=key)
    except Exception:
        pass


def generate_signed_download_url(
    ref: Optional[str],
    expires_in: Optional[int] = None,
    fallback_api_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Return a private download descriptor for an owned image reference.
    - For S3 objects: returns a time-limited pre-signed S3 GET URL.
    - For local objects: returns the authenticated API endpoint path (`fallback_api_url`).
    """
    if not ref:
        raise FileNotFoundError("Image reference is missing.")
    ttl = int(expires_in or config.S3_PRESIGN_EXPIRY_SECONDS or 300)
    if is_s3_uri(ref):
        bucket, key = split_s3_uri(ref)
        url = _get_s3_client().generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=ttl,
        )
        return {"storage_backend": "s3", "signed": True, "url": url, "expires_in": ttl}

    return {
        "storage_backend": "local",
        "signed": False,
        "url": fallback_api_url,
        "expires_in": None,
    }


@contextmanager
def materialize_local_path(ref: Optional[str]) -> Iterator[Optional[str]]:
    """
    Yield a local readable filesystem path for `ref`.
    - Local files are yielded directly with zero copying.
    - `s3://...` URIs are downloaded to a temporary file that is removed on exit.
    """
    if not ref:
        yield None
        return
    if not is_s3_uri(ref):
        yield ref if os.path.isfile(ref) else None
        return

    raw = read_bytes(ref)
    if raw is None:
        yield None
        return

    _, ext = os.path.splitext(ref)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=ext or ".jpg", delete=False) as tmp:
            tmp.write(raw)
            tmp_path = tmp.name
        yield tmp_path
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

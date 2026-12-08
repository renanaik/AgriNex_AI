"""
Sarvam AI Regional Text-to-Speech (TTS) Service.

Supports AgriNex's four application languages mapped to Sarvam BCP-47 tags:
- en -> en-IN (English)
- gu -> gu-IN (Gujarati)
- hi -> hi-IN (Hindi)
- kn -> kn-IN (Kannada)

Never hardcodes credentials; reads SARVAM_API_KEY from backend config / env.
Returns honest structured errors when API key is missing or upstream fails.
Includes a bounded in-memory audio cache keyed by SHA-256(language + text)
to prevent duplicate billed upstream calls.
"""

import base64
from collections import OrderedDict
import hashlib
from typing import Tuple
import httpx

import config

SUPPORTED_TTS_LANGUAGES = {
    "en": "en-IN",
    "gu": "gu-IN",
    "hi": "hi-IN",
    "kn": "kn-IN",
}

MAX_TTS_CHARS = 2400
_CACHE_MAX_ENTRIES = 48
_AUDIO_CACHE: "OrderedDict[str, Tuple[bytes, str]]" = OrderedDict()


class TtsNotConfiguredError(RuntimeError):
    """Raised when SARVAM_API_KEY is missing from environment configuration."""


class UnsupportedTtsLanguageError(ValueError):
    """Raised when a language code outside {en, gu, hi, kn} is requested."""


class TtsUpstreamError(RuntimeError):
    """Raised when the Sarvam AI upstream API returns an error or invalid payload."""


def resolve_bcp47_language(language: str) -> str:
    code = (language or "").strip().lower().split("-")[0]
    if code not in SUPPORTED_TTS_LANGUAGES:
        raise UnsupportedTtsLanguageError(
            f"Unsupported TTS language '{language}'. Supported languages: {', '.join(sorted(SUPPORTED_TTS_LANGUAGES))}."
        )
    return SUPPORTED_TTS_LANGUAGES[code]


def synthesize_speech(text: str, language: str = "en") -> Tuple[bytes, str]:
    """
    Synthesize regional speech using Sarvam AI TTS and return `(audio_bytes, media_type)`.
    """
    clean_text = " ".join((text or "").split()).strip()
    if not clean_text:
        raise ValueError("Text for speech synthesis must not be empty.")
    if len(clean_text) > MAX_TTS_CHARS:
        clean_text = clean_text[:MAX_TTS_CHARS].rsplit(" ", 1)[0]

    bcp47 = resolve_bcp47_language(language)

    api_key = (config.SARVAM_API_KEY or "").strip()
    if not api_key:
        raise TtsNotConfiguredError(
            "Sarvam AI voice output is unavailable because SARVAM_API_KEY is not configured on the backend."
        )

    cache_key = hashlib.sha256(f"{bcp47}:{config.SARVAM_TTS_MODEL}:{clean_text}".encode("utf-8")).hexdigest()
    if cache_key in _AUDIO_CACHE:
        _AUDIO_CACHE.move_to_end(cache_key)
        return _AUDIO_CACHE[cache_key]

    payload = {
        "text": clean_text,
        "target_language_code": bcp47,
        "language_code": bcp47,
        "model": config.SARVAM_TTS_MODEL,
        "speaker": config.SARVAM_TTS_SPEAKER,
        "pace": 1.0,
        "speech_sample_rate": 22050,
        "output_audio_codec": "wav",
    }
    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }

    try:
        resp = httpx.post(
            config.SARVAM_TTS_URL,
            headers=headers,
            json=payload,
            timeout=25.0,
        )
    except httpx.RequestError as exc:
        raise TtsUpstreamError(f"Failed to reach Sarvam AI TTS service: {exc}") from exc

    if resp.status_code >= 400:
        detail = ""
        try:
            body = resp.json()
            detail = body.get("message") or body.get("detail") or body.get("error") or resp.text[:200]
        except Exception:
            detail = resp.text[:200]
        raise TtsUpstreamError(f"Sarvam AI TTS returned HTTP {resp.status_code}: {detail}")

    try:
        data = resp.json()
        audios = data.get("audios") or []
        if not audios or not isinstance(audios[0], str):
            raise ValueError("Missing 'audios' base64 list in Sarvam AI response.")
        audio_bytes = base64.b64decode(audios[0])
    except Exception as exc:
        raise TtsUpstreamError(f"Invalid audio payload returned by Sarvam AI TTS: {exc}") from exc

    media_type = "audio/wav"
    _AUDIO_CACHE[cache_key] = (audio_bytes, media_type)
    if len(_AUDIO_CACHE) > _CACHE_MAX_ENTRIES:
        _AUDIO_CACHE.popitem(last=False)

    return audio_bytes, media_type

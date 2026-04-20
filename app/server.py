from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response

from .audio import CONTENT_TYPES, encode
from .config import get_settings
from .engine import TTSEngine
from .schemas import (
    HealthResponse,
    LanguagesResponse,
    SpeechRequest,
    VoiceInfo,
    VoiceList,
)
from .voices import VoiceCatalog

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logging.basicConfig(level=settings.log_level.upper())
    app.state.settings = settings
    app.state.catalog = VoiceCatalog(settings.voices_path)
    app.state.engine = None
    try:
        app.state.engine = TTSEngine(settings)
    except Exception:
        log.exception("failed to load Chatterbox model")
        raise
    yield


app = FastAPI(title="Chatterbox OpenAI-TTS API", version="1.0.0", lifespan=lifespan)


@app.get("/healthz", response_model=HealthResponse)
async def healthz(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    engine: TTSEngine | None = request.app.state.engine
    if engine is None:
        return HealthResponse(status="loading", variant=settings.chatterbox_variant)
    return HealthResponse(
        status="ok",
        variant=engine.variant,
        sample_rate=engine.sample_rate,
        device=str(engine.device),
        has_builtin_voice=engine.has_builtin_voice,
    )


@app.get("/v1/audio/voices", response_model=VoiceList)
async def list_voices(request: Request) -> VoiceList:
    catalog: VoiceCatalog = request.app.state.catalog
    base = str(request.base_url).rstrip("/")
    voices = catalog.scan()
    data = [
        VoiceInfo(
            id=v.id,
            preview_url=f"{base}/v1/audio/voices/preview?id={quote(v.id, safe='')}",
            prompt_text=v.prompt_text,
        )
        for v in voices.values()
    ]
    return VoiceList(data=data)


@app.get("/v1/audio/voices/preview")
async def preview_voice(id: str, request: Request):
    catalog: VoiceCatalog = request.app.state.catalog
    voice = catalog.get(id)
    if voice is None:
        raise HTTPException(status_code=404, detail=f"voice '{id}' not found")
    return FileResponse(path=str(voice.wav_path), media_type="audio/wav", filename=f"{id}.wav")


@app.get("/v1/audio/languages", response_model=LanguagesResponse)
async def list_languages(request: Request) -> LanguagesResponse:
    engine: TTSEngine = request.app.state.engine
    if engine is None:
        raise HTTPException(status_code=503, detail="engine not ready")
    return LanguagesResponse(data=engine.supported_languages())


@app.post("/v1/audio/speech")
async def create_speech(body: SpeechRequest, request: Request):
    settings = request.app.state.settings
    engine: TTSEngine = request.app.state.engine
    catalog: VoiceCatalog = request.app.state.catalog

    text = (body.input or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="input is empty")
    if len(text) > settings.max_input_chars:
        raise HTTPException(
            status_code=413,
            detail=f"input exceeds {settings.max_input_chars} chars",
        )
    if body.response_format not in CONTENT_TYPES:
        raise HTTPException(status_code=422, detail=f"unsupported response_format: {body.response_format}")

    audio_prompt_path: str | None = None
    if body.voice is not None:
        voice = catalog.get(body.voice)
        if voice is None:
            raise HTTPException(status_code=404, detail=f"voice '{body.voice}' not found")
        audio_prompt_path = str(voice.wav_path)
    elif not engine.has_builtin_voice:
        raise HTTPException(
            status_code=422,
            detail="voice is required (no built-in voice available for this variant)",
        )

    if engine.variant == "multilingual":
        lang = (body.language or settings.chatterbox_default_language).lower()
        supported = engine.supported_languages()
        if lang not in supported:
            raise HTTPException(
                status_code=422,
                detail=f"unsupported language '{lang}'; see /v1/audio/languages",
            )

    overrides = body.model_dump(
        include={
            "temperature", "top_p", "top_k", "min_p",
            "repetition_penalty", "exaggeration", "cfg_weight",
        },
        exclude_none=True,
    )

    try:
        wav = await engine.synthesize(
            text=text,
            audio_prompt_path=audio_prompt_path,
            language=body.language,
            overrides=overrides,
        )
    except AssertionError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except Exception as e:
        log.exception("inference failed")
        raise HTTPException(status_code=500, detail=f"inference failed: {e}") from e

    try:
        audio_bytes, content_type = encode(wav, engine.sample_rate, body.response_format, speed=body.speed)
    except Exception as e:
        log.exception("encoding failed")
        raise HTTPException(status_code=500, detail=f"encoding failed: {e}") from e

    return Response(content=audio_bytes, media_type=content_type)

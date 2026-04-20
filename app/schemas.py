from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


ResponseFormat = Literal["mp3", "opus", "aac", "flac", "wav", "pcm"]


class SpeechRequest(BaseModel):
    model: Optional[str] = Field(default=None, description="Accepted for OpenAI compatibility; ignored.")
    input: str = Field(..., description="Text to synthesize.")
    voice: Optional[str] = Field(
        default=None,
        description="Voice id matching a reference wav in the voices directory. "
                    "Omit entirely to use the model's built-in voice (if available).",
    )
    response_format: ResponseFormat = Field(default="mp3")
    speed: float = Field(default=1.0, ge=0.25, le=4.0)

    language: Optional[str] = Field(
        default=None,
        description="ISO-639 language code; required for the multilingual variant.",
    )
    exaggeration: Optional[float] = Field(
        default=None, ge=0.0, le=2.0,
        description="Emotion exaggeration (en/multilingual only).",
    )
    cfg_weight: Optional[float] = Field(
        default=None, ge=0.0, le=5.0,
        description="Classifier-free guidance weight (en/multilingual only).",
    )
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    top_p: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    top_k: Optional[int] = Field(default=None, ge=0)
    min_p: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    repetition_penalty: Optional[float] = Field(default=None, ge=1.0)


class VoiceInfo(BaseModel):
    id: str
    preview_url: Optional[str] = None
    prompt_text: str = ""


class VoiceList(BaseModel):
    object: Literal["list"] = "list"
    data: list[VoiceInfo]


class HealthResponse(BaseModel):
    status: Literal["ok", "loading", "error"]
    variant: str
    sample_rate: Optional[int] = None
    device: Optional[str] = None
    has_builtin_voice: Optional[bool] = None


class LanguagesResponse(BaseModel):
    object: Literal["list"] = "list"
    data: dict[str, str]

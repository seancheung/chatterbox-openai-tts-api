from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


Variant = Literal["en", "multilingual", "turbo"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False, extra="ignore")

    chatterbox_variant: Variant = Field(default="en")
    chatterbox_voices_dir: str = Field(default="/voices")
    chatterbox_cuda_index: int = Field(default=0, ge=0)

    chatterbox_temperature: float = Field(default=0.8, ge=0.0, le=2.0)
    chatterbox_top_p: float = Field(default=1.0, ge=0.0, le=1.0)
    chatterbox_top_k: int = Field(default=1000, ge=0)
    chatterbox_min_p: float = Field(default=0.05, ge=0.0, le=1.0)
    chatterbox_repetition_penalty: float = Field(default=1.2, ge=1.0)
    chatterbox_exaggeration: float = Field(default=0.5, ge=0.0, le=2.0)
    chatterbox_cfg_weight: float = Field(default=0.5, ge=0.0, le=5.0)
    chatterbox_default_language: str = Field(default="en")

    max_input_chars: int = Field(default=8000)
    default_response_format: Literal["mp3", "opus", "aac", "flac", "wav", "pcm"] = Field(default="mp3")

    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)
    log_level: str = Field(default="info")

    @field_validator("chatterbox_variant", mode="before")
    @classmethod
    def _normalize_variant(cls, v):
        if v is None:
            return "en"
        s = str(v).strip().lower()
        aliases = {
            "english": "en",
            "chatterbox": "en",
            "mtl": "multilingual",
            "multi": "multilingual",
        }
        return aliases.get(s, s)

    @property
    def voices_path(self) -> Path:
        return Path(self.chatterbox_voices_dir)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, Optional

log = logging.getLogger(__name__)


def _resolve_device(cuda_index: int) -> str:
    import torch

    if torch.cuda.is_available():
        return f"cuda:{cuda_index}"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


class TTSEngine:
    """Thin wrapper around Chatterbox's three model classes.

    The variant is picked at construction time from settings and maps to:
        en            -> chatterbox.tts.ChatterboxTTS
        multilingual  -> chatterbox.mtl_tts.ChatterboxMultilingualTTS
        turbo         -> chatterbox.tts_turbo.ChatterboxTurboTTS
    """

    def __init__(self, settings):
        self.variant = settings.chatterbox_variant
        self.device = _resolve_device(settings.chatterbox_cuda_index)
        self.settings = settings

        log.info("loading Chatterbox variant=%s device=%s", self.variant, self.device)
        if self.variant == "en":
            from chatterbox.tts import ChatterboxTTS
            self.model = ChatterboxTTS.from_pretrained(device=self.device)
        elif self.variant == "multilingual":
            from chatterbox.mtl_tts import ChatterboxMultilingualTTS
            self.model = ChatterboxMultilingualTTS.from_pretrained(device=self.device)
        elif self.variant == "turbo":
            from chatterbox.tts_turbo import ChatterboxTurboTTS
            self.model = ChatterboxTurboTTS.from_pretrained(device=self.device)
        else:
            raise RuntimeError(f"unknown chatterbox_variant: {self.variant}")

        self.sample_rate = int(self.model.sr)
        self.has_builtin_voice = getattr(self.model, "conds", None) is not None
        self._lock = asyncio.Lock()
        log.info(
            "engine ready: variant=%s sample_rate=%s builtin_voice=%s",
            self.variant, self.sample_rate, self.has_builtin_voice,
        )

    def supported_languages(self) -> Dict[str, str]:
        if self.variant == "multilingual":
            from chatterbox.mtl_tts import ChatterboxMultilingualTTS
            return ChatterboxMultilingualTTS.get_supported_languages()
        return {"en": "English"}

    async def synthesize(
        self,
        text: str,
        audio_prompt_path: Optional[str],
        language: Optional[str],
        overrides: Dict[str, Any],
    ):
        kwargs = self._build_kwargs(audio_prompt_path, language, overrides)
        async with self._lock:
            wav = await asyncio.to_thread(self._run_inference, text, kwargs)
        return wav

    def _build_kwargs(
        self,
        audio_prompt_path: Optional[str],
        language: Optional[str],
        overrides: Dict[str, Any],
    ) -> Dict[str, Any]:
        s = self.settings

        def pick(name: str, default):
            v = overrides.get(name)
            return default if v is None else v

        if self.variant == "turbo":
            kw: Dict[str, Any] = dict(
                temperature=pick("temperature", s.chatterbox_temperature),
                top_p=pick("top_p", s.chatterbox_top_p),
                top_k=pick("top_k", s.chatterbox_top_k),
                repetition_penalty=pick("repetition_penalty", s.chatterbox_repetition_penalty),
            )
            if audio_prompt_path:
                kw["audio_prompt_path"] = audio_prompt_path
            return kw

        kw = dict(
            temperature=pick("temperature", s.chatterbox_temperature),
            top_p=pick("top_p", s.chatterbox_top_p),
            min_p=pick("min_p", s.chatterbox_min_p),
            repetition_penalty=pick("repetition_penalty", s.chatterbox_repetition_penalty),
            exaggeration=pick("exaggeration", s.chatterbox_exaggeration),
            cfg_weight=pick("cfg_weight", s.chatterbox_cfg_weight),
        )
        if audio_prompt_path:
            kw["audio_prompt_path"] = audio_prompt_path
        if self.variant == "multilingual":
            kw["language_id"] = (language or s.chatterbox_default_language).lower()
        return kw

    def _run_inference(self, text: str, kwargs: Dict[str, Any]):
        return self.model.generate(text, **kwargs)

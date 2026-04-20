from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Voice:
    id: str
    wav_path: Path
    prompt_text: str


class VoiceCatalog:
    """Scans a directory for `xxx.wav` reference clips.

    A matching `xxx.txt` (UTF-8) is optional and, if present, is returned as
    the voice's `prompt_text` (free-form description or transcript — Chatterbox
    does not use it for inference).
    """

    def __init__(self, root: Path):
        self.root = root

    def _read_text(self, path: Path) -> str:
        try:
            raw = path.read_bytes()
        except OSError:
            return ""
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]
        try:
            return raw.decode("utf-8").strip()
        except UnicodeDecodeError:
            return ""

    def scan(self) -> Dict[str, Voice]:
        voices: Dict[str, Voice] = {}
        if not self.root.exists() or not self.root.is_dir():
            log.warning("voices directory %s missing or not a dir", self.root)
            return voices

        wavs = {
            p.stem: p
            for p in self.root.iterdir()
            if p.is_file() and p.suffix.lower() == ".wav"
        }
        for vid in sorted(wavs):
            txt_path = self.root / f"{vid}.txt"
            prompt_text = self._read_text(txt_path) if txt_path.exists() else ""
            voices[vid] = Voice(id=vid, wav_path=wavs[vid], prompt_text=prompt_text)

        return voices

    def get(self, vid: str) -> Optional[Voice]:
        return self.scan().get(vid)

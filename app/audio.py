from __future__ import annotations

import io
from typing import Tuple, Union

import numpy as np
import soundfile as sf

try:
    import torch
except ImportError:  # pragma: no cover
    torch = None  # type: ignore


CONTENT_TYPES = {
    "mp3": "audio/mpeg",
    "opus": "audio/ogg",
    "aac": "audio/aac",
    "flac": "audio/flac",
    "wav": "audio/wav",
    "pcm": "application/octet-stream",
}

AudioLike = Union[np.ndarray, "torch.Tensor"]


def _to_mono_float32(audio: AudioLike) -> np.ndarray:
    if torch is not None and isinstance(audio, torch.Tensor):
        arr = audio.detach().cpu().numpy()
    else:
        arr = np.asarray(audio)
    if arr.ndim == 2:
        arr = arr.mean(axis=0) if arr.shape[0] < arr.shape[1] else arr.mean(axis=1)
    arr = arr.astype(np.float32, copy=False)
    return np.clip(arr, -1.0, 1.0)


def adjust_speed(samples: np.ndarray, sample_rate: int, speed: float) -> np.ndarray:
    if abs(speed - 1.0) < 1e-3:
        return samples
    import soxr

    target_rate = max(1, int(round(sample_rate / speed)))
    return soxr.resample(samples, sample_rate, target_rate).astype(np.float32, copy=False)


def encode(audio: AudioLike, sample_rate: int, fmt: str, speed: float = 1.0) -> Tuple[bytes, str]:
    fmt = fmt.lower()
    if fmt not in CONTENT_TYPES:
        raise ValueError(f"unsupported response_format: {fmt}")

    samples = _to_mono_float32(audio)
    samples = adjust_speed(samples, sample_rate, speed)

    if fmt == "wav":
        buf = io.BytesIO()
        sf.write(buf, samples, sample_rate, format="WAV", subtype="PCM_16")
        return buf.getvalue(), CONTENT_TYPES[fmt]

    if fmt == "flac":
        buf = io.BytesIO()
        sf.write(buf, samples, sample_rate, format="FLAC")
        return buf.getvalue(), CONTENT_TYPES[fmt]

    if fmt == "pcm":
        pcm = (samples * 32767.0).astype("<i2").tobytes()
        return pcm, CONTENT_TYPES[fmt]

    return _encode_compressed(samples, sample_rate, fmt), CONTENT_TYPES[fmt]


def _encode_compressed(samples: np.ndarray, sample_rate: int, fmt: str) -> bytes:
    import av

    codec_map = {
        "mp3": ("mp3", "mp3", "s16p"),
        "opus": ("libopus", "ogg", "flt"),
        "aac": ("aac", "adts", "fltp"),
    }
    codec, container_fmt, sample_fmt = codec_map[fmt]

    buf = io.BytesIO()
    with av.open(buf, mode="w", format=container_fmt) as container:
        stream = container.add_stream(codec, rate=sample_rate)
        stream.layout = "mono"
        if hasattr(stream, "format"):
            try:
                stream.format = sample_fmt
            except Exception:
                pass

        layout = "mono"
        if sample_fmt.startswith("s16"):
            pcm16 = (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2")
            frame = av.AudioFrame.from_ndarray(pcm16.reshape(1, -1), format=sample_fmt, layout=layout)
        else:
            frame = av.AudioFrame.from_ndarray(samples.reshape(1, -1), format=sample_fmt, layout=layout)
        frame.sample_rate = sample_rate
        frame.pts = None

        for packet in stream.encode(frame):
            container.mux(packet)
        for packet in stream.encode(None):
            container.mux(packet)

    return buf.getvalue()

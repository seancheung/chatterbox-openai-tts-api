# Chatterbox OpenAI-TTS API

**English** · [中文](./README.zh.md)

An [OpenAI TTS](https://platform.openai.com/docs/api-reference/audio/createSpeech)-compatible HTTP service wrapping [Chatterbox](https://github.com/resemble-ai/chatterbox), with zero-shot voice cloning driven by files dropped into a mounted directory.

## Features

- **OpenAI TTS compatible** — `POST /v1/audio/speech` with the same request shape as the OpenAI SDK
- **Three model variants in one image** — `en` (Chatterbox 500M), `multilingual` (500M, 23 languages), `turbo` (350M, paralinguistic tags). Select at runtime via `CHATTERBOX_VARIANT`
- **Voice cloning** — drop a `xxx.wav` reference clip into a mounted directory; the filename is the voice id. Transcript not required
- **Built-in voice** — when no `voice` is provided, the model falls back to its built-in speaker (shipped with the weights)
- **Expressive controls** — per-request `exaggeration`, `cfg_weight`, `temperature`, `top_p`, `top_k`, `min_p`, `repetition_penalty`
- **2 images** — `cuda` (GPU) and CPU
- **Model weights downloaded at runtime** — HuggingFace cache is mounted for reuse
- **Multiple output formats** — `mp3`, `opus`, `aac`, `flac`, `wav`, `pcm`

## Available images

| Image | Device |
|---|---|
| `ghcr.io/seancheung/chatterbox-openai-tts-api:cuda-latest` | CUDA 12.4 |
| `ghcr.io/seancheung/chatterbox-openai-tts-api:latest`      | CPU |

Pick the variant at runtime with `-e CHATTERBOX_VARIANT=en|multilingual|turbo` (default `en`).

Images are built for `linux/amd64` only.

## Quick start

### 1. Prepare the voices directory

```
voices/
├── alice.wav     # reference audio, 16kHz+; turbo requires >5s
├── alice.txt     # (optional) UTF-8 free-form description — not used for inference
├── bob.wav
└── bob.txt
```

**Rules**: every `.wav` file is a voice; the stem (filename without extension) is the voice id. A matching `.txt` is optional — if present, its content is returned as the voice's `prompt_text` in the listing (Chatterbox does zero-shot cloning from audio alone, it does not need a transcript).

If the voices directory is empty, the built-in voice exposed as `"default"` is still available.

### 2. Run the container

GPU (recommended):

```bash
docker run --rm -p 8000:8000 --gpus all \
  -v $PWD/voices:/voices:ro \
  -v $PWD/cache:/root/.cache \
  -e CHATTERBOX_VARIANT=en \
  ghcr.io/seancheung/chatterbox-openai-tts-api:cuda-latest
```

CPU:

```bash
docker run --rm -p 8000:8000 \
  -v $PWD/voices:/voices:ro \
  -v $PWD/cache:/root/.cache \
  -e CHATTERBOX_VARIANT=en \
  ghcr.io/seancheung/chatterbox-openai-tts-api:latest
```

Model weights are pulled from HuggingFace on first start (≈1 GB for `turbo`, ≈2 GB for `en`/`multilingual`). Mounting `/root/.cache` persists them across container restarts.

> **GPU prerequisites**: NVIDIA driver + [nvidia-container-toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html) on Linux. On Windows use Docker Desktop + WSL2 + NVIDIA Windows driver (R470+); no host CUDA toolkit required.

### 3. docker-compose

See [`docker/docker-compose.example.yml`](./docker/docker-compose.example.yml).

## API usage

The service listens on port `8000` by default.

### GET `/v1/audio/voices`

List all usable voices.

```bash
curl -s http://localhost:8000/v1/audio/voices | jq
```

Response:

```json
{
  "object": "list",
  "data": [
    {
      "id": "alice",
      "preview_url": "http://localhost:8000/v1/audio/voices/preview?id=alice",
      "prompt_text": ""
    }
  ]
}
```

The built-in speaker is not listed; omit `voice` in `/v1/audio/speech` to use it.

### GET `/v1/audio/voices/preview?id={id}`

Returns the raw reference wav (`audio/wav`), suitable for a browser `<audio>` element.

### GET `/v1/audio/languages`

Returns the language codes supported by the active variant. `en` and `turbo` return `{"en": "English"}`; `multilingual` returns all 23 supported codes.

### POST `/v1/audio/speech`

OpenAI TTS-compatible endpoint.

```bash
curl -s http://localhost:8000/v1/audio/speech \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "chatterbox",
    "input": "Hello world, this is a test.",
    "voice": "alice",
    "response_format": "mp3",
    "speed": 1.0,
    "exaggeration": 0.5,
    "cfg_weight": 0.5
  }' \
  -o out.mp3
```

Request fields:

| Field | Type | Description |
|---|---|---|
| `model` | string | Accepted but ignored (for OpenAI SDK compatibility) |
| `input` | string | Text to synthesize, up to 8000 characters |
| `voice` | string? | Voice id — must match an entry from `/v1/audio/voices`. Omit entirely to fall back to the built-in voice |
| `response_format` | string | `mp3` (default) / `opus` / `aac` / `flac` / `wav` / `pcm` |
| `speed` | float | Playback speed, `0.25 - 4.0`, default `1.0` (post-hoc resampling; pitch shifts) |
| `language` | string | ISO-639 code — **required for the `multilingual` variant**; ignored otherwise |
| `exaggeration` | float | Emotion exaggeration, typically `0.0 - 1.0`; `en`/`multilingual` only |
| `cfg_weight` | float | Classifier-free guidance weight; `en`/`multilingual` only |
| `temperature` | float | LLM sampling temperature, default `0.8` |
| `top_p` | float | LLM top-p |
| `top_k` | int | LLM top-k; `turbo` only |
| `min_p` | float | LLM min-p; `en`/`multilingual` only |
| `repetition_penalty` | float | LLM repetition penalty |

Output audio is mono 24 kHz; `pcm` is raw s16le.

### Using the OpenAI Python SDK

```python
from openai import OpenAI

client = OpenAI(base_url="http://localhost:8000/v1", api_key="sk-noop")

with client.audio.speech.with_streaming_response.create(
    model="chatterbox",
    voice="alice",
    input="Hello world",
    response_format="mp3",
) as resp:
    resp.stream_to_file("out.mp3")
```

### GET `/healthz`

Returns variant, sample rate, device, and whether a built-in voice is available, for health checks.

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `CHATTERBOX_VARIANT` | `en` | `en` / `multilingual` / `turbo` — selects which Chatterbox class to load |
| `CHATTERBOX_VOICES_DIR` | `/voices` | Voices directory |
| `CHATTERBOX_CUDA_INDEX` | `0` | Selects `cuda:N` on the CUDA image (ignored on the CPU image) |
| `CHATTERBOX_TEMPERATURE` | `0.8` | LLM sampling temperature |
| `CHATTERBOX_TOP_P` | `1.0` | LLM top-p |
| `CHATTERBOX_TOP_K` | `1000` | LLM top-k (turbo only) |
| `CHATTERBOX_MIN_P` | `0.05` | LLM min-p (en/multilingual only) |
| `CHATTERBOX_REPETITION_PENALTY` | `1.2` | LLM repetition penalty |
| `CHATTERBOX_EXAGGERATION` | `0.5` | Emotion exaggeration (en/multilingual only) |
| `CHATTERBOX_CFG_WEIGHT` | `0.5` | Classifier-free guidance weight (en/multilingual only) |
| `CHATTERBOX_DEFAULT_LANGUAGE` | `en` | Default `language_id` for the multilingual variant |
| `HF_HOME` | `/root/.cache/huggingface` | HuggingFace cache root (mount `/root/.cache` to persist) |
| `HF_HUB_ENABLE_HF_TRANSFER` | `1` | Use `hf_transfer` for faster downloads |
| `MAX_INPUT_CHARS` | `8000` | Upper bound for the `input` field |
| `HOST` | `0.0.0.0` | |
| `PORT` | `8000` | |
| `LOG_LEVEL` | `info` | |

## Building images locally

Initialize the submodule first (the workflow does this automatically).

```bash
git submodule update --init --recursive

# CUDA image
docker buildx build -f docker/Dockerfile.cuda \
  -t chatterbox-openai-tts-api:cuda .

# CPU image
docker buildx build -f docker/Dockerfile.cpu \
  -t chatterbox-openai-tts-api:cpu .
```

## Caveats

- **Speed parameter** — Chatterbox has no native speed control. The float `speed` field is implemented via post-hoc resampling, which also shifts pitch. Keep `speed=1.0` for natural output.
- **Turbo reference length** — the `turbo` variant asserts that reference audio is longer than 5 seconds. Short clips return HTTP 422.
- **Paralinguistic tags** — `turbo` natively understands `[cough]`, `[laugh]`, `[chuckle]` and similar tags in the input text.
- **Multilingual language** — set `language` to a code from `/v1/audio/languages`; the default is `en`. Mismatching the reference clip's language can inherit its accent — set `cfg_weight=0` to mitigate.
- **Built-in voice** — the shipped weights include a built-in speaker in `conds.pt`. Omit `voice` in the request to use it; any non-null `voice` must match a file in the voices directory.
- **Concurrency** — a single Chatterbox instance is not thread-safe; the service serializes inference with an asyncio Lock. Scale out by running more containers behind a load balancer.
- **Long text** — requests whose `input` exceeds `MAX_INPUT_CHARS` (default 8000) return 413. Chatterbox caps generation at 1000 speech tokens (en/multilingual); very long prompts may be truncated.
- **PerTh watermark** — every generated clip carries Resemble AI's neural watermark. See [resemble-ai/Perth](https://github.com/resemble-ai/perth).
- **amd64 only** — pre-built images target `linux/amd64`. ARM users can build the CPU image locally.
- **First-start latency** — the initial container start downloads the selected variant's weights to `/root/.cache/huggingface` before the service becomes ready. Subsequent starts reuse the cache.

## Project layout

```
.
├── chatterbox/                      # read-only submodule, never modified
├── app/                             # FastAPI application
│   ├── server.py
│   ├── engine.py                    # variant dispatch + inference
│   ├── voices.py                    # voices directory scanner
│   ├── audio.py                     # multi-format encoder + speed resampling
│   ├── config.py
│   └── schemas.py
├── docker/
│   ├── Dockerfile.cuda
│   ├── Dockerfile.cpu
│   ├── requirements.chatterbox.txt  # Chatterbox runtime deps (no gradio)
│   ├── requirements.api.txt
│   ├── entrypoint.sh
│   └── docker-compose.example.yml
├── .github/workflows/
│   └── build-images.yml             # cuda + cpu matrix build
└── README.md
```

## Acknowledgements

Built on top of [resemble-ai/chatterbox](https://github.com/resemble-ai/chatterbox) (MIT).

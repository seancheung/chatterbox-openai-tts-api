# Chatterbox OpenAI-TTS API

[English](./README.md) · **中文**

一个 [OpenAI TTS](https://platform.openai.com/docs/api-reference/audio/createSpeech) 兼容的 HTTP 服务，对 [Chatterbox](https://github.com/resemble-ai/chatterbox) 进行封装，支持从挂载目录零样本克隆音色。

## 特性

- **OpenAI TTS 兼容**：`POST /v1/audio/speech`，请求体格式与 OpenAI SDK 一致
- **一张镜像三个模型**：`en`（Chatterbox 500M）、`multilingual`（500M，23 种语言）、`turbo`（350M，支持副语言标签），运行时通过 `CHATTERBOX_VARIANT` 选择
- **音色克隆**：挂载 `voices/` 目录下的 `xxx.wav` 参考片段，文件名即音色 id，无需转写文本
- **内置音色**：未指定 `voice` 时自动使用模型自带的默认说话人（权重中自带）
- **表现力参数**：每次请求可覆盖 `exaggeration`、`cfg_weight`、`temperature`、`top_p`、`top_k`、`min_p`、`repetition_penalty`
- **2 个镜像**：`cuda`（GPU）和 CPU
- **运行时下载模型权重**：不打包进镜像；HuggingFace 缓存挂载复用
- **多种输出格式**：`mp3`、`opus`、`aac`、`flac`、`wav`、`pcm`

## 可用镜像

| 镜像 | 设备 |
|---|---|
| `ghcr.io/seancheung/chatterbox-openai-tts-api:cuda-latest` | CUDA 12.4 |
| `ghcr.io/seancheung/chatterbox-openai-tts-api:latest`      | CPU |

运行时用 `-e CHATTERBOX_VARIANT=en|multilingual|turbo` 选择变体（默认 `en`）。

镜像仅构建 `linux/amd64`。

## 快速开始

### 1. 准备音色目录

```
voices/
├── alice.wav     # 参考音频，16kHz 以上；turbo 要求 >5s
├── alice.txt     # 可选，UTF-8 自由描述文本，不会用于推理
├── bob.wav
└── bob.txt
```

**规则**：每个 `.wav` 都是一个音色，文件名（不含后缀）即音色 id；同名的 `.txt` 可选，若存在则其内容作为 `/v1/audio/voices` 列表中的 `prompt_text` 展示（Chatterbox 是纯音频零样本克隆，不需要转写）。

若音色目录为空，仍可通过 `"default"` 使用模型内置的说话人。

### 2. 运行容器

GPU 版本（推荐）：

```bash
docker run --rm -p 8000:8000 --gpus all \
  -v $PWD/voices:/voices:ro \
  -v $PWD/cache:/root/.cache \
  -e CHATTERBOX_VARIANT=en \
  ghcr.io/seancheung/chatterbox-openai-tts-api:cuda-latest
```

CPU 版本：

```bash
docker run --rm -p 8000:8000 \
  -v $PWD/voices:/voices:ro \
  -v $PWD/cache:/root/.cache \
  -e CHATTERBOX_VARIANT=en \
  ghcr.io/seancheung/chatterbox-openai-tts-api:latest
```

模型权重会在首次启动时从 HuggingFace 拉取（`turbo` 约 1 GB，`en`/`multilingual` 约 2 GB）。把宿主目录挂到 `/root/.cache` 即可在容器重启间复用。

> **GPU 要求**：宿主机需安装 NVIDIA 驱动与 [nvidia-container-toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html)。Windows 需 Docker Desktop + WSL2 + NVIDIA Windows 驱动。

### 3. docker-compose

参考 [`docker/docker-compose.example.yml`](./docker/docker-compose.example.yml)。

## API 用法

服务默认监听 `8000` 端口。

### GET `/v1/audio/voices`

列出所有可用音色。

```bash
curl -s http://localhost:8000/v1/audio/voices | jq
```

返回：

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

列表不包含内置说话人；调用 `/v1/audio/speech` 时省略 `voice` 即可使用。

### GET `/v1/audio/voices/preview?id={id}`

返回参考音频本体（`audio/wav`），可用于浏览器 `<audio>` 试听。

### GET `/v1/audio/languages`

返回当前变体支持的语言代码。`en` 和 `turbo` 返回 `{"en": "English"}`；`multilingual` 返回全部 23 个语言代码。

### POST `/v1/audio/speech`

OpenAI TTS 兼容接口。

```bash
curl -s http://localhost:8000/v1/audio/speech \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "chatterbox",
    "input": "你好世界，这是一段测试语音。",
    "voice": "alice",
    "response_format": "mp3",
    "speed": 1.0,
    "exaggeration": 0.5,
    "cfg_weight": 0.5
  }' \
  -o out.mp3
```

请求字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `model` | string | 接受但忽略（为了与 OpenAI SDK 兼容） |
| `input` | string | 要合成的文本，最长 8000 字符 |
| `voice` | string? | 音色 id，必须匹配 `/v1/audio/voices` 中的某一项。完全省略则使用内置说话人 |
| `response_format` | string | `mp3`（默认） / `opus` / `aac` / `flac` / `wav` / `pcm` |
| `speed` | float | 语速，范围 `0.25 - 4.0`，默认 `1.0`（事后重采样实现，会改变音高） |
| `language` | string | ISO-639 语言代码——**`multilingual` 变体必填**，其他变体忽略 |
| `exaggeration` | float | 情感夸张程度，常用 `0.0 - 1.0`；仅 `en`/`multilingual` 支持 |
| `cfg_weight` | float | classifier-free guidance 权重；仅 `en`/`multilingual` 支持 |
| `temperature` | float | LLM 采样温度，默认 `0.8` |
| `top_p` | float | LLM top-p |
| `top_k` | int | LLM top-k；仅 `turbo` 支持 |
| `min_p` | float | LLM min-p；仅 `en`/`multilingual` 支持 |
| `repetition_penalty` | float | LLM 重复惩罚 |

输出音频为单声道 24 kHz；`pcm` 为裸的 s16le 数据。

### 使用 OpenAI Python SDK

```python
from openai import OpenAI

client = OpenAI(base_url="http://localhost:8000/v1", api_key="sk-noop")

with client.audio.speech.with_streaming_response.create(
    model="chatterbox",
    voice="alice",
    input="你好世界",
    response_format="mp3",
) as resp:
    resp.stream_to_file("out.mp3")
```

### GET `/healthz`

返回变体、采样率、设备与是否提供内置音色，用于健康检查。

## 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `CHATTERBOX_VARIANT` | `en` | `en` / `multilingual` / `turbo`，选择加载哪一类 Chatterbox 模型 |
| `CHATTERBOX_VOICES_DIR` | `/voices` | 音色目录 |
| `CHATTERBOX_CUDA_INDEX` | `0` | CUDA 镜像下选择 `cuda:N`；CPU 镜像忽略 |
| `CHATTERBOX_TEMPERATURE` | `0.8` | LLM 采样温度 |
| `CHATTERBOX_TOP_P` | `1.0` | LLM top-p |
| `CHATTERBOX_TOP_K` | `1000` | LLM top-k（仅 turbo） |
| `CHATTERBOX_MIN_P` | `0.05` | LLM min-p（仅 en/multilingual） |
| `CHATTERBOX_REPETITION_PENALTY` | `1.2` | LLM 重复惩罚 |
| `CHATTERBOX_EXAGGERATION` | `0.5` | 情感夸张程度（仅 en/multilingual） |
| `CHATTERBOX_CFG_WEIGHT` | `0.5` | classifier-free guidance 权重（仅 en/multilingual） |
| `CHATTERBOX_DEFAULT_LANGUAGE` | `en` | multilingual 变体的默认 `language_id` |
| `HF_HOME` | `/root/.cache/huggingface` | HuggingFace 缓存根路径（挂载 `/root/.cache` 即可持久化） |
| `HF_HUB_ENABLE_HF_TRANSFER` | `1` | 启用 `hf_transfer` 加速下载 |
| `MAX_INPUT_CHARS` | `8000` | `input` 字段上限 |
| `HOST` | `0.0.0.0` | |
| `PORT` | `8000` | |
| `LOG_LEVEL` | `info` | |

## 本地构建镜像

构建前需先初始化 submodule（workflow 已处理）。

```bash
git submodule update --init --recursive

# CUDA 镜像
docker buildx build -f docker/Dockerfile.cuda \
  -t chatterbox-openai-tts-api:cuda .

# CPU 镜像
docker buildx build -f docker/Dockerfile.cpu \
  -t chatterbox-openai-tts-api:cpu .
```

## 局限 / 注意事项

- **speed 参数**：Chatterbox 不原生支持语速控制。浮点 `speed` 通过事后重采样实现，会同步改变音高，希望自然音色请保持 `speed=1.0`。
- **turbo 参考时长**：`turbo` 变体会断言参考音频时长大于 5 秒，短片段会返回 HTTP 422。
- **副语言标签**：`turbo` 原生识别 `[cough]`、`[laugh]`、`[chuckle]` 等标签，直接写在 `input` 里即可。
- **多语言**：`multilingual` 变体请求时需指定 `language`，代码从 `/v1/audio/languages` 读取，默认 `en`。参考音频语种和目标语种不一致时，可能会继承参考音频的口音；可设 `cfg_weight=0` 缓解。
- **内置音色**：模型权重附带 `conds.pt`，请求中省略 `voice` 即使用该说话人；一旦传入非空 `voice`，必须能在音色目录中找到对应文件。
- **并发**：Chatterbox 单实例非线程安全，服务内部用 asyncio Lock 串行化。并发请求依赖横向扩容（多容器 + 负载均衡）。
- **长文本**：超过 `MAX_INPUT_CHARS`（默认 8000）返回 413。Chatterbox 内部将生成上限截至 1000 个语音 token（en/multilingual），过长输入可能被截断。
- **PerTh 水印**：所有生成音频均带有 Resemble AI 的神经水印，见 [resemble-ai/Perth](https://github.com/resemble-ai/perth)。
- **仅 amd64**：预构建镜像只覆盖 `linux/amd64`，ARM 用户可本地构建 CPU 镜像。
- **首启延迟**：第一次容器启动会把所选变体的权重下载到 `/root/.cache/huggingface`，期间服务尚未就绪；后续启动从缓存复用。

## 目录结构

```
.
├── chatterbox/                      # 只读 submodule，不修改
├── app/                             # FastAPI 应用
│   ├── server.py
│   ├── engine.py                    # 变体分发 + 推理
│   ├── voices.py                    # 音色扫描
│   ├── audio.py                     # 多格式编码 + 语速重采样
│   ├── config.py
│   └── schemas.py
├── docker/
│   ├── Dockerfile.cuda
│   ├── Dockerfile.cpu
│   ├── requirements.chatterbox.txt  # Chatterbox 运行时依赖（不含 gradio）
│   ├── requirements.api.txt
│   ├── entrypoint.sh
│   └── docker-compose.example.yml
├── .github/workflows/
│   └── build-images.yml             # cuda + cpu 矩阵构建
└── README.md
```

## 致谢

基于 [resemble-ai/chatterbox](https://github.com/resemble-ai/chatterbox)（MIT）。

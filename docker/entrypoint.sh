#!/usr/bin/env bash
set -euo pipefail

: "${CHATTERBOX_VARIANT:=en}"
: "${CHATTERBOX_VOICES_DIR:=/voices}"
: "${HOST:=0.0.0.0}"
: "${PORT:=8000}"
: "${LOG_LEVEL:=info}"

# Consolidate model caches under /root/.cache so a single mount persists
# HuggingFace downloads (Chatterbox weights) across restarts.
: "${HF_HOME:=/root/.cache/huggingface}"
: "${HF_HUB_ENABLE_HF_TRANSFER:=1}"
: "${XDG_CACHE_HOME:=/root/.cache}"

export CHATTERBOX_VARIANT CHATTERBOX_VOICES_DIR HOST PORT LOG_LEVEL
export HF_HOME HF_HUB_ENABLE_HF_TRANSFER XDG_CACHE_HOME

if [ "$#" -eq 0 ]; then
  exec uvicorn app.server:app --host "$HOST" --port "$PORT" --log-level "$LOG_LEVEL"
fi
exec "$@"

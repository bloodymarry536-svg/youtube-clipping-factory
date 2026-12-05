#!/usr/bin/env bash
# Start the existing local writer for an upload-disabled autonomous creator run.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
: "${CREATOR_LLAMA_SERVER:?Set to the installed llama-server executable}"
: "${CREATOR_MODEL_FILE:?Set to the local GGUF model file}"
: "${NICHE_LOCAL_CREATOR_MODEL:?Set to the GGUF model alias}"
: "${WHISPER_MODEL_PATH:?Set to the local Whisper model directory}"
export NICHE_LOCAL_CREATOR_PORT="${NICHE_LOCAL_CREATOR_PORT:-3099}"
export WHISPER_MODEL_PATH NICHE_LOCAL_CREATOR_MODEL
export YOUTUBE_UPLOAD_ENABLED=false YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED=false
export FREE_TIER_APIS_ENABLED=false
python_bin="${CREATOR_PYTHON:-python3}"
[[ -x "$CREATOR_LLAMA_SERVER" && -s "$CREATOR_MODEL_FILE" ]]
for file in model.bin config.json tokenizer.json; do
  test -s "$WHISPER_MODEL_PATH/$file"
done
for command in ffmpeg ffprobe tesseract curl timeout; do
  command -v "$command" >/dev/null
done
"$python_bin" -c 'from faster_whisper import WhisperModel; from app.niche.autonomous_creator import run_autonomous'
port="$NICHE_LOCAL_CREATOR_PORT"
"$python_bin" -c 'import socket, sys; port = int(sys.argv[1]); assert 1024 <= port <= 65535; socket.socket().bind(("127.0.0.1", port))' "$port"

"$CREATOR_LLAMA_SERVER" -m "$CREATOR_MODEL_FILE" --alias "$NICHE_LOCAL_CREATOR_MODEL" \
  --host 127.0.0.1 --port "$port" --threads "${CREATOR_THREADS:-2}" --ctx-size 4096 --parallel 1 &
writer_pid=$!
trap 'kill "$writer_pid" 2>/dev/null || true; wait "$writer_pid" 2>/dev/null || true' EXIT
for ((attempt=0; attempt<30; attempt++)); do
  kill -0 "$writer_pid"
  if curl --noproxy '*' --max-time 2 -fsS "http://127.0.0.1:$port/v1/models" 2>/dev/null |
    "$python_bin" -c 'import json, sys; assert sys.argv[1] in {row["id"] for row in json.load(sys.stdin)["data"]}' "$NICHE_LOCAL_CREATOR_MODEL" 2>/dev/null; then
    if [[ "${1:-}" == "--check-runtime" ]]; then
      printf 'Local writer and creator dependencies are ready.\n'
      exit 0
    fi
    timeout --kill-after=30s "${CREATOR_RUN_TIMEOUT:-30m}" \
      "$python_bin" -m app.niche.run --autonomous-gta "$@"
    exit
  fi
  sleep 2
done
printf 'Local writer failed startup or served the wrong model alias.\n' >&2
exit 1

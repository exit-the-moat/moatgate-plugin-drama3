#!/bin/bash
set -euo pipefail

# Container-aware HTTP TTS launcher for Drama 3 (Fish Audio on Tenstorrent Blackhole).
# Works inside the Moatgate TT container (skips nested podman & locks) and on bare-metal host.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IN_CONTAINER=0
if [[ -f /run/.containerenv || -f /.dockerenv ]]; then
  IN_CONTAINER=1
fi

CARDS="${MOATGATE_CARDS:-${TT_VISIBLE_DEVICES:-0}}"
PORT="${MOATGATE_BACKEND_PORT:-8094}"
IFS=',' read -r -a CARD_ARR <<< "$CARDS"
CARD="${CARD_ARR[0]// /}"

PY_BIN=""
for cand in \
  "${DRAMA3_PYTHON:-}" \
  "/home/container_app_user/tt-metal/python_env/bin/python3" \
  "/opt/venv/bin/python3" \
  "/opt/moatgate/venv/bin/python3" \
  "$(command -v python3 || true)"; do
  if [[ -n "$cand" && -x "$cand" ]]; then
    PY_BIN="$cand"
    break
  fi
done
if [[ -z "$PY_BIN" ]]; then
  echo "No Python interpreter found for drama3" >&2
  exit 3
fi

CHILD_PID=""
CLEANED=0
cleanup() {
  if [[ "$CLEANED" -eq 1 ]]; then return; fi
  CLEANED=1
  trap - TERM INT EXIT
  if [[ -n "$CHILD_PID" ]] && kill -0 "$CHILD_PID" 2>/dev/null; then
    kill -TERM "$CHILD_PID" 2>/dev/null || true
    wait "$CHILD_PID" 2>/dev/null || true
  fi
  echo "MOATGATE_CLOSED"
}
trap cleanup TERM INT EXIT

export DRAMA3_IN_CONTAINER="$IN_CONTAINER"
export DRAMA3_CARD="$CARD"
export TT_VISIBLE_DEVICES="$CARD"
export SERVE_HOST="127.0.0.1"
export SERVE_PORT="$PORT"
export DRAMA3_WORK_DIR="${DRAMA3_WORK_DIR:-/mnt/nvme/drama3_work}"

"$PY_BIN" -u "${SCRIPT_DIR}/adapter/tts_server.py" &
CHILD_PID=$!
wait "$CHILD_PID"
CHILD_PID=""

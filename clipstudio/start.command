#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
PY=$(command -v python3.13 || command -v python3) || { echo "ติดตั้ง Python ก่อน: brew install python@3.13"; exit 1; }
command -v ffmpeg >/dev/null || { echo "ติดตั้ง ffmpeg ก่อน: brew install ffmpeg"; exit 1; }
if [ ! -f .venv/ok2 ]; then
  "$PY" -m venv .venv && .venv/bin/python -m pip install -r requirements.txt && touch .venv/ok2 || exit 1
fi
(for i in $(seq 60); do curl -s -o /dev/null localhost:8765 && break; sleep 1; done; open http://localhost:8765 2>/dev/null || xdg-open http://localhost:8765 2>/dev/null) &
.venv/bin/python server.py

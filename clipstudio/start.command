#!/bin/bash
cd "$(dirname "$0")" || exit 1
command -v ffmpeg >/dev/null || { echo "ติดตั้ง ffmpeg ก่อน: brew install ffmpeg"; exit 1; }
if [ ! -f .venv/ok2 ]; then
  python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt && touch .venv/ok2 || exit 1
fi
(sleep 1; open http://localhost:8765 2>/dev/null || xdg-open http://localhost:8765 2>/dev/null) &
.venv/bin/python server.py

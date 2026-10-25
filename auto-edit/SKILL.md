---
name: talk-to-edit
description: Turn a raw talking-head video into an edited vertical short: auto-cut silences, punch-in zooms, kinetic Thai captions, before/after layout, whoosh SFX on cuts and ducked background music.
---

# Talk-to-edit

1. Get the raw clip (`raw.mp4`) and word timings (`words.json`: `[{"w","s","e"}]`, seconds in the raw clip).
   Words come from any transcriber (Whisper, Gemini, a hand-made SRT converted to JSON).
2. Run: `python3 autoedit.py raw.mp4 out.mp4 --words words.json`
   - `--silence-db -35` and `--min-silence 0.45` tune how aggressively pauses are cut.
3. Check frames with `ffmpeg -ss T -i out.mp4 -frames:v 1 f.png`, then adjust the constants at the top of `autoedit.py`
   (canvas size, caption position, zoom amount, colours).

Output is 1080x1920: raw preview on top ("ยังไม่ตัด"), edited 16:9 in the centre ("ตัดแล้ว"),
word-by-word pop captions below. Needs ffmpeg with libass and `fonts/Sarabun-Bold.ttf` for Thai.

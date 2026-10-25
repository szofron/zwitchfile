#!/usr/bin/env python3
"""Make a synthetic 'raw talking clip' (tone bursts + pauses) and a matching words.json for testing."""
import json, subprocess
from pathlib import Path
out = Path(__file__).parent / "sample"
out.mkdir(exist_ok=True)
words_text = "โอเค Claude ช่วยตัดคลิปนี้ให้ผม ตัดช่วงเงียบ ใส่ซูม ใส่ตัวอักษร เสียงเอฟเฟกต์ และเพลง".split(" ")
words, t, phrases = [], 0.8, [2, 2, 2, 2, 2]
timeline = []
i = 0
for n, k in enumerate([3, 2, 3, 2, 2, 1]):
    for _ in range(k):
        if i >= len(words_text): break
        d = 0.42
        words.append({"w": words_text[i], "s": round(t, 2), "e": round(t + d, 2)}); timeline.append((t, t + d)); t += d + 0.06; i += 1
    t += 1.3  # long pause to be cut
total = t + 0.5
expr = "+".join(f"between(t,{s:.2f},{e:.2f})" for s, e in timeline)
subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"testsrc2=s=1280x720:r=30:d={total:.2f}",
                "-f", "lavfi", "-i", f"aevalsrc='0.5*sin(2*PI*(180+60*sin(2*PI*3*t))*t)*({expr})':s=44100:d={total:.2f}",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out / "raw.mp4")],
               check=True, stderr=subprocess.DEVNULL)
(out / "words.json").write_text(json.dumps(words, ensure_ascii=False, indent=1), encoding="utf-8")
print("ok", total)

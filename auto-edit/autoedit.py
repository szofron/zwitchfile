#!/usr/bin/env python3
"""Talk-to-edit concept: raw talking video -> auto-cut, zooms, kinetic Thai captions,
before/after split layout, SFX on cuts and ducked background music.

usage: autoedit.py INPUT.mp4 OUT.mp4 [--words words.json] [--silence-db -35] [--min-silence 0.45]
words.json: [{"w": "คำ", "s": 1.20, "e": 1.55}, ...]  (seconds in the RAW clip)
"""
import argparse, json, re, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).parent
W, H = 1080, 1920


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-2500:])


def probe_duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "default=nw=1:nk=1", str(path)])
    return float(out)


def detect_keep_segments(path, db, min_sil, pad=0.08):
    dur = probe_duration(path)
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af",
                        f"silencedetect=noise={db}dB:d={min_sil}", "-f", "null", "-"],
                       capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", p.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", p.stderr)]
    segs, cur = [], 0.0
    for i, s in enumerate(starts):
        if s - cur > 0.15:
            segs.append((max(0, cur - pad), min(dur, s + pad)))
        cur = ends[i] if i < len(ends) else dur
    if dur - cur > 0.15:
        segs.append((max(0, cur - pad), dur))
    return segs or [(0, dur)], dur


def remap(t, segs):
    """raw time -> edited time, or None if t falls in a removed gap."""
    off = 0.0
    for s, e in segs:
        if s <= t <= e:
            return off + (t - s)
        off += e - s
    return None


def ass_time(t):
    h, m = int(t // 3600), int(t % 3600 // 60)
    return f"{h}:{m:02d}:{t % 60:05.2f}"


def build_ass(words, segs, path):
    """Pop-in word captions: scale 60%->110%->100% with a colour accent on every 3rd word."""
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Word,Sarabun,120,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,8,3,2,40,40,330,1
Style: Tag,Sarabun,48,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,2,0,1,0,0,5,0,0,0,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    lines = []
    for i, w in enumerate(words):
        s, e = remap(w["s"], segs), remap(w["e"], segs)
        if s is None:
            continue
        e = e if e is not None else s + 0.4
        e = max(e, s + 0.28)
        col = "&H0000D7FF&" if i % 3 == 2 else "&HFFFFFF&"  # amber accent (BGR)
        fx = (r"{\an2\pos(540,1500)\fscx60\fscy60\alpha&HFF&\1c" + col +
              r"\t(0,90,\fscx112\fscy112\alpha&H00&)\t(90,180,\fscx100\fscy100)}")
        lines.append(f"Dialogue: 1,{ass_time(s)},{ass_time(e)},Word,,0,0,0,,{fx}{w['w']}")
    path.write_text(hdr + "\n".join(lines) + "\n", encoding="utf-8")


def synth_audio(total, cut_times, voice_wav, out_wav):
    """whoosh at every cut + simple pulsing synth bed, ducked under the voice."""
    inputs = ["-i", str(voice_wav),
              "-f", "lavfi", "-t", f"{total:.2f}",
              "-i", "aevalsrc='0.20*sin(2*PI*110*t)*(0.6+0.4*sin(2*PI*2*t))+0.14*sin(2*PI*220*t*(1+0.01*floor(t*2)))+0.10*sin(2*PI*329.6*t)*gt(sin(2*PI*4*t)\\,0)':s=44100"]
    fc = ["[0:a]asplit=2[v][sc]",
          "[1:a]volume=0.55[bgm]",
          "[bgm][sc]sidechaincompress=threshold=0.04:ratio=8:attack=20:release=300[duck]"]
    mix = ["[v]", "[duck]"]
    for i, t in enumerate(cut_times):
        idx = 2 + i
        inputs += ["-f", "lavfi", "-t", "0.35", "-i", "anoisesrc=d=0.35:c=white:r=44100"]
        fc.append(f"[{idx}:a]highpass=f=800,lowpass=f=6000,afade=t=in:d=0.12,afade=t=out:st=0.12:d=0.23,"
                  f"volume=0.45,adelay={int(max(t - 0.15, 0) * 1000)}|{int(max(t - 0.15, 0) * 1000)}[sx{i}]")
        mix.append(f"[sx{i}]")
    fc.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0,alimiter=limit=0.95[a]")
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "[a]", str(out_wav)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--words"); ap.add_argument("--silence-db", default="-35")
    ap.add_argument("--min-silence", type=float, default=0.45)
    a = ap.parse_args()

    segs, raw_dur = detect_keep_segments(a.inp, a.silence_db, a.min_silence)
    edited = sum(e - s for s, e in segs)
    print(f"raw {raw_dur:.1f}s -> edited {edited:.1f}s, {len(segs)} segments", file=sys.stderr)

    tmp = Path(tempfile.mkdtemp())
    # 1) cut + alternate punch-in zoom per segment, produce 16:9 edited video + voice track
    parts, labels, alabels = [], [], []
    for i, (s, e) in enumerate(segs):
        z = 1.0 if i % 2 == 0 else 1.14
        parts.append(f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS,scale=1280:720:force_original_aspect_ratio=increase,"
                     f"crop=1280/{z}:720/{z},scale=960:540,setsar=1[v{i}]")
        parts.append(f"[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS[a{i}]")
        labels.append(f"[v{i}]"); alabels.append(f"[a{i}]")
    n = len(segs)
    parts.append("".join(labels) + f"concat=n={n}:v=1:a=0[edit]")
    parts.append("".join(alabels) + f"concat=n={n}:v=0:a=1[voice]")
    # 2) 9:16 canvas: raw preview on top (before), edited in centre (after)
    parts.append(f"color=c=0x0b1020:s={W}x{H}:d={edited:.2f}[bg]")
    parts.append(f"[0:v]trim=0:{raw_dur:.3f},setpts=PTS-STARTPTS,scale=420:236,tpad=stop_mode=clone:stop_duration=60,"
                 f"trim=0:{edited:.2f}[raw]")
    parts.append("[bg][raw]overlay=60:300[b1]")
    parts.append("[b1][edit]overlay=60:640[b2]")
    ass = tmp / "cap.ass"
    words = json.loads(Path(a.words).read_text(encoding="utf-8")) if a.words else []
    build_ass(words, segs, ass)
    fonts = str(HERE / "fonts")
    tags = (f"drawtext=fontfile={HERE}/fonts/Sarabun-Bold.ttf:text='ยังไม่ตัด':fontsize=40:fontcolor=white@0.8:x=60:y=250,"
            f"drawtext=fontfile={HERE}/fonts/Sarabun-Bold.ttf:text='ตัดแล้ว':fontsize=52:fontcolor=0xffd700:x=60:y=575")
    parts.append(f"[b2]{tags},ass={ass}:fontsdir={fonts}[outv]")
    voice = tmp / "voice.wav"
    audio_parts = [x for x in parts if "atrim" in x or "concat=n=" in x and "v=0:a=1" in x]
    run(["ffmpeg", "-y", "-i", a.inp, "-filter_complex", ";".join(audio_parts), "-map", "[voice]", str(voice)])
    cuts, off = [], 0.0
    for s, e in segs[:-1]:
        off += e - s; cuts.append(off)
    mixed = tmp / "mix.wav"
    synth_audio(edited, cuts, voice, mixed)
    video_parts = [x for x in parts if x not in audio_parts]
    run(["ffmpeg", "-y", "-i", a.inp, "-i", str(mixed), "-filter_complex", ";".join(video_parts),
         "-map", "[outv]", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", a.out])
    print(f"wrote {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()

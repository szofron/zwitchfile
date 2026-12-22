"""เอนจินตัดคลิปในเครื่อง ตามขั้นตอนของสกิล misterzxn-story-motion (สไตล์ B/D)
ตัดเงียบ -> ถอดเสียง -> เลือกประโยค -> ซูม + เสียงเอฟเฟกต์ + รูปแทรก -> ซับ"""
import difflib, json, os, re, subprocess as sp, sys
from pathlib import Path

os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
BEATS = ROOT / "engine" / "scripts" / "beats.py"
SIZES = {"9:16": (1080, 1920), "1:1": (1080, 1080), "16:9": (1920, 1080)}
SFX_DB = {"soft": -6, "normal": 0, "loud": 3}
FILLER = re.compile(r"^(?:เอ่อ+|อ่า+|อืม+|หนึ่ง|สอง|สาม|[123]|\s|[.,])+$")
# ชื่อฟอนต์, ขนาด(จอกว้าง 1080), สีคำเน้น (BGR), ขอบ, กล่องพื้น, ตำแหน่ง (สัดส่วนจากขอบล่าง)
SUBS = {
    "mitr": dict(th="Mitr เน้นเหลือง", font="Mitr Medium", size=76, hi="3FD2FF", border=1, outline=4.5, pos=.17),
    "kanit": dict(th="Kanit หนา เน้นแดง", font="Kanit ExtraBold", size=86, hi="3B3BFF", border=1, outline=6, pos=.24),
    "box": dict(th="Prompt กล่องดำ", font="Prompt SemiBold", size=66, hi="3FD2FF", border=3, outline=12, pos=.15),
    "clean": dict(th="Sarabun เรียบ", font="Sarabun SemiBold", size=74, hi="B4F07A", border=1, outline=3, pos=.13),
}


class Fail(Exception):
    """ข้อผิดพลาดที่แสดงให้ผู้ใช้อ่านได้"""


def run(cmd, **k):
    r = sp.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace",
               cwd=ROOT, env={**os.environ, "PYTHONIOENCODING": "utf-8"}, **k)
    if r.returncode:
        raise Fail((r.stderr or r.stdout).strip()[-600:] or f"คำสั่ง {cmd[0]} ไม่สำเร็จ")
    return r


ff = lambda *a: run(["ffmpeg", "-v", "error", "-y", *a])


def probe(p):
    d = json.loads(run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration", "-of", "json", p]).stdout)
    kinds = {s["codec_type"] for s in d["streams"]}
    if not {"video", "audio"} <= kinds:
        raise Fail(f"{Path(p).name}: ต้องเป็นวิดีโอที่มีเสียงพูด")
    return float(d["format"]["duration"])


def speech(wav, total, db, gap):
    """ช่วงที่มีเสียงพูด = ส่วนกลับของช่วงเงียบ"""
    log = run(["ffmpeg", "-hide_banner", "-i", wav, "-af", f"silencedetect=noise={db}dB:d={gap}", "-f", "null", "-"]).stderr
    out, at = [], 0.0
    for m in re.finditer(r"silence_(start|end): (-?[\d.]+)", log):
        t = max(float(m[2]), 0)
        if m[1] == "end": at = t
        elif at is not None:
            if t - at > .15: out.append((at, t))
            at = None
    if at is not None and total - at > .15: out.append((at, total))
    return out


_model = None


def whisper(device="auto"):
    global _model
    if _model is None or device == "cpu":
        from faster_whisper import WhisperModel
        _model = WhisperModel(os.environ.get("CLIP_WHISPER", "large-v3-turbo"), device=device, compute_type="int8")
    return _model


def windows(ranges, limit=25, gap=1.2):
    """รวมช่วงพูดที่เว้นสั้นๆ ให้ถอดพร้อมกัน (เร็วขึ้นมาก) ไม่เกิน limit วิ เพราะไฟล์ยาวทำให้ Whisper หลอน
    ช่วงที่เว้นยาวมักเป็นเทคใหม่ ให้ถอดแยก"""
    out = []
    for r in ranges:
        if out and r[1] - out[-1][0][0] <= limit and r[0] - out[-1][-1][1] <= gap: out[-1].append(r)
        else: out.append([r])
    return out


def split_words(words, rs):
    """แยกคำของหนึ่งประโยคตามช่วงพูด เพื่อไม่ให้มีช่วงเงียบค้างกลางชิ้น"""
    out, last = [], None
    for w in words:
        m = (w["s"] + w["e"]) / 2
        k = min(range(len(rs)), key=lambda i: max(rs[i][0] - m, m - rs[i][1], 0))
        if last is not None: k = max(k, last)
        a, b = rs[k]; s = min(max(w["s"], a), b); e = min(max(w["e"], s), b)
        if k != last: out.append([])
        out[-1].append(dict(w=w["w"], s=round(s, 3), e=round(e, 3))); last = k
    return out


def transcribe(wav, ranges, step):
    import wave
    import numpy as np
    whisper(); out = []; wins = windows(ranges)
    with wave.open(str(wav)) as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768

    def hear(a, b):
        segs, _ = _model.transcribe(pcm[int(a * 16000):int(b * 16000)], language="th", word_timestamps=True, condition_on_previous_text=False)
        return list(segs)
    for i, rs in enumerate(wins):
        step(i / len(wins)); a0, b0 = max(rs[0][0] - .1, 0), rs[-1][1] + .1
        try: segs = hear(a0, b0)
        except RuntimeError:  # มีการ์ดจอแต่ไม่มีไลบรารี CUDA
            whisper("cpu"); segs = hear(a0, b0)
        for s in segs:
            for ws in split_words([dict(w=x.word, s=a0 + x.start, e=a0 + x.end) for x in s.words or []], rs):
                text = "".join(x["w"] for x in ws).strip()
                if text and ws[-1]["e"] - ws[0]["s"] > .1: out.append(dict(s=ws[0]["s"], e=ws[-1]["e"], text=text, words=ws))
    return out


def mark(segs):
    """ติดป้ายตัด: คำนับ/คำฟุ่มเฟือย และเทคซ้ำ (เก็บเทคหลังสุด)"""
    for i, g in enumerate(segs):
        g.update(keep=True, why="")
        if g["text"] and FILLER.match(g["text"]): g.update(keep=False, why="คำนับ/คำฟุ่มเฟือย")
        elif len(g["text"]) >= 8 and any(difflib.SequenceMatcher(None, g["text"], h["text"]).ratio() > .78 for h in segs[i + 1:i + 4]):
            g.update(keep=False, why="เทคซ้ำ ใช้เทคหลัง")
    return segs


def group(segs, limit):
    """แบ่งเป็นคลิปสั้น ไม่เกิน limit วินาที เปลี่ยนคลิปที่ช่วงเงียบเท่านั้น"""
    n, used = 1, 0.0
    for g in segs:
        g["clip"] = n
        if not g["keep"]: continue
        L = g["e"] - g["s"] + .3
        if used and used + L > limit: n, used = n + 1, 0.0
        g["clip"] = n; used += L
    return segs


def analyze(proj, opt, step):
    d = DATA / proj["id"]; segs = []; note = ""
    n = len(proj["sources"])
    for i, src in enumerate(proj["sources"]):
        base = i / n; step(base, f"ฟังเสียงไฟล์ {i+1}/{n}")
        f = d / src["file"]; src["dur"] = probe(f); wav = d / f"{f.stem}.16k.wav"
        ff("-i", f, "-vn", "-ac", 1, "-ar", 16000, wav)
        rs = speech(wav, src["dur"], opt["db"], opt["gap"])
        found = None
        if opt["transcribe"]:
            step(base + .1 / n, f"ถอดเสียงไฟล์ {i+1}/{n} (ครั้งแรกต้องโหลดโมเดล อาจนาน)")
            try: found = transcribe(wav, rs, lambda p: step(base + (.1 + .9 * p) / n, f"ถอดเสียงไฟล์ {i+1}/{n}"))
            except ImportError: note = "ยังไม่ได้ติดตั้ง faster-whisper จึงได้แค่ตัดช่วงเงียบ พิมพ์ซับเองได้ในช่องข้อความ"
            except Exception as e: note = f"ถอดเสียงไม่ได้ ({str(e)[:160]}) ได้แค่ตัดช่วงเงียบ พิมพ์ซับเองได้"
        if found is None: found = [dict(s=round(a, 3), e=round(b, 3), text="", words=[]) for a, b in rs]
        segs += [dict(g, src=i) for g in found]
        wav.unlink()
    if not segs: raise Fail("ไม่พบเสียงพูด ลองปรับความไวการตัดเงียบ")
    for i, g in enumerate(segs): g["id"] = i
    proj.update(segments=group(mark(segs), opt["limit"]), note=note)


def face_x(f, a, L):
    """ตำแหน่งแนวนอนของหน้าคนพูด (0-1) ค่ากลางจาก 5 เฟรมในช่วง ไม่เจอหน้าคืน None"""
    import cv2
    import numpy as np
    xs = []
    for k in range(5):
        raw = sp.run(["ffmpeg", "-v", "error", "-ss", f"{a + L * (k + .5) / 5:.3f}", "-i", str(f), "-frames:v", "1", "-vf", "scale=640:-2",
                      "-f", "image2pipe", "-c:v", "bmp", "-"], capture_output=True).stdout
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), 1) if raw else None
        if im is None: continue
        h, w = im.shape[:2]
        det = cv2.FaceDetectorYN.create(str(ROOT / "engine" / "face.onnx"), "", (w, h), .7)
        _, fs = det.detect(im)
        if fs is not None: b = max(fs, key=lambda q: q[2] * q[3]); xs.append(float((b[0] + b[2] / 2) / w))
    return sorted(xs)[len(xs) // 2] if xs else None


def cut(proj, segs, size, fit, out, step):
    """ตัดทีละชิ้นแล้วต่อ คืนเวลาจริงของแต่ละชิ้นจาก ffprobe (กันเวลาซับเลื่อน)"""
    d = out.parent; W, H = size; at = 0.0; names = []; tl = []
    allseg = proj["segments"]; last = {}
    for i, g in enumerate(segs):
        step(i / len(segs)); src = proj["sources"][g["src"]]
        near = [x for x in allseg if x["src"] == g["src"] and x["id"] != g["id"]]
        prev = max([x["e"] for x in near if x["e"] <= g["s"] + .001], default=0)
        nxt = min([x["s"] for x in near if x["s"] >= g["e"] - .001], default=src["dur"])
        a = max(g["s"] - min(.1, max(g["s"] - prev, 0) / 2), 0)
        b = min(g["e"] + min(.2, max(nxt - g["e"], 0) / 2), src["dur"]); L = b - a
        if fit == "blur":
            v = (f"split[x][y];[x]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=40[bg];"
                 f"[y]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2")
        else:
            x = .5
            if fit == "face":
                x = face_x(d.parent / src["file"], a, L)
                x = last.get(g["src"], .5) if x is None else x
                if abs(x - last.get(g["src"], 9)) < .04: x = last[g["src"]]  # ขยับนิดเดียวไม่ต้องย้ายกรอบ
                last[g["src"]] = x
            v = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}:'min(max(iw*{x:.4f}-ow/2,0),iw-ow)'"
        p = d / f"p{i}.mov"
        ff("-ss", f"{a:.3f}", "-t", f"{L:.3f}", "-i", d.parent / src["file"], "-filter_complex", f"[0:v:0]{v},setsar=1,fps=30[v]",
           "-map", "[v]", "-map", "0:a:0", "-af", f"highpass=f=80,afade=t=in:d=0.01,afade=t=out:st={max(L-.01,0):.3f}:d=0.01",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", 17, "-pix_fmt", "yuv420p", "-video_track_timescale", 15360,
           "-c:a", "pcm_s16le", "-ar", 48000, "-ac", 2, p)
        real = probe(p); tl.append(dict(start=at, lead=g["s"] - a, end=at + real)); at += real; names.append(p)
    (d / "list.txt").write_text("".join(f"file '{p.name}'\n" for p in names), encoding="utf-8")
    ff("-f", "concat", "-safe", 0, "-i", d / "list.txt", "-c", "copy", out)
    for p in names: p.unlink()
    return tl


MOVES = ["in", "slow_in", "hold", "slow_out"]
SND = {"punch": ["whoosh-fast-medium", "impact-medium-firm"], "in": ["pop-medium-in"], "slow_out": ["whoosh-medium-soft"]}


def render(proj, clip, opt, step):
    segs = [g for g in proj["segments"] if g["keep"] and g["clip"] == clip]
    if not segs: raise Fail("คลิปนี้ไม่มีประโยคที่เก็บไว้")
    d = DATA / proj["id"] / f"clip{clip}"; d.mkdir(exist_ok=True)
    tl = cut(proj, segs, SIZES[opt["ratio"]], opt["fit"], d / "joined.mov", lambda p: step(p * .5, "ตัดและต่อประโยค"))
    beats = []
    for i, (g, t) in enumerate(zip(segs, tl)):
        mv = g.get("move") or "auto"
        if mv == "auto": mv = "punch" if i == 0 or i == len(segs) - 1 and i > 2 else MOVES[(i - 1) % 4]
        b = dict(say=g["text"], start=round(t["start"], 3), move=mv, sfx=SND.get(mv, []) if opt["sfx"] != "off" else [])
        if g.get("image"): b.update(image=str(DATA / proj["id"] / g["image"]), layout=g.get("layout", "card"))
        beats.append(b)
    (d / "plan.json").write_text(json.dumps(dict(beats=beats), ensure_ascii=False, indent=1), encoding="utf-8")
    step(.5, "ใส่ซูม เสียงเอฟเฟกต์ และรูป")
    cmd = [sys.executable, BEATS, "render", d / "plan.json", d / "joined.mov", d / "nosub.mp4", "--sfx-db", SFX_DB.get(opt["sfx"], 0)]
    if not opt["zoom"]: cmd.append("--no-zoom")
    run(cmd); (d / "joined.mov").unlink()
    (d / "sub.mp4").unlink(missing_ok=True)
    return dict(clip=clip, dur=round(probe(d / "nosub.mp4"), 2), size=SIZES[opt["ratio"]], sub=None, ver=os.urandom(3).hex(),
                timeline=[dict(id=g["id"], at=t["start"] + t["lead"], end=t["end"]) for g, t in zip(segs, tl)])


def lines(g, at, end, width):
    """แบ่งข้อความเป็นบรรทัดสั้น จับเวลาตามคำจริง (เทียบสัดส่วนตัวอักษรเมื่อผู้ใช้แก้ข้อความ)"""
    vis = lambda s: len(re.sub(r"[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E*\s]", "", s))
    out, cur = [], ""
    for tk in g.get("tokens") or re.findall(r"\S+\s*", g["text"]):
        if cur.strip() and vis(cur + tk) > width: out.append(cur); cur = ""
        cur += tk
    if cur.strip(): out.append(cur)
    out = [x.strip() for x in out if vis(x)]
    curve = [(0.0, at)]; words = g.get("words") or []; tot = sum(max(vis(w["w"]), 1) for w in words); c = 0
    for w in words: c += max(vis(w["w"]), 1); curve.append((c / tot, at + w["e"] - g["s"]))
    if not words: curve.append((1.0, at + g["e"] - g["s"]))

    def when(p):
        for (p0, t0), (p1, t1) in zip(curve, curve[1:]):
            if p <= p1 + 1e-9: return t0 + (t1 - t0) * (p - p0) / max(p1 - p0, 1e-9)
        return curve[-1][1]
    n = sum(map(vis, out)); k = 0; res = []
    for x in out:
        a = when(k / n); k += vis(x); res.append([a, min(when(k / n), end), x])
    return res


def ass(rows, size, style, hook=""):
    s = SUBS[style]; W, H = size; k = min(W, H) / 1080
    ts = lambda t: f"{int(t//3600)}:{int(t//60)%60:02}:{t%60:05.2f}"
    back = "&H00000000" if s["border"] == 3 else "&H80000000"
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: D,{s['font']},{s['size']*k*1.25:.0f},&H00FFFFFF,&H00FFFFFF,{back if s['border']==3 else '&H00101010'},{back},0,0,0,0,100,100,0,0,{s['border']},{s['outline']*k:.1f},0,2,60,60,{H*s['pos']:.0f},1
Style: H,{s['font']},{58*k*1.25:.0f},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,3,{16*k:.0f},0,8,70,70,{H*.1:.0f},1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    on = False; ev = []
    if hook: ev.append(f"Dialogue: 1,{ts(0)},{ts(3)},H,,0,0,0,,{{\\fad(120,150)}}" + re.sub(r"[{}\\\\\r\n*]", " ", hook))
    for a, b, text in rows:
        text = re.sub(r"[{}\\\r\n]", " ", text); buf = f"{{\\c&H{s['hi']}&}}" if on else ""
        for ch in text:
            if ch == "*": on = not on; buf += f"{{\\c&H{s['hi'] if on else 'FFFFFF'}&}}"
            else: buf += ch
        ev.append(f"Dialogue: 0,{ts(a)},{ts(max(b, a + .2))},D,,0,0,0,,{buf}")
    return head + "\n".join(ev) + "\n"


def rows_of(proj, r):
    by = {g["id"]: g for g in proj["segments"]}; width = 22 if r["size"][0] <= r["size"][1] else 36
    rows = [x for t in r["timeline"] for x in lines(by[t["id"]], t["at"], t["end"], width)]
    for x, y in zip(rows, rows[1:]): x[1] = min(max(x[1], min(x[1] + .25, y[0])), y[0]) if y[0] > x[0] else x[1]
    return rows


hook_of = lambda proj, r: (proj.get("hooks") or {}).get(str(r["clip"]), "").strip()
rel = lambda p: Path(p).relative_to(ROOT).as_posix()  # พาธสัมพัทธ์ กัน ":" ของ Windows ชนกับ filter


def previews(proj, r):
    """ภาพตัวอย่างซับทุกแบบบนเฟรมจริง ให้ผู้ใช้เลือกเอง"""
    rows = rows_of(proj, r); hook = hook_of(proj, r)
    if not rows and not hook: raise Fail("ยังไม่มีข้อความซับ พิมพ์ข้อความในแท็บประโยคก่อน")
    d = DATA / proj["id"] / f"clip{r['clip']}"
    a, b, text = max(rows, key=lambda x: ("*" in x[2], x[1] - x[0])) if rows else (0, 1, "")
    ff("-ss", f"{(a+b)/2:.2f}", "-i", d / "nosub.mp4", "-frames:v", 1, d / "frame.png")
    for st in SUBS:
        (d / "pv.ass").write_text(ass([[0, 5, text]], r["size"], st, hook), encoding="utf-8")
        ff("-i", d / "frame.png", "-vf", f"ass={rel(d/'pv.ass')}:fontsdir=fonts,scale=540:-2", "-frames:v", 1, d / f"pv_{st}.jpg")
    return [dict(id=k, th=v["th"]) for k, v in SUBS.items()]


def srt(rows):
    ts = lambda t: f"{int(t//3600):02}:{int(t//60)%60:02}:{int(t%60):02},{int(t%1*1000):03}"
    return "\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{x.replace('*','')}\n" for i, (a, b, x) in enumerate(rows, 1))


def burn(proj, r, style, step):
    d = DATA / proj["id"] / f"clip{r['clip']}"; rows = rows_of(proj, r); hook = hook_of(proj, r)
    if not rows and not hook: raise Fail("ยังไม่มีข้อความซับ")
    (d / "subs.ass").write_text(ass(rows, r["size"], style, hook), encoding="utf-8")
    (d / "subs.srt").write_text(srt(rows), encoding="utf-8")
    step(.3, "ฝังซับลงคลิป")
    ff("-i", d / "nosub.mp4", "-vf", f"ass={rel(d/'subs.ass')}:fontsdir=fonts", "-c:v", "libx264", "-preset", "veryfast",
       "-crf", 19, "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", d / "sub.mp4")
    r.update(sub=style, ver=os.urandom(3).hex())

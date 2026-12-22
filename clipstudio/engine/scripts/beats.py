#!/usr/bin/env python3
"""ใส่ซูมกล้อง + เสียงเอฟเฟกต์ + รูปแทรก ลงคลิปที่ตัดเสร็จแล้ว ตาม beats จากคลังไอเดีย

  beats.py fetch  plan.json IMGDIR            ดาวน์โหลดรูปจาก imgSrc
  beats.py align  plan.json words.json        จับเวลา beat ให้ตรงเสียงพูดจริง (words = [{"w":..,"s":..,"e":..}])
  beats.py render plan.json in.mp4 out.mp4 [--img IMGDIR] [--sfx DIR] [--no-zoom]

plan.json = เอกสารไอเดีย 1 ข้อ ต้องมี beats[] ค่าที่ปรับเองได้ในแต่ละ beat:
  start (วินาทีจริง) hit (จังหวะกระแทก) move (hold in slow_in slow_out punch outin)
  image (ไฟล์ในเครื่อง ใช้แทนรูปที่โหลด) layout (full|card) sfx (id) skip_img true
"""
import argparse, difflib, json, os, re, subprocess as sp, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SR = 48000
BUILD = ("riser", "reverse-whoosh"); HITS = ("impact", "boom", "cinematic", "digital-glitch")
MUSIC = ("sting-", "tone-step", "phone-ring", "music", "fanfare", "flourish")

def move_of(cam):
    c = (cam or "").replace(" ", "")
    if "ซูมออกแล้วซูมเข้า" in c: return "outin"
    if "ซูมเข้าช้า" in c: return "slow_in"
    if "ซูมเข้าเร็ว" in c or "กระแทก" in c: return "punch"
    if "ซูมออก" in c: return "slow_out"
    return "in" if "ซูมเข้า" in c else "hold"

def load(p): return json.load(open(p, encoding="utf-8"))
def save(p, d): json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
norm = lambda s: re.sub(r"[^\w\u0E00-\u0E7F]", "", s or "").lower()

def fetch(plan, out):
    d = load(plan); os.makedirs(out, exist_ok=True); bad = 0
    for i, b in enumerate(d["beats"]):
        u = b.get("imgSrc") or ""
        if b.get("image") or not u: continue
        if not u.startswith("https://images.unsplash.com/"): print("ข้าม (ไม่ใช่ Unsplash):", i, u); continue
        if d.get("format") == "H": u = u.replace("w=1080&h=1920", "w=1920&h=1080")
        f = os.path.join(out, f"{i}.jpg")
        r = sp.run(["curl", "-sfL", "-m", "40", "-o", f, u])
        if r.returncode: bad += 1; print("โหลดไม่ได้:", i, u)
    print("โหลดรูปเสร็จ ไม่สำเร็จ", bad)

def align(plan, words):
    d = load(plan); W = load(words); txt, at = "", []
    for w in W:
        c = norm(w["w"]); n = max(len(c), 1)
        for k in range(len(c)): txt += c[k]; at.append(w["s"] + (w["e"] - w["s"]) * k / n)
    pos = 0
    for i, b in enumerate(d["beats"]):
        say = norm(b["say"]); win = txt[pos:pos + len(say) * 3 + 60]
        ms = [m for m in difflib.SequenceMatcher(None, win, say, autojunk=False).get_matching_blocks() if m.size >= 3]
        got = sum(m.size for m in ms) / max(len(say), 1)
        if not ms or got < .35:
            b.pop("start", None); print(f"beat {i}: หาไม่เจอ ({got:.0%}) ใส่ start เอง: {b['say'][:40]}"); continue
        p0 = pos + max(ms[0].a - ms[0].b, 0); b["start"] = round(at[min(p0, len(at) - 1)], 2)
        q = re.search(r"[“\"](.+?)[”\"]", b.get("cam", ""))
        if q:
            k = txt.find(norm(q[1]), p0, p0 + len(say) * 2)
            if k >= 0: b["hit"] = round(at[k], 2)
        pos = pos + ms[-1].a + ms[-1].size
        print(f"beat {i}: {b['start']:.2f} ตรง {got:.0%}")
    save(plan, d)

def times(B, total):
    miss = [i for i, b in enumerate(B) if "start" not in b]
    if miss and len(miss) < len(B): sys.exit(f"beat {miss} ยังไม่มี start ใส่เวลาจริงก่อน")
    if miss: print("เตือน: ใช้เวลาตามแผน ยังไม่ได้จับกับเสียงจริง")
    S = [b.get("start", b.get("t", 0)) for b in B]
    if any(y <= x for x, y in zip(S, S[1:])) or S[-1] >= total: sys.exit(f"เวลา beat ไม่เรียงหรือเกินคลิป {total:.1f} วิ: {S}")
    return list(zip(S, S[1:] + [total]))

def render(a):
    import cv2, numpy as np
    d = load(a.plan); B = d["beats"]
    pr = json.loads(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration", "-of", "json", a.src]))
    if not any(s["codec_type"] == "audio" for s in pr["streams"]): sys.exit("คลิปไม่มีเสียงพูด")
    raw = sp.run(["ffmpeg", "-v", "error", "-i", a.src, "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True).stdout
    H, W = cv2.imdecode(np.frombuffer(raw, np.uint8), 1).shape[:2]; total = float(pr["format"]["duration"]); FPS = 30
    T = times(B, total); cfg = []
    for i, (b, (s, e)) in enumerate(zip(B, T)):
        mv = b.get("move") or move_of(b.get("cam")); L = e - s
        hit = b.get("hit", s + .55 * L if mv == "punch" else s); hit = min(max(hit, s), e - .1)
        img, win = None, None
        f = b.get("image") or (os.path.join(a.img, f"{i}.jpg") if a.img else "")
        if f and os.path.exists(f) and not b.get("skip_img"):
            x, y = s + .3, e - .3
            if mv == "punch": x, y = (s + .2, hit - .2) if hit - s > 1.9 else (hit + .8, e - .2)
            y = min(y, x + 3)
            if y - x >= 1.2:
                im = cv2.imread(f); layout = b.get("layout", "full")
                w, h = (W, H) if layout == "full" else (int(W * .84), int(H * .34)) if H > W else (int(W * .38), int(H * .62))
                k = max(w / im.shape[1], h / im.shape[0]) * 1.08
                img = (cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC), w, h, layout); win = (x, y)
            else: print(f"beat {i}: ช่วงสั้นไป ไม่ใส่รูป")
        elif b.get("img") and not b.get("skip_img"): print(f"beat {i}: ยังไม่มีไฟล์รูป ข้าม")
        cfg.append((s, e, mv, hit, img, win))
    ease = lambda x: (lambda u: u * u * (3 - 2 * u))(min(max(x, 0), 1))
    def zoom(t, c):
        s, e, mv, hit = c[:4]; p = (t - s) / (e - s)
        if a.no_zoom or mv == "hold": return 1.0
        if mv == "in": return 1 + .12 * ease((t - s) / .5)
        if mv == "slow_in": return 1 + .15 * ease(p)
        if mv == "slow_out": return 1.15 - .15 * ease(p)
        if mv == "outin": return 1.12 - .12 * ease(p * 2) if p < .5 else 1 + .15 * ease((p - .5) * 2)
        return 1.0 if t < hit else 1 + .30 * ease((t - hit) / .13) - .16 * ease((t - hit - 1.1) / .5)
    # เสียง
    pcm = lambda f, *af: np.frombuffer(sp.check_output(["ffmpeg", "-v", "error", "-i", f, "-vn", *af, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]), np.float32).reshape(-1, 2).copy()
    meta = load(os.path.join(HERE, "..", "sfx", "sfx.json")); mix = pcm(a.src, "-af", "loudnorm=I=-15:TP=-2:LRA=11"); log = []
    for i, (b, c) in enumerate(zip(B, cfg)):
        s, e, mv, hit = c[:4]; ids = b.get("sfx") or []; rest = [x for x in ids if not x.startswith(BUILD + HITS)]
        for x in ids:
            if any(m in x for m in MUSIC): sys.exit(f"ห้ามใช้เสียงดนตรี: {x}")
            f = os.path.join(a.sfx, x + ".wav")
            if x not in meta or not os.path.exists(f): sys.exit(f"ไม่มีเสียงนี้ในคลัง: {x}")
        for x in ids:
            f = os.path.join(a.sfx, x + ".wav")
            if x.startswith(BUILD + HITS): at = hit
            else: at = s + .1 + (e - s) * .75 * rest.index(x) / max(len(rest), 1); 
            if x in rest: rest[rest.index(x)] = None
            y = pcm(f) * 10 ** ((meta[x]["vo"] + a.sfx_db) / 20); k = int((at - meta[x]["sync"]) * SR)
            if k < 0: y = y[-k:]; k = 0
            y = y[:max(len(mix) - k, 0)]; mix[k:k + len(y)] += y; log.append((round(at, 2), x))
    tmp = a.out + ".wav.tmp"; mix.astype(np.float32).tofile(tmp)
    # ภาพ
    rd = sp.Popen(["ffmpeg", "-v", "error", "-i", a.src, "-vf", f"fps={FPS}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=sp.PIPE, bufsize=W * H * 3)
    wr = sp.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", tmp,
        "-af", "volume=1dB,alimiter=limit=0.84:level=0:attack=2:release=60", "-ar", str(SR), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", a.out], stdin=sp.PIPE)
    n = j = 0
    while True:
        buf = rd.stdout.read(W * H * 3)
        if len(buf) < W * H * 3: break
        t = n / FPS; fr = np.frombuffer(buf, np.uint8).reshape(H, W, 3); n += 1
        while j < len(cfg) - 1 and t >= cfg[j + 1][0]: j += 1
        c = cfg[j]
        if t >= c[0]:
            z = zoom(t, c)
            if z > 1.0005: fr = cv2.warpAffine(fr, np.float32([[z, 0, (1 - z) * W / 2], [0, z, (1 - z) * H * .38]]), (W, H), flags=cv2.INTER_LINEAR)
            if c[4] and c[5][0] <= t <= c[5][1]:
                (im, w, h, lay), (x, y) = c[4], c[5]; q = (t - x) / (y - x); al = min((t - x) / .15, (y - t) / .15, 1)
                k = 1 + .07 * q; M = np.float32([[k, 0, w / 2 - k * im.shape[1] / 2], [0, k, h / 2 - k * im.shape[0] / 2]])
                pic = cv2.warpAffine(im, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); fr = fr.copy()
                y0, x0 = (0, 0) if lay == "full" else (int(H * .09), (W - w) // 2) if H > W else (int(H * .12), int(W * .58)); roi = fr[y0:y0 + h, x0:x0 + w]
                fr[y0:y0 + h, x0:x0 + w] = cv2.addWeighted(pic, al, roi, 1 - al, 0)
        wr.stdin.write(fr.tobytes())
    wr.stdin.close(); rd.wait(); rc = wr.wait(); os.remove(tmp)
    if rc: sys.exit("เรนเดอร์ไม่สำเร็จ")
    print("เสร็จ", a.out, f"{n/FPS:.1f} วิ · ซูม", sum(c[2] != 'hold' for c in cfg), "· รูป", sum(bool(c[4]) for c in cfg), "· เสียง", len(log)); print(log)

if __name__ == "__main__":
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); q = P.add_subparsers(dest="cmd", required=True)
    x = q.add_parser("fetch"); x.add_argument("plan"); x.add_argument("out")
    x = q.add_parser("align"); x.add_argument("plan"); x.add_argument("words")
    x = q.add_parser("render"); x.add_argument("plan"); x.add_argument("src"); x.add_argument("out"); x.add_argument("--img", default=""); x.add_argument("--sfx", default=os.path.join(HERE, "..", "sfx")); x.add_argument("--no-zoom", action="store_true"); x.add_argument("--sfx-db", type=float, default=0)
    a = P.parse_args(); fetch(a.plan, a.out) if a.cmd == "fetch" else align(a.plan, a.words) if a.cmd == "align" else render(a)

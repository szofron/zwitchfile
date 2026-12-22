#!/usr/bin/env python3
"""เปิดด้วย: python server.py  แล้วเข้า http://localhost:8765  (รับเฉพาะเครื่องนี้)
มือถือใน Wi-Fi เดียวกันเข้าได้เมื่อกดเปิดโหมดมือถือจากเครื่องนี้ (ดู lan.py)"""
import json, mimetypes, os, re, shutil, sys, threading, time, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
import lan, pipeline as P

PORT = int(os.environ.get("PORT", 8765))
LAN_PORT = int(os.environ.get("LAN_PORT", PORT + 1))
WEB = P.ROOT / "web"
VIDEO, IMAGE = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}, {".jpg", ".jpeg", ".png", ".webp"}
JOBS = {}                     # project id -> {pct, msg, error, busy}
WORK = threading.Lock()       # งานหนักทีละงาน
LOCK = threading.RLock()      # กันเขียน project.json ชนกัน
pf = lambda i: P.DATA / i / "project.json"


def load(i):
    if not re.fullmatch(r"[0-9a-f]{12}", i or "") or not pf(i).exists(): raise P.Fail("ไม่พบโปรเจกต์")
    return json.loads(pf(i).read_text(encoding="utf-8"))


def save(p):
    with LOCK:
        t = pf(p["id"]).with_suffix(".tmp"); t.write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8"); t.replace(pf(p["id"]))


def start(pid, fn):
    with LOCK:
        if JOBS.get(pid, {}).get("busy"): raise P.Fail("โปรเจกต์นี้กำลังทำงานอยู่")
        j = JOBS[pid] = dict(pct=0, msg="รอคิว", error="", busy=True)

    def go():
        with WORK:
            try:
                p = load(pid); fn(p, lambda x, m: j.update(pct=round(x * 100), msg=m)); save(p); j.update(pct=100, msg="เสร็จแล้ว")
            except P.Fail as e: j["error"] = str(e)
            except Exception as e: traceback.print_exc(); j["error"] = f"ผิดพลาด: {e}"
            finally: j["busy"] = False
    threading.Thread(target=go, daemon=True).start()


def idle(pid):
    if JOBS.get(pid, {}).get("busy"): raise P.Fail("กำลังทำงานอยู่ รอสักครู่")
    return load(pid)


def pick(v, ok, dflt): return v if v in ok else dflt


def api(path, q, body):
    b = body or {}; pid = b.get("id") or q.get("id", [""])[0]
    if path == "/api/projects":
        out = [json.loads(f.read_text(encoding="utf-8")) for f in P.DATA.glob("*/project.json")]
        return [dict(id=p["id"], name=p["name"], at=p["at"], clips=len(p["clips"]), files=len(p["sources"])) for p in sorted(out, key=lambda p: -p["at"])]
    if path == "/api/new":
        p = dict(id=os.urandom(6).hex(), name=str(b.get("name") or "คลิปใหม่")[:80], at=time.time(), sources=[], segments=[], clips={}, hooks={}, note="")
        (P.DATA / p["id"]).mkdir(parents=True); save(p); return p
    if path == "/api/project": return dict(load(pid), job=JOBS.get(pid))
    if path == "/api/delete": idle(pid); shutil.rmtree(P.DATA / pid); JOBS.pop(pid, None); return {}
    if path == "/api/analyze":
        p = idle(pid)
        if not p["sources"]: raise P.Fail("ยังไม่มีไฟล์วิดีโอ")
        opt = dict(db=min(max(int(b.get("db", -32)), -60), -15), gap=min(max(float(b.get("gap", .4)), .15), 3),
                   limit=min(max(int(b.get("limit", 60)), 10), 600), transcribe=bool(b.get("transcribe", True)))

        def fn(p, s): p["clips"] = {}; p["hooks"] = {}; P.analyze(p, opt, s)
        start(pid, fn); return {}
    if path == "/api/segments":
        with LOCK:
            p = idle(pid); by = {g["id"]: g for g in p["segments"]}; order = []
            for x in b["segments"]:
                g = by.pop(x["id"]); order.append(g)
                g.update(keep=bool(x["keep"]), text=str(x["text"])[:600], clip=min(max(int(x["clip"]), 1), 99),
                         move=pick(x.get("move"), {"auto", "hold", "in", "slow_in", "slow_out", "punch", "outin"}, "auto"),
                         layout=pick(x.get("layout"), {"card", "full"}, "card"), tokens=[str(t) for t in x.get("tokens") or []])
                if not x.get("image"): g.pop("image", None)
            p["segments"] = order + list(by.values())
            p["hooks"] = {str(int(k)): str(v)[:80] for k, v in (b.get("hooks") or {}).items()}; save(p); return {}
    if path == "/api/render":
        opt = dict(ratio=pick(b.get("ratio"), P.SIZES, "9:16"), fit=pick(b.get("fit"), {"face", "crop", "blur"}, "face"),
                   zoom=bool(b.get("zoom", True)), sfx=pick(b.get("sfx"), {"off", *P.SFX_DB}, "normal"))
        nums = sorted({g["clip"] for g in idle(pid)["segments"] if g["keep"]})
        if not nums: raise P.Fail("เลือกประโยคไว้อย่างน้อย 1 ประโยค")

        def fn(p, s):
            p["clips"] = {}
            for i, n in enumerate(nums):
                p["clips"][str(n)] = P.render(p, n, opt, lambda x, m: s((i + x) / len(nums), f"คลิป {i+1}/{len(nums)}: {m}")); save(p)
        start(pid, fn); return {}
    if path == "/api/face":
        p = load(pid); g = next((g for g in p["segments"] if g["id"] == b.get("seg")), None)
        if not g: raise P.Fail("ไม่พบประโยค")
        return dict(x=P.face_x(P.DATA / pid / p["sources"][g["src"]]["file"], g["s"], g["e"] - g["s"]))
    if path in ("/api/previews", "/api/burn"):
        r = idle(pid)["clips"].get(str(b.get("clip")))
        if not r: raise P.Fail("ยังไม่ได้เรนเดอร์คลิปนี้")
        if path == "/api/previews":
            with WORK: return P.previews(load(pid), r)
        st = b.get("style")
        if st not in P.SUBS: raise P.Fail("ไม่รู้จักสไตล์ซับนี้")
        start(pid, lambda p, s: P.burn(p, p["clips"][str(b["clip"])], st, s)); return {}
    raise P.Fail("ไม่มีคำสั่งนี้")


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    remote = False
    def log_message(self, *a): pass

    def local(self):  # กันเว็บอื่นสั่งงานเครื่องเรา (DNS rebinding / CSRF)
        if (self.headers.get("Host") or "").rsplit(":", 1)[0] not in ("localhost", "127.0.0.1"): return False
        return self.command != "POST" or self.headers.get("X-Clip") == "1"

    def send(self, code, data, ctype="application/json; charset=utf-8"):
        if not isinstance(data, bytes): data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store"); self.end_headers()
        if self.command != "HEAD": self.wfile.write(data)

    def gate(self):  # ตอบเองและคืน False ถ้าไม่ให้ผ่าน
        if self.local(): return True
        self.send(403, dict(error="forbidden")); return False

    def call(self, fn):
        try: self.send(200, fn())
        except P.Fail as e: self.send(400, dict(error=str(e)))
        except (KeyError, TypeError, ValueError) as e: self.send(400, dict(error=f"ข้อมูลไม่ถูกต้อง: {e}"))

    def do_POST(self):
        self.close_connection = True
        if not self.gate(): return
        u = urlparse(self.path); q = parse_qs(u.query); n = int(self.headers.get("Content-Length") or 0)
        if u.path == "/api/upload": return self.call(lambda: self.upload(q, n))
        if u.path == "/api/lan" and not self.remote: return self.call(lambda: self.lan(json.loads(self.rfile.read(min(n, 1000)))))
        if n > 20_000_000: return self.send(413, dict(error="ข้อมูลใหญ่เกินไป"))
        raw = self.rfile.read(n)
        self.call(lambda: api(u.path, q, json.loads(raw or b"{}")))

    def lan(self, b):
        try: lan.start(lambda addr: Server(addr, Phone), LAN_PORT) if b.get("on") else lan.stop()
        except RuntimeError as e: raise P.Fail(str(e))
        return lan.info(LAN_PORT)

    def upload(self, q, n):
        pid = q["id"][0]; idle(pid); name = q["name"][0]; ext = Path(name).suffix.lower(); seg = q.get("seg", [None])[0]
        if ext not in (VIDEO if seg is None else IMAGE): raise P.Fail(f"ไม่รองรับไฟล์ {ext or name}")
        f = P.DATA / pid / (("v" if seg is None else "i") + os.urandom(4).hex() + ext); left = n
        with open(f, "wb") as o:
            while left:
                c = self.rfile.read(min(left, 1 << 20))
                if not c: break
                o.write(c); left -= len(c)
        if left: f.unlink(); raise P.Fail("อัปโหลดไม่ครบ")
        try:
            if seg is None: dur = P.probe(f)
        except P.Fail: f.unlink(); raise P.Fail(f"{name}: เปิดไม่ได้ หรือไม่มีเสียงพูด")
        with LOCK:
            p = load(pid)
            if seg is None:
                p["sources"].append(dict(file=f.name, name=name, dur=dur))
                p["sources"].sort(key=lambda s: [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", s["name"])])
            else: next(g for g in p["segments"] if g["id"] == int(seg))["image"] = f.name
            save(p); return dict(file=f.name)

    def do_GET(self):
        if not self.gate(): return
        u = urlparse(self.path); q = parse_qs(u.query); path = unquote(u.path)
        if path == "/api/lan" and not self.remote: return self.call(lambda: lan.info(LAN_PORT))
        if path in ("/api/project", "/api/projects"): return self.call(lambda: api(path, q, None))
        base = {"media": P.DATA, "fonts": P.ROOT / "fonts"}.get(path.split("/")[1])
        f = (base / "/".join(path.split("/")[2:]) if base else WEB / (path.lstrip("/") or "index.html")).resolve()
        if not f.is_file() or not f.is_relative_to((base or WEB).resolve()): return self.send(404, dict(error="ไม่พบไฟล์"))
        self.file(f, q.get("dl", [None])[0])
    do_HEAD = do_GET

    def file(self, f, dl):
        size = f.stat().st_size; a, b = 0, size - 1; m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if m and (m[1] or m[2]):
            if m[1]: a = int(m[1]); b = min(int(m[2] or b), b)
            else: a = max(size - int(m[2]), 0)
            if a > b: self.send_response(416); self.send_header("Content-Range", f"bytes */{size}"); self.send_header("Content-Length", "0"); return self.end_headers()
        else: m = None
        self.send_response(206 if m else 200); t = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        if f.suffix == ".js": t = "text/javascript"
        self.send_header("Content-Type", t + ("; charset=utf-8" if t.startswith("text/") else "")); self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(b - a + 1)); self.send_header("Cache-Control", "no-cache")
        if m: self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        if dl:
            from urllib.parse import quote
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(dl))
        self.end_headers()
        if self.command == "HEAD": return
        try:
            with open(f, "rb") as o:
                o.seek(a); left = b - a + 1
                while left > 0:
                    c = o.read(min(left, 1 << 18))
                    if not c: break
                    self.wfile.write(c); left -= len(c)
        except (BrokenPipeError, ConnectionResetError): self.close_connection = True


class Phone(H):
    """ประตูสำหรับมือถือ: เฉพาะเครื่องในวงเดียวกัน เข้าผ่าน IP ของเครื่องนี้ และต้องผ่าน PIN"""
    remote = True
    timeout = 120

    def gate(self):
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]; ip = self.client_address[0]; path = urlparse(self.path).path
        if not lan.private(ip) or host not in lan.S["addrs"] or self.command == "POST" and self.headers.get("X-Clip") != "1":
            self.close_connection = True; self.send(403, dict(error="forbidden")); return False
        m = re.search(r"(?:^|;\s*)clip=([\w-]+)", self.headers.get("Cookie") or "")
        if m and lan.allowed(m[1]): return True
        self.close_connection = True
        if self.command == "POST" and path == "/api/login":
            try: pin = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 200)))["pin"]
            except (ValueError, KeyError, TypeError): pin = ""
            token, err = lan.login(ip, pin)
            if err: self.send(401, dict(error=err)); return False
            self.send_response(200); self.send_header("Set-Cookie", f"clip={token}; Path=/; HttpOnly; SameSite=Strict")
            self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"{}"); return False
        if self.command in ("GET", "HEAD") and path == "/": self.send(200, (WEB / "login.html").read_bytes(), "text/html; charset=utf-8")
        else: self.send(401, dict(error="ต้องใส่ PIN ใหม่"))
        return False


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, addr):  # เบราว์เซอร์ตัดสายกลางวิดีโอเป็นเรื่องปกติ
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)): super().handle_error(request, addr)


if __name__ == "__main__":
    for x in ("ffmpeg", "ffprobe"):
        if not shutil.which(x): sys.exit(f"ไม่พบ {x} ติดตั้ง ffmpeg ก่อน (Windows: winget install ffmpeg · Mac: brew install ffmpeg)")
    P.DATA.mkdir(exist_ok=True); print(f"เปิดเว็บที่ http://localhost:{PORT}  (กด Ctrl+C เพื่อปิด)", flush=True)
    try: Server(("127.0.0.1", PORT), H).serve_forever()
    except KeyboardInterrupt: pass

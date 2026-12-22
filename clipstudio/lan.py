"""โหมดเปิดในมือถือ: เปิดพอร์ตแยกให้เครื่องใน Wi-Fi เดียวกัน ต้องใส่ PIN ปิดไว้เสมอเมื่อเริ่มโปรแกรม"""
import hmac, ipaddress, secrets, socket, threading, time

LOCK = threading.RLock()
S = dict(server=None, pin="", tokens=set(), fails={}, total=0, addrs=[])
TRIES, WAIT, MAX_FAILS = 5, 60, 30


def private(ip):
    try: a = ipaddress.ip_address(ip)
    except ValueError: return False
    return a.version == 4 and a.is_private and not a.is_loopback and not a.is_link_local


def addresses():
    """IP วงในของเครื่องนี้ ตัวที่ใช้ออกเน็ตมาก่อน (connect แบบ UDP ไม่ได้ส่งข้อมูลออกไป)"""
    out = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try: s.connect(("192.0.2.1", 9)); out.append(s.getsockname()[0])
        except OSError: pass
    try: out += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError: pass
    return [x for x in dict.fromkeys(out) if private(x)]


def start(make, port):
    with LOCK:
        if S["server"]: return
        ips = addresses()
        if not ips: raise RuntimeError("ไม่พบ Wi-Fi หรือเครือข่ายในบ้าน เช็กว่าคอมต่อ Wi-Fi แล้ว")
        try: srv = make(("0.0.0.0", port))
        except OSError: raise RuntimeError(f"เปิดพอร์ต {port} ไม่ได้ อาจมีโปรแกรมอื่นใช้อยู่")
        S.update(server=srv, pin=f"{secrets.randbelow(10**6):06}", tokens=set(), fails={}, total=0, addrs=ips)
        threading.Thread(target=srv.serve_forever, daemon=True).start()


def stop():
    with LOCK:
        srv = S["server"]; S.update(server=None, pin="", tokens=set())  # มือถือที่เข้าอยู่หลุดทันที
    if srv: threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()


def info(port):
    with LOCK:
        if not S["server"]: return dict(on=False)
        import segno
        urls = [f"http://{ip}:{port}/" for ip in S["addrs"]]
        return dict(on=True, pin=S["pin"], devices=len(S["tokens"]),
                    addrs=[dict(url=u, qr=segno.make(u, error="m").svg_data_uri(scale=6, border=3, light="#fff")) for u in urls])


def login(ip, pin):
    """คืน (token, ข้อความผิดพลาด)"""
    with LOCK:
        if not S["server"]: return None, "โหมดมือถือปิดอยู่"
        n, until = S["fails"].get(ip, (0, 0)); now = time.time()
        if now < until: return None, f"ใส่ผิดหลายครั้ง รออีก {int(until - now) + 1} วินาที"
        if hmac.compare_digest(str(pin).encode(), S["pin"].encode()):
            S["fails"].pop(ip, None); t = secrets.token_urlsafe(32); S["tokens"].add(t); return t, ""
        n += 1; S["total"] += 1
        S["fails"][ip] = (0, now + WAIT) if n >= TRIES else (n, 0)
        if S["total"] < MAX_FAILS: return None, "PIN ไม่ถูกต้อง"
    stop(); return None, "ใส่ผิดมากเกินไป โหมดมือถือปิดแล้ว เปิดใหม่จากคอม"


def allowed(token):
    with LOCK: return bool(S["server"]) and token in S["tokens"]

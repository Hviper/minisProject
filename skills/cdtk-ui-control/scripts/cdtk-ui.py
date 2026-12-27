#!/usr/bin/env python3
"""
cdtk-ui : 通过 CoreDevice RSD 原生控制 iPhone 屏幕
  - shot   原生截图 (screencaptureservice)
  - tap    真实硬件触控点击 (universalhidservice, 归一化坐标自动换算)
  - swipe / hold / multi  真实手势
  - key    虚拟 HID 键盘输入文本
  - press  home / lock / volume / capture 等物理按键
  - launch 拉起 App

用法:
  python3 cdtk-ui.py tap <x> <y> [--pt]   # 默认像素坐标(相对截图)
  python3 cdtk-ui.py shot [out.png]
  python3 cdtk-ui.py info | ping | stop
守护进程首次调用自动后台拉起（需 CDTK_PAIRING_FILE 或默认配对目录）。
"""
import asyncio
import base64
import json
import os
import sys
import time
import struct

BASE = os.path.dirname(os.path.abspath(__file__))
SOCK = "/tmp/cdtk-ui/ui.sock"  # workspace 目录不支持 unix socket
LOG = os.path.join(BASE, "ui.log")
SHOTS = os.path.join(BASE, "shots")
sys.path.insert(0, "/var/minis/skills/coredevice-toolkit/scripts")

from coredevice_session import CoreDeviceSession

HID = None            # UniversalHIDServiceService
TC = None             # touch_session context manager
RSD = None
LOCK = None
STATE = {"w": 1320, "h": 2868, "ts": 0}

KB_SID = None

# ---------- HID usage maps ----------
SHIFT = 0xE1  # left shift
_NAMES = {
    0x04: "a", 0x05: "b", 0x06: "c", 0x07: "d", 0x08: "e", 0x09: "f", 0x0A: "g",
    0x0B: "h", 0x0C: "i", 0x0D: "j", 0x0E: "k", 0x0F: "l", 0x10: "m", 0x11: "n",
    0x12: "o", 0x13: "p", 0x14: "q", 0x15: "r", 0x16: "s", 0x17: "t", 0x18: "u",
    0x19: "v", 0x1A: "w", 0x1B: "x", 0x1C: "y", 0x1D: "z",
    0x1E: "1", 0x1F: "2", 0x20: "3", 0x21: "4", 0x22: "5", 0x23: "6", 0x24: "7",
    0x25: "8", 0x26: "9", 0x27: "0", 0x2C: " ", 0x2D: "-", 0x2E: "=", 0x2F: "[",
    0x30: "]", 0x31: "\\", 0x33: ";", 0x34: "'", 0x35: "`", 0x36: ",", 0x37: ".",
    0x38: "/",
}
SHIFTED = {
    "!": 0x1E, "@": 0x1F, "#": 0x20, "$": 0x21, "%": 0x22, "^": 0x23, "&": 0x24,
    "*": 0x25, "(": 0x26, ")": 0x27, "_": 0x2D, "+": 0x2E, "{": 0x2F, "}": 0x30,
    "|": 0x31, ":": 0x33, '"': 0x34, "~": 0x35, "<": 0x36, ">": 0x37, "?": 0x38,
}
CHAR2USAGE = {v: k for k, v in _NAMES.items()}
SPECIAL = {"\n": 0x28, "\t": 0x2B}


def char_to_key(ch):
    if ch in SPECIAL:
        return SPECIAL[ch], False
    if ch in CHAR2USAGE:
        return CHAR2USAGE[ch], False
    if ch.lower() in CHAR2USAGE and ch != ch.lower():
        return CHAR2USAGE[ch.lower()], True
    if ch in SHIFTED:
        return SHIFTED[ch], True
    return None, False


def norm(px, total):
    return max(0, min(65535, int(round(px / float(total) * 65535))))


async def ensure_session():
    global HID, RSD, LOCK, KB_SID, TC
    from pymobiledevice3.remote.core_device.hid_service import UniversalHIDServiceService
    from pymobiledevice3.remote.core_device.screen_capture_service import ScreenCaptureService
    if LOCK is None:
        LOCK = asyncio.Lock()
    async with LOCK:
        if HID is not None:
            return
        s = await CoreDeviceSession().__aenter__()
        RSD = s.rsd
        # iOS 27 实测：不需要 mediastream 鉴权闸门（该流在有通话/占麦时会报 9022），
        # 直接开 universalhidservice 即可把 HID 报告送到 UIKit。
        HID = await UniversalHIDServiceService(s.rsd).__aenter__()
        try:
            async with ScreenCaptureService(s.rsd) as sc:
                r = await sc.capture_screenshot()
                img = r.get("image") or b""
                w, h = png_size(img)
                if w and h:
                    STATE["w"], STATE["h"] = w, h
                    STATE["ts"] = time.time()
        except Exception as e:
            log("shot-for-size failed: %r" % e)
        try:
            KB_SID = await HID.create_keyboard_service()
            log("keyboard service id=%s" % KB_SID)
        except Exception as e:
            KB_SID = 512
            log("create_keyboard_service failed: %r" % e)


def png_size(b):
    if len(b) > 24 and b[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", b[16:24])
        return w, h
    return 0, 0


def log(msg):
    try:
        with open(LOG, "a") as f:
            f.write("%s %s\n" % (time.strftime("%H:%M:%S"), msg))
    except Exception:
        pass


# ---------------- commands ----------------
async def cmd_shot(req):
    from pymobiledevice3.remote.core_device.screen_capture_service import ScreenCaptureService
    await ensure_session()
    async with ScreenCaptureService(RSD) as sc:
        r = await sc.capture_screenshot()
        img = r.get("image") or b""
    os.makedirs(SHOTS, exist_ok=True)
    out = req.get("out") or os.path.join(SHOTS, "shot_%d.png" % int(time.time()))
    with open(out, "wb") as f:
        f.write(img)
    w, h = png_size(img)
    if w and h:
        STATE["w"], STATE["h"] = w, h
    return {"ok": True, "path": out, "w": w, "h": h, "bytes": len(img)}


async def cmd_tap(req):
    from pymobiledevice3.remote.core_device import hid_service as H
    await ensure_session()
    w, h = STATE["w"], STATE["h"]
    x, y = req["x"], req["y"]
    if not req.get("norm"):
        x, y = norm(x, w), norm(y, h)
    hold = float(req.get("hold", 0.06))
    sid = H.DIGITIZER_SURFACE_MAIN_TOUCHSCREEN
    await HID.send_touchscreen(H.TOUCHSCREEN_STATE_CONTACT, x, y, service_id=sid)
    await asyncio.sleep(hold)
    await HID.send_touchscreen(H.TOUCHSCREEN_STATE_RELEASE, x, y, service_id=sid)
    return {"ok": True, "hid": [x, y], "hold": hold}


async def cmd_swipe(req):
    from pymobiledevice3.remote.core_device import hid_service as H
    await ensure_session()
    w, h = STATE["w"], STATE["h"]
    nx = (lambda v: v) if req.get("norm") else (lambda v: norm(v, w))
    ny = (lambda v: v) if req.get("norm") else (lambda v: norm(v, h))
    x1, y1, x2, y2 = nx(req["x1"]), ny(req["y1"]), nx(req["x2"]), ny(req["y2"])
    dur = float(req.get("duration", 0.35))
    steps = max(int(req.get("steps", 24)), 2)
    sid = H.DIGITIZER_SURFACE_MAIN_TOUCHSCREEN
    for i in range(steps + 1):
        t = i / steps
        cx = int(round(x1 + (x2 - x1) * t))
        cy = int(round(y1 + (y2 - y1) * t))
        await HID.send_touchscreen(H.TOUCHSCREEN_STATE_CONTACT, cx, cy, service_id=sid)
        await asyncio.sleep(dur / steps)
    await HID.send_touchscreen(H.TOUCHSCREEN_STATE_RELEASE, x2, y2, service_id=sid)
    return {"ok": True, "from": [x1, y1], "to": [x2, y2], "dur": dur, "steps": steps}


async def cmd_hold(req):
    return await cmd_tap({"x": req["x"], "y": req["y"], "hold": req.get("duration", 0.9),
                          "norm": req.get("norm", False)})


async def cmd_multi(req):
    from pymobiledevice3.remote.core_device import hid_service as H
    from pymobiledevice3.remote.core_device.hid_service import TouchscreenContact
    await ensure_session()
    w, h = STATE["w"], STATE["h"]
    pts = req["points"]
    ids = []
    for i, (px, py) in enumerate(pts):
        ids.append(TouchscreenContact(i, norm(px, w) if not req.get("norm") else px,
                                      norm(py, h) if not req.get("norm") else py, True))
    sid = H.DIGITIZER_SURFACE_MAIN_TOUCHSCREEN
    await HID.send_multitouch(ids, service_id=sid)
    await asyncio.sleep(float(req.get("hold", 0.08)))
    up = [TouchscreenContact(c.identity, c.x, c.y, False) for c in ids]
    await HID.send_multitouch(up, service_id=sid)
    return {"ok": True, "n": len(ids)}


async def cmd_key(req):
    await ensure_session()
    text = req.get("text", "")
    delay = float(req.get("delay", 0.03))
    sent, skipped = 0, ""
    for ch in text:
        usage, shift = char_to_key(ch)
        if usage is None:
            skipped += ch
            continue
        keys = [usage] + ([SHIFT] if shift else [])
        await HID.send_keyboard(KB_SID, keys)
        await asyncio.sleep(delay)
        await HID.send_keyboard(KB_SID, [])
        await asyncio.sleep(delay)
        sent += 1
    return {"ok": True, "sent": sent, "skipped": skipped}


async def cmd_press(req):
    from pymobiledevice3.remote.core_device import hid_service as H
    await ensure_session()
    name = req.get("name", "home")
    table = {"home": (0x0C, 0x40), "lock": (0x0C, 0x30), "volumeup": (0x0C, 0xE9),
             "volumedown": (0x0C, 0xEA), "capture": (0x0C, 0x28)}
    page, code = table.get(name, table["home"])
    ind = H.IndigoHIDService(RSD)
    await ind.__aenter__()
    try:
        await ind.send_button(page, code, H.HID_BUTTON_STATE_DOWN)
        await asyncio.sleep(float(req.get("hold", 0.08)))
        await ind.send_button(page, code, H.HID_BUTTON_STATE_UP)
    finally:
        await ind.__aexit__(None, None, None)
    return {"ok": True, "button": name}


async def cmd_launch(req):
    from pymobiledevice3.remote.core_device.app_service import AppServiceService
    await ensure_session()
    async with AppServiceService(RSD) as a:
        r = await a.launch_application(req["bundle"], kill_existing=not req.get("no_kill"))
    return {"ok": True, "res": {k: str(v) for k, v in (r or {}).items()}}


async def cmd_pinch(req):
    from pymobiledevice3.remote.core_device import hid_service as H
    await ensure_session()
    w, h = STATE["w"], STATE["h"]
    f = (lambda v, t: v) if req.get("norm") else (lambda v, t: norm(v, t))
    cx, cy = f(req["cx"], w), f(req["cy"], h)
    d1, d2 = f(req["d1"], w), f(req["d2"], w)
    dur = float(req.get("duration", 0.4))
    steps = max(int(req.get("steps", 18)), 2)
    paths = [(cx - d1, cy, cx - d2, cy), (cx + d1, cy, cx + d2, cy)]
    await HID.multi_drag(paths, steps=steps, duration=dur,
                         service_id=H.DIGITIZER_SURFACE_MAIN_TOUCHSCREEN)
    return {"ok": True, "center": [cx, cy], "d": [d1, d2], "dur": dur}


HANDLERS = {
    "shot": cmd_shot, "tap": cmd_tap, "swipe": cmd_swipe, "hold": cmd_hold,
    "multi": cmd_multi, "pinch": cmd_pinch, "key": cmd_key, "press": cmd_press, "launch": cmd_launch,
}

READY = {"v": False}


async def handle(req):
    cmd = req.get("cmd")
    if cmd == "ping":
        return {"ok": True, "ready": READY["v"], "w": STATE["w"], "h": STATE["h"],
                "kb": KB_SID, "pid": os.getpid()}
    if cmd == "info":
        await ensure_session()
        return {"ok": True, "w": STATE["w"], "h": STATE["h"], "kb": KB_SID}
    if cmd == "stop":
        asyncio.get_event_loop().call_later(0.2, lambda: os._exit(0))
        return {"ok": True, "stopping": True}
    fn = HANDLERS.get(cmd)
    if not fn:
        return {"ok": False, "err": "unknown cmd %r" % cmd}
    t0 = time.time()
    try:
        r = await fn(req)
        r["ms"] = int((time.time() - t0) * 1000)
        return r
    except Exception as e:
        log("ERR %s: %r" % (cmd, e))
        return {"ok": False, "err": repr(e), "ms": int((time.time() - t0) * 1000)}


async def serve():
    os.makedirs(os.path.dirname(SOCK), mode=0o700, exist_ok=True)
    if os.path.exists(SOCK):
        os.unlink(SOCK)

    async def on_conn(reader, writer):
        try:
            line = await reader.readline()
            if not line:
                return
            req = json.loads(line.decode())
            if req.get("cmd") not in ("ping", "stop"):
                if not READY["v"]:
                    try:
                        await ensure_session()
                        READY["v"] = True
                    except Exception as e:
                        writer.write((json.dumps({"ok": False, "err": "session: %r" % e}) + "\n").encode())
                        await writer.drain()
                        return
            res = await handle(req)
            writer.write((json.dumps(res, ensure_ascii=False) + "\n").encode())
            await writer.drain()
        except Exception as e:
            log("conn err %r" % e)
        finally:
            try:
                writer.close()
            except Exception:
                pass

    os.makedirs(os.path.dirname(SOCK), mode=0o700, exist_ok=True)
    server = await asyncio.start_unix_server(on_conn, path=SOCK)
    os.chmod(SOCK, 0o600)
    log("daemon listening %s pid=%d" % (SOCK, os.getpid()))
    print("READY", flush=True)
    # 后台预热会话
    async def warm():
        try:
            await ensure_session()
            READY["v"] = True
            log("session warm, screen %dx%d" % (STATE["w"], STATE["h"]))
        except Exception as e:
            log("warm failed %r" % e)
    asyncio.ensure_future(warm())
    async with server:
        await asyncio.Future()


# ---------------- client ----------------
def call(req, timeout=90):
    import socket as pysock
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            s = pysock.socket(pysock.AF_UNIX, pysock.SOCK_STREAM)
            s.settimeout(60)
            s.connect(SOCK)
            s.sendall((json.dumps(req, ensure_ascii=False) + "\n").encode())
            buf = b""
            while True:
                ch = s.recv(65536)
                if not ch:
                    break
                buf += ch
                if buf.endswith(b"\n"):
                    break
            s.close()
            return json.loads(buf.decode().strip())
        except (FileNotFoundError, ConnectionRefusedError, pysock.timeout) as e:
            last = e
            time.sleep(0.5)
    return {"ok": False, "err": "daemon unreachable: %r" % last}


def ensure_daemon():
    import socket as pysock
    try:
        s = pysock.socket(pysock.AF_UNIX, pysock.SOCK_STREAM)
        s.connect(SOCK)
        s.close()
        return
    except Exception:
        pass
    if os.path.exists(SOCK):
        try:
            os.unlink(SOCK)
        except Exception:
            pass
    import subprocess
    lf = open(LOG, "a")
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "serve"],
                     stdout=lf, stderr=lf, stdin=subprocess.DEVNULL,
                     start_new_session=True)
    for _ in range(120):
        if os.path.exists(SOCK):
            return
        time.sleep(0.5)


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return
    cmd = args[0]
    if cmd == "serve":
        asyncio.run(serve())
        return
    req = {"cmd": cmd}
    i = 1
    if cmd in ("tap", "hold"):
        req["x"], req["y"] = float(args[1]), float(args[2])
        i = 3
        if "--pt" in args:
            req["norm"] = False
    elif cmd == "swipe":
        req.update(x1=float(args[1]), y1=float(args[2]), x2=float(args[3]), y2=float(args[4]))
        i = 5
    elif cmd == "multi":
        pts = []
        for a in args[1:]:
            if a.startswith("-"):
                break
            x, y = a.split(",")
            pts.append((float(x), float(y)))
            i += 1
        req["points"] = pts
    elif cmd == "pinch":
        req.update(cx=float(args[1]), cy=float(args[2]), d1=float(args[3]), d2=float(args[4]))
        i = 5
    elif cmd == "key":
        req["text"] = " ".join(a for a in args[1:] if not a.startswith("--"))
        i = len(args)
    elif cmd == "press":
        req["name"] = args[1]
        i = 2
    elif cmd == "launch":
        req["bundle"] = args[1]
        i = 2
    elif cmd == "shot":
        if len(args) > 1 and not args[1].startswith("-"):
            req["out"] = args[1]
            i = 2

    while i < len(args):
        a = args[i]
        if a in ("--duration", "-d"):
            req["duration"] = float(args[i + 1]); i += 2
        elif a == "--hold":
            req["hold"] = float(args[i + 1]); i += 2
        elif a in ("--steps", "-s"):
            req["steps"] = int(args[i + 1]); i += 2
        elif a == "--delay":
            req["delay"] = float(args[i + 1]); i += 2
        elif a == "--norm":
            req["norm"] = True; i += 1
        elif a == "--no-kill":
            req["no_kill"] = True; i += 1
        else:
            i += 1

    ensure_daemon()
    t0 = time.time()
    res = call(req, timeout=180)
    if cmd not in ("stop",):
        res.setdefault("total_ms", int((time.time() - t0) * 1000))
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

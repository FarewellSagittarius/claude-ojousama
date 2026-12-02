# USB-serial bridge between the M5StickC PLUS2 "Hardware Buddy" and the pet (spawned by app/buddy.js).
# The stick is paired with Claude Desktop over BLE; the claude-ojousama firmware mirrors permission
# prompts to USB serial ("@prompt {...}", "@clear {...}", "@state {...}") and accepts "!perm <id> once|deny".
# stdout: one JSON object per line  {"t": "prompt"|"clear"|"state"|"ack"|"stale"|"decided"|"port", ...}
# stdin:  raw lines to write to the stick (e.g. "!perm req_abc once")
# Needs pyserial. Port: env CLAUDE_PET_BUDDY_PORT, else USB-UART bridges (WCH / Silicon Labs) answering "!ping".
import json, os, sys, threading, time

import serial
from serial.tools import list_ports

VIDS = {0x1A86, 0x10C4}          # WCH CH9102 (PLUS2), Silicon Labs CP210x
for _s in (sys.stdin, sys.stdout):  # pipes default to the ANSI code page on Windows
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass
lock = threading.Lock()
port = None


def emit(obj):
    with lock:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        sys.stdout.flush()


def open_port(dev):
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = dev, 115200, 0.3
    s.dtr = False                 # opening with DTR/RTS asserted would reset the ESP32
    s.rts = False
    s.open()
    return s


def probe(dev):
    try:
        s = open_port(dev)
    except Exception:
        return None
    try:
        time.sleep(0.2)
        s.reset_input_buffer()
        s.write(b"!ping\n")
        end = time.time() + 2.5
        while time.time() < end:
            line = s.readline()
            if line.strip() == b"@pong" or line.startswith(b"@state"):
                return s
        s.close()
    except Exception:
        try: s.close()
        except Exception: pass
    return None


def find():
    want = os.environ.get("CLAUDE_PET_BUDDY_PORT")
    devs = [want] if want else [p.device for p in list_ports.comports() if p.vid in VIDS]
    for d in devs:
        s = probe(d)
        if s:
            return s
    return None


def stdin_loop():
    global port
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        s = port
        if s is None:
            emit({"t": "error", "msg": "no buddy port", "line": line})
            continue
        try:
            s.write((line + "\n").encode("utf-8"))
        except Exception as e:
            emit({"t": "error", "msg": str(e)})
    os._exit(0)                   # parent went away


def main():
    global port
    threading.Thread(target=stdin_loop, daemon=True).start()
    while True:
        s = find()
        if not s:
            emit({"t": "port", "connected": False})
            time.sleep(5)
            continue
        port = s
        emit({"t": "port", "connected": True, "dev": s.port})
        last = time.time()
        try:
            while True:
                raw = s.readline()
                if raw:
                    last = time.time()
                    line = raw.decode("utf-8", "replace").strip()
                    if line.startswith("@"):
                        kind, _, rest = line[1:].partition(" ")
                        try:
                            obj = json.loads(rest) if rest else {}
                        except ValueError:
                            continue
                        if isinstance(obj, dict):
                            obj["t"] = kind
                            emit(obj)
                    elif line.startswith('{"cmd":"permission"'):
                        try:
                            obj = json.loads(line)
                            emit({"t": "decided", "id": obj.get("id"), "decision": obj.get("decision")})
                        except ValueError:
                            pass
                elif time.time() - last > 30:    # firmware sends @state every 10 s
                    raise IOError("buddy silent for 30 s")
        except Exception as e:
            emit({"t": "port", "connected": False, "error": str(e)})
            port = None
            try: s.close()
            except Exception: pass
            time.sleep(2)


if __name__ == "__main__":
    main()

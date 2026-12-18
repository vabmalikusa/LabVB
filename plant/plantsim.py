#!/usr/bin/env python3
"""plantsim.py - simulated bottling-plant devices for the ZTB segmentation lab.

Python 3 standard library only. Runs inside each lab container.

  plantsim.py install                 read /etc/plantsim/inventory.csv, find this host's row,
                                      write and start the systemd services for its role
  plantsim.py modbus-server [--port 502]
  plantsim.py modbus-poll --targets HOST[,HOST] [--interval 5]
  plantsim.py listen --port N --banner TEXT       (plain TCP service, e.g. OPC UA 4840, JetDirect 9100)
  plantsim.py http --port N --text TEXT           (tiny web page, e.g. PLC config, camera, dashboard)
  plantsim.py poll --target HOST:PORT [--interval 30] [--http]
  plantsim.py cloud --url URL [--interval 60]

Targets may be hostnames from the inventory; they are resolved to the inventory IP.
Pollers log only when a target changes between reachable and unreachable, so the
journal shows exactly when a ZTB rule starts or stops a flow:
  journalctl -u 'plantsim-*' -f
"""
import argparse
import csv
import os
import socket
import socketserver
import struct
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

INVENTORY = "/etc/plantsim/inventory.csv"
UNIT_DIR = "/etc/systemd/system"
SELF = "/usr/local/bin/plantsim.py"


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def load_inventory(path=INVENTORY):
    with open(path, newline="") as fh:
        return [{k.strip(): (v or "").strip() for k, v in row.items()} for row in csv.DictReader(fh)]


def resolve(name, inv=None):
    """Hostname from the inventory -> its IP; anything else is returned unchanged."""
    try:
        inv = inv if inv is not None else load_inventory()
    except OSError:
        return name
    for row in inv:
        if row["hostname"] == name:
            return row["ip"]
    return name


# ------------------------------------------------------------------ Modbus TCP
REGS = [0] * 100  # holding registers 0-99, shared by all client threads
REGS_LOCK = threading.Lock()


def tick_registers():
    """Make the 'process' move: counters, a fill level and a temperature."""
    n = 0
    while True:
        with REGS_LOCK:
            REGS[0] = (REGS[0] + 1) & 0xFFFF          # bottles counted
            REGS[1] = 500 + (n % 50)                  # fill level, tenths of ml
            REGS[2] = 180 + (n % 7)                   # temperature, tenths of C
            REGS[3] = 1                               # line running
        n += 1
        time.sleep(1)


class ModbusHandler(socketserver.BaseRequestHandler):
    def handle(self):
        sock = self.request
        sock.settimeout(60)
        while True:
            try:
                head = self._recv(7)
            except (OSError, ConnectionError):
                return
            if head is None:
                return
            tid, pid, length, unit = struct.unpack(">HHHB", head)
            try:
                pdu = self._recv(length - 1)
            except (OSError, ConnectionError):
                return
            if pdu is None or pid != 0 or not pdu:
                return
            reply = self.process(pdu)
            sock.sendall(struct.pack(">HHHB", tid, 0, len(reply) + 1, unit) + reply)

    def _recv(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.request.recv(n - len(buf))
            if not chunk:
                return None
            buf += chunk
        return buf

    @staticmethod
    def process(pdu):
        fc = pdu[0]
        try:
            if fc in (3, 4):                          # read holding / input registers
                addr, qty = struct.unpack(">HH", pdu[1:5])
                if qty < 1 or qty > 125 or addr + qty > len(REGS):
                    return bytes([fc | 0x80, 2])
                with REGS_LOCK:
                    vals = REGS[addr:addr + qty]
                return bytes([fc, qty * 2]) + struct.pack(">%dH" % qty, *vals)
            if fc == 6:                               # write single register
                addr, val = struct.unpack(">HH", pdu[1:5])
                if addr >= len(REGS):
                    return bytes([fc | 0x80, 2])
                with REGS_LOCK:
                    REGS[addr] = val
                return pdu[:5]
            if fc == 16:                              # write multiple registers
                addr, qty, nbytes = struct.unpack(">HHB", pdu[1:6])
                vals = struct.unpack(">%dH" % qty, pdu[6:6 + nbytes])
                if addr + qty > len(REGS):
                    return bytes([fc | 0x80, 2])
                with REGS_LOCK:
                    REGS[addr:addr + qty] = vals
                return pdu[:5]
        except struct.error:
            return bytes([fc | 0x80, 3])
        return bytes([fc | 0x80, 1])                  # illegal function


class ThreadingTCP(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def cmd_modbus_server(a):
    threading.Thread(target=tick_registers, daemon=True).start()
    log(f"Modbus TCP server on port {a.port}")
    ThreadingTCP(("0.0.0.0", a.port), ModbusHandler).serve_forever()


def modbus_read(ip, port=502, unit=1, addr=0, qty=4, timeout=3):
    with socket.create_connection((ip, port), timeout=timeout) as s:
        s.settimeout(timeout)
        s.sendall(struct.pack(">HHHBBHH", 1, 0, 6, unit, 3, addr, qty))
        data = s.recv(256)
    if len(data) < 9 or data[7] != 3:
        raise OSError("bad Modbus reply")
    return struct.unpack(">%dH" % qty, data[9:9 + qty * 2])


class StateLog:
    """Log a target only when it flips between reachable and unreachable."""

    def __init__(self):
        self.state = {}

    def report(self, target, ok, detail=""):
        if self.state.get(target) != ok:
            self.state[target] = ok
            log(f"{target}: {'REACHABLE' if ok else 'BLOCKED/DOWN'} {detail}".rstrip())


def cmd_modbus_poll(a):
    try:
        inv = load_inventory()
    except OSError:
        inv = []
    targets = [(t, resolve(t, inv)) for t in a.targets.split(",") if t]
    st = StateLog()
    log(f"polling {', '.join(t for t, _ in targets)} every {a.interval}s on Modbus {a.port}")
    while True:
        for name, ip in targets:
            try:
                regs = modbus_read(ip, a.port)
                st.report(name, True, f"bottles={regs[0]} fill={regs[1] / 10}ml")
            except OSError as e:
                st.report(name, False, f"({e.__class__.__name__})")
        time.sleep(a.interval)


# ------------------------------------------------------------------ generic services
class BannerHandler(socketserver.BaseRequestHandler):
    banner = b"plantsim\n"

    def handle(self):
        try:
            self.request.sendall(self.banner)
            self.request.settimeout(5)
            self.request.recv(1024)
        except OSError:
            pass


def cmd_listen(a):
    handler = type("H", (BannerHandler,), {"banner": (a.banner + "\n").encode()})
    log(f"TCP service '{a.banner}' on port {a.port}")
    ThreadingTCP(("0.0.0.0", a.port), handler).serve_forever()


def cmd_http(a):
    body = f"<html><body><h1>{a.text}</h1><p>{socket.gethostname()}</p></body></html>\n".encode()

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    log(f"HTTP '{a.text}' on port {a.port}")
    ThreadingHTTPServer(("0.0.0.0", a.port), H).serve_forever()


def cmd_poll(a):
    name, port = a.target.rsplit(":", 1)
    ip, port = resolve(name), int(port)
    st = StateLog()
    log(f"polling {name}:{port} every {a.interval}s")
    while True:
        try:
            if a.http:
                urllib.request.urlopen(f"http://{ip}:{port}/", timeout=4).read(64)
            else:
                with socket.create_connection((ip, port), timeout=4) as s:
                    s.settimeout(4)
                    s.recv(64)
            st.report(f"{name}:{port}", True)
        except OSError as e:
            st.report(f"{name}:{port}", False, f"({e.__class__.__name__})")
        time.sleep(a.interval)


def cmd_cloud(a):
    st = StateLog()
    log(f"calling {a.url} every {a.interval}s")
    while True:
        try:
            urllib.request.urlopen(a.url, timeout=8).read(64)
            st.report(a.url, True)
        except Exception as e:  # noqa: BLE001 - any failure means the flow is down
            st.report(a.url, False, f"({e.__class__.__name__})")
        time.sleep(a.interval)


# ------------------------------------------------------------------ install
def services_for(row, inv):
    """Role -> {unit-name: plantsim arguments}."""
    role, line = row["role"], row["line"]
    plcs_all = [r["hostname"] for r in inv if r["role"] == "PLC"]
    plcs_line = [r["hostname"] for r in inv if r["role"] == "PLC" and r["line"] == line]
    scada = next((r["hostname"] for r in inv if r["role"] == "SCADA"), None)
    hist = next((r["hostname"] for r in inv if r["role"] == "HISTORIAN"), None)
    printer = next((r["hostname"] for r in inv if r["role"] == "PRINTER"), None)
    s = {}
    if role == "PLC":
        s["modbus"] = "modbus-server --port 502"
        s["web"] = "http --port 80 --text 'PLC web configuration'"
    elif role == "HMI":
        s["poll-plcs"] = f"modbus-poll --targets {','.join(plcs_line)} --interval 5"
        s["web"] = f"http --port 80 --text 'HMI panel line {line}'"
    elif role == "SCADA":
        s["poll-plcs"] = f"modbus-poll --targets {','.join(plcs_all)} --interval 10"
        s["opcua"] = "listen --port 4840 --banner 'OPC UA server (sim)'"
    elif role == "HISTORIAN":
        s["web"] = "http --port 443 --text 'Plant historian dashboard'"
        if scada:
            s["pull-scada"] = f"poll --target {scada}:4840 --interval 30"
    elif role == "CAMERA":
        s["web"] = "http --port 80 --text 'Camera live stream'"
        s["cloud"] = "cloud --url https://www.example.com/ --interval 60"
    elif role == "PRINTER":
        s["jetdirect"] = "listen --port 9100 --banner 'JetDirect label printer'"
    elif role == "IT-USER":
        if hist:
            s["dashboard"] = f"poll --target {hist}:443 --interval 60 --http"
        if printer:
            s["print"] = f"poll --target {printer}:9100 --interval 300"
    # ENGWS runs nothing on its own: it is the jump box you test from.
    return s


UNIT = """[Unit]
Description=plantsim {name} ({role})
After=network-online.target
Wants=network-online.target

[Service]
ExecStart=/usr/bin/python3 {self} {args}
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
"""


def cmd_install(a):
    inv = load_inventory(a.inventory)
    host = a.host or socket.gethostname()
    row = next((r for r in inv if r["hostname"] == host), None)
    if row is None:
        sys.exit(f"{host} is not in {a.inventory}")
    for old in os.listdir(UNIT_DIR):
        if old.startswith("plantsim-") and old.endswith(".service"):
            subprocess.call(["systemctl", "disable", "--now", old], stderr=subprocess.DEVNULL)
            os.remove(os.path.join(UNIT_DIR, old))
    names = []
    for name, args in services_for(row, inv).items():
        unit = f"plantsim-{name}.service"
        with open(os.path.join(UNIT_DIR, unit), "w") as fh:
            fh.write(UNIT.format(name=name, role=row["role"], self=SELF, args=args))
        names.append(unit)
    subprocess.check_call(["systemctl", "daemon-reload"])
    if names:
        subprocess.check_call(["systemctl", "enable", "--now", *names])
    print(f"{host} ({row['role']}): {', '.join(names) or 'no services (test host)'}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    x = sub.add_parser("install"); x.add_argument("--inventory", default=INVENTORY); x.add_argument("--host")
    x.set_defaults(fn=cmd_install)
    x = sub.add_parser("modbus-server"); x.add_argument("--port", type=int, default=502)
    x.set_defaults(fn=cmd_modbus_server)
    x = sub.add_parser("modbus-poll"); x.add_argument("--targets", required=True)
    x.add_argument("--interval", type=float, default=5); x.add_argument("--port", type=int, default=502)
    x.set_defaults(fn=cmd_modbus_poll)
    x = sub.add_parser("listen"); x.add_argument("--port", type=int, required=True)
    x.add_argument("--banner", default="plantsim"); x.set_defaults(fn=cmd_listen)
    x = sub.add_parser("http"); x.add_argument("--port", type=int, required=True)
    x.add_argument("--text", default="plantsim"); x.set_defaults(fn=cmd_http)
    x = sub.add_parser("poll"); x.add_argument("--target", required=True)
    x.add_argument("--interval", type=float, default=30); x.add_argument("--http", action="store_true")
    x.set_defaults(fn=cmd_poll)
    x = sub.add_parser("cloud"); x.add_argument("--url", required=True)
    x.add_argument("--interval", type=float, default=60); x.set_defaults(fn=cmd_cloud)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()

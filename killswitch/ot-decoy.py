#!/usr/bin/env python3
"""OT decoy sensor.

Sits in the plant's OT VLAN looking like one more controller. Nothing
legitimate ever talks to it, so any connection to one of its ports (SSH,
Telnet, HTTP, SMB, Modbus, RDP, EtherNet/IP) is treated as an attacker
probing the plant. It then reports the touch to the kill-switch guard, which
flips the site's Ransomware Kill Switch.

Settings come from the environment (/etc/ot-decoy.env):
  KS_GUARD_URL   http://<guard>:8090/trigger
  KS_TOKEN       shared token for the guard
  KS_SITE        site name the guard knows (e.g. STL01)
  DECOY_PORTS    comma list, default 22,23,80,445,502,3389,44818
  DECOY_IGNORE   comma list of source IPs never reported (e.g. a scanner you run)
  DECOY_REPEAT_SECONDS  report the same source again after this long (default 30)
"""
import json
import logging
import os
import selectors
import socket
import threading
import time
import urllib.request

log = logging.getLogger("ot-decoy")
GUARD = os.environ["KS_GUARD_URL"]
TOKEN = os.environ["KS_TOKEN"]
SITE = os.environ.get("KS_SITE", "STL01")
PORTS = [int(p) for p in os.environ.get("DECOY_PORTS", "22,23,80,445,502,3389,44818").split(",") if p]
IGNORE = {s.strip() for s in os.environ.get("DECOY_IGNORE", "").split(",") if s.strip()}
REPEAT = int(os.environ.get("DECOY_REPEAT_SECONDS", "30"))
HOST = socket.gethostname()
BANNER = {22: b"SSH-2.0-OpenSSH_7.4\r\n", 23: b"\r\nPLC-5 login: ", 80: b"HTTP/1.0 401 Unauthorized\r\n\r\n"}
_last = {}
_lock = threading.Lock()


def report(src, port):
    with _lock:
        if src in IGNORE or time.time() - _last.get(src, 0) < REPEAT:
            return
        _last[src] = time.time()
    ev = {"site": SITE, "source": "decoy", "attacker": src, "port": port,
          "reason": f"{src} connected to decoy {HOST} on tcp/{port}"}
    req = urllib.request.Request(GUARD, data=json.dumps(ev).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-KS-Token": TOKEN})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            res = json.loads(r.read() or b"{}")
        log.warning("reported %s tcp/%s -> %s %s (%d ms)", src, port, res.get("action"),
                    res.get("note"), (time.time() - t0) * 1000)
    except Exception as e:  # noqa: BLE001 - keep listening whatever happens
        log.error("report %s tcp/%s failed: %s", src, port, e)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    sel = selectors.DefaultSelector()
    for p in PORTS:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", p))
        s.listen(16)
        s.setblocking(False)
        sel.register(s, selectors.EVENT_READ, p)
    log.info("decoy %s listening on %s, reporting to %s as site %s", HOST, PORTS, GUARD, SITE)
    while True:
        for key, _ in sel.select():
            try:
                conn, (src, _sport) = key.fileobj.accept()
            except OSError:
                continue
            port = key.data
            log.warning("touch from %s on tcp/%s", src, port)
            try:
                conn.settimeout(1)
                if port in BANNER:
                    conn.sendall(BANNER[port])
                time.sleep(0.2)
            except OSError:
                pass
            finally:
                conn.close()
            threading.Thread(target=report, args=(src, port), daemon=True).start()


if __name__ == "__main__":
    main()

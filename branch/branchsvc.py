#!/usr/bin/env python3
"""Branch/DC service simulator for the ZTB lab.  One file, one role per container.

DC roles:   printsrv  (IPP-style 631: POST /print?printer=IP  -> pushes job to printer:9100)
            nvr       (RTSP-style 554 ingest from cameras, HTTP 8080 /cams/<name> = seen in 60 s)
            callmgr   (SIP 5060 UDP+TCP registrar, HTTP 8080 /phones/<name>)
            apps      (HTTP 80, page chosen by Host header: hr / finance / anything)
Branch roles: campush  (camera streams to NVR every 10 s)
              phone     (REGISTER to call manager every 20 s, UDP and TCP)
"""
import json, socket, socketserver, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

ROLE = sys.argv[1]
ARG = sys.argv[2] if len(sys.argv) > 2 else ""
NAME = socket.gethostname()
SEEN = {}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def http(port, handler):
    ThreadingHTTPServer.allow_reuse_address = True
    ThreadingHTTPServer(("0.0.0.0", port), handler).serve_forever()


def reply(h, code, obj, ctype="application/json"):
    body = (json.dumps(obj) if ctype == "application/json" else obj).encode()
    h.send_response(code)
    h.send_header("Content-Type", ctype)
    h.send_header("Content-Length", str(len(body)))
    h.end_headers()
    h.wfile.write(body)


class SeenHTTP(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        parts = self.path.strip("/").split("/")
        if len(parts) == 2 and parts[1] in SEEN and time.time() - SEEN[parts[1]][0] < 60:
            return reply(self, 200, {"name": parts[1], "from": SEEN[parts[1]][1], "age_s": int(time.time() - SEEN[parts[1]][0])})
        if len(parts) == 2:
            return reply(self, 404, {"name": parts[1], "seen": False})
        reply(self, 200, {k: {"from": v[1], "age_s": int(time.time() - v[0])} for k, v in SEEN.items()})


class TCPIngest(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(5)
        try:
            data = self.request.recv(2048).decode(errors="replace")
        except Exception:
            data = ""
        src = self.client_address[0]
        first = data.splitlines()[0] if data else ""
        who = first.split()[1] if len(first.split()) > 1 else src
        if ROLE == "nvr":
            SEEN[who] = (time.time(), src)
            self.request.sendall(b"RTSP/1.0 200 OK\r\nServer: dc1-nvr\r\n\r\n")
        elif ROLE == "callmgr":
            SEEN[who] = (time.time(), src)
            self.request.sendall(b"SIP/2.0 200 OK\r\nServer: dc1-callmgr\r\nContent-Length: 0\r\n\r\n")
        log("tcp", src, first[:60])


def tcp(port):
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    socketserver.ThreadingTCPServer(("0.0.0.0", port), TCPIngest).serve_forever()


def sip_udp():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("0.0.0.0", 5060))
    while True:
        data, addr = s.recvfrom(2048)
        first = data.decode(errors="replace").splitlines()[0] if data else ""
        who = first.split()[1] if len(first.split()) > 1 else addr[0]
        SEEN[who] = (time.time(), addr[0] + " udp")
        s.sendto(b"SIP/2.0 200 OK\r\nServer: dc1-callmgr\r\nContent-Length: 0\r\n\r\n", addr)


class PrintHTTP(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        reply(self, 200, "<h1>DC1 print server</h1><p>Queues: STL-LABEL-01 (10.10.50.102), DAL-LABEL-01</p>"
                         "<pre>" + "\n".join(PRINTLOG[-20:]) + "</pre>", "text/html")

    def do_POST(self):
        q = parse_qs(urlparse(self.path).query)
        printer = q.get("printer", [""])[0]
        n = int(self.headers.get("Content-Length") or 0)
        job = self.rfile.read(n) if n else b"^XA^FO50,50^ADN,36,20^FDZTB lab label^FS^XZ"
        t0 = time.time()
        try:
            with socket.create_connection((printer, 9100), timeout=6) as c:
                c.sendall(job)
            ok, err = True, ""
        except Exception as e:
            ok, err = False, str(e)
        PRINTLOG.append(f"{time.strftime('%H:%M:%S')} {self.client_address[0]} -> {printer}:9100 {'OK' if ok else 'FAIL ' + err}")
        reply(self, 200 if ok else 502, {"print_server": NAME, "printer": printer, "delivered": ok,
                                         "error": err, "ms": int((time.time() - t0) * 1000)})


PRINTLOG = []

APPS = {
    "hr": ("HR Portal", "#7c3aed", "Payroll, benefits and employee records. ZPA access: St. Louis and Dallas."),
    "finance": ("Finance Portal", "#059669", "Invoices and vendor payments. ZPA access: Dallas only."),
}


class AppHTTP(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        key = host.split(".")[0]
        title, color, text = APPS.get(key, ("DC1 app server", "#334155", "Default site"))
        reply(self, 200, f"<html><body style='font-family:sans-serif;border-top:8px solid {color};padding:20px'>"
                         f"<h1>{title}</h1><p>{text}</p><p>Served by {NAME} for {self.client_address[0]}</p></body></html>",
              "text/html")


def campush(nvr):
    while True:
        try:
            with socket.create_connection((nvr, 554), timeout=5) as c:
                c.sendall(f"ANNOUNCE {NAME} RTSP/1.0\r\nCSeq: 1\r\n\r\n".encode())
                c.recv(256)
            log("stream ok", nvr)
        except Exception as e:
            log("stream fail", nvr, e)
        time.sleep(10)


def phone(cm):
    msg = f"REGISTER {NAME} SIP/2.0\r\nVia: SIP/2.0/UDP {NAME}\r\nFrom: <sip:{NAME}@vbztbranch.us>\r\nContent-Length: 0\r\n\r\n".encode()
    while True:
        try:
            u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            u.settimeout(4)
            u.sendto(msg, (cm, 5060))
            u.recv(256)
            log("register udp ok", cm)
        except Exception as e:
            log("register udp fail", cm, e)
        try:
            with socket.create_connection((cm, 5060), timeout=5) as c:
                c.sendall(msg)
                c.recv(256)
        except Exception as e:
            log("register tcp fail", cm, e)
        time.sleep(20)


def bg(f, *a):
    threading.Thread(target=f, args=a, daemon=True).start()


if ROLE == "printsrv":
    http(631, PrintHTTP)
elif ROLE == "nvr":
    bg(tcp, 554)
    http(8080, SeenHTTP)
elif ROLE == "callmgr":
    bg(tcp, 5060)
    bg(sip_udp)
    http(8080, SeenHTTP)
elif ROLE == "apps":
    http(80, AppHTTP)
elif ROLE == "campush":
    campush(ARG)
elif ROLE == "phone":
    phone(ARG)
else:
    sys.exit("unknown role " + ROLE)

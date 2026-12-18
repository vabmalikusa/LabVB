#!/usr/bin/env python3
"""ztbdemo.py - live ZTB demo console for the Proxmox lab.

Runs on the Proxmox host (pve). Python 3 standard library only.
Every button in the page maps to a FIXED action defined in scenarios.json:
the browser can only name a test id, a site/level from the allow-list, or a host
from the inventory. Nothing typed in the page is ever executed.

  python3 ztbdemo.py            listen on 0.0.0.0:8088
  ZTBDEMO_PORT=9000 python3 ztbdemo.py

Tests run inside the source container with `pct exec` (locally, or over ssh to the
other Proxmox nodes), so the traffic really crosses the ZTB appliances.
"""
import json
import os
import re
import shlex
import subprocess
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
CFG_PATH = os.path.join(HERE, "scenarios.json")
PORT = int(os.environ.get("ZTBDEMO_PORT", "8088"))
KSCALL = "/root/ks/kscall.sh"
PSEBYTES = os.path.join(HERE, "psebytes.sh")
LOG = os.path.join(HERE, "demo-log.jsonl")

CFG = json.load(open(CFG_PATH))
NODES = CFG["nodes"]            # node name -> ssh target or "local"
HOSTS = CFG["hosts"]            # host key -> {node, ct|vm, ...}
TESTS = {t["id"]: t for s in CFG["scenarios"] for t in s["tests"]}
KS_SITES = CFG["killswitch"]["sites"]
LEVELS = ("green", "yellow", "orange", "red")

POOL = ThreadPoolExecutor(max_workers=6)
_ip_cache = {}
_lock = threading.Lock()
JOBS = {}
KS_STATE = {}                   # site -> {"level", "since", "by_app"}


def log(event, **kw):
    kw.update(event=event, ts=time.strftime("%Y-%m-%d %H:%M:%S"))
    with _lock:
        with open(LOG, "a") as fh:
            fh.write(json.dumps(kw) + "\n")


# ------------------------------------------------------------------ execution
def node_cmd(node, argv, timeout=25):
    """Run argv on a Proxmox node; returns (rc, stdout)."""
    target = NODES[node]
    if target == "local":
        cmd = argv
    else:
        cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", target,
               " ".join(shlex.quote(a) for a in argv)]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "timeout"


def ct_sh(host, script, timeout=25):
    h = HOSTS[host]
    return node_cmd(h["node"], ["lxc-attach", "-n", str(h["ct"]), "--", "bash", "-c", script], timeout)


def host_ip(host, fresh=False):
    """Live IPv4 (with prefix) of an inventory host."""
    h = HOSTS.get(host)
    if not h:
        return host, ""
    if h.get("ip") and not h.get("ct"):
        return h["ip"], h.get("prefix", "")
    now = time.time()
    c = _ip_cache.get(host)
    if c and c[0] and not fresh and now - c[2] < 600:
        return c[0], c[1]
    rc, out = ct_sh(host, "ip -4 -o addr show dev eth0 | awk '{print $4; exit}'", 30)
    m = re.search(r"(\d+\.\d+\.\d+\.\d+)/(\d+)", out)
    ip, pfx = (m.group(1), m.group(2)) if m else (h.get("ip", ""), "")
    _ip_cache[host] = (ip, pfx, now)
    return ip, pfx


def run_test(tid):
    t = TESTS[tid]
    t0 = time.time()
    dst = t.get("to", "")
    if dst in HOSTS:
        dst = host_ip(dst)[0]
    port = t.get("port", "")
    kind = t["kind"]
    detail = ""
    q = shlex.quote

    def run_on(script, timeout=25):
        # "outside" = the Proxmox host itself, on the lab LAN in front of the ZTB WAN (stands in for the internet)
        if t["from"] == "outside":
            return node_cmd("pve", ["bash", "-c", script], timeout)
        return ct_sh(t["from"], script, timeout)
    if kind == "tcp":
        rc, out = run_on(f"timeout 6 bash -c 'echo > /dev/tcp/{dst}/{port}' 2>&1", 20)
        got = "ALLOW" if rc == 0 else "BLOCK"
        detail = f"tcp {dst}:{port}" + ("" if rc == 0 else (" refused/reset" if "refused" in out.lower() else " no answer"))
    elif kind == "ping":
        rc, out = run_on(f"set -o pipefail; ping -c 2 -W 2 {q(dst)} 2>&1 | tail -2", 20)
        got = "ALLOW" if rc == 0 else "BLOCK"
        m = re.search(r"= [\d.]+/([\d.]+)/", out)
        detail = f"icmp {dst}" + (f" rtt {m.group(1)} ms" if m else "")
    elif kind in ("https", "http"):
        rc, out = run_on(f"curl -s -m 8 -o /dev/null -w '%{{http_code}}' {q(dst)}", 20)
        code = out.strip()[-3:]
        got = "ALLOW" if code.isdigit() and code != "000" else "BLOCK"
        detail = f"{dst} -> HTTP {code}"
    elif kind == "dns":
        rc, out = run_on(f"timeout 6 getent hosts {q(dst)} | head -1", 15)
        ans = out.split()[0] if rc == 0 and out.strip() else ""
        got = "ALLOW" if ans else "BLOCK"
        detail = f"{dst} -> {ans or 'no answer'}"
    elif kind == "zpa":
        pth = t.get('path', '/')
        # no curl on some legacy hosts: fall back to a raw HTTP/1.0 request over bash /dev/tcp (IPv4 synthetic IP)
        raw = ("v4=$(getent ahostsv4 %s | awk '{print $1; exit}'); "
               "c=$(timeout 8 bash -c \"exec 3<>/dev/tcp/$v4/80 && printf 'GET %s HTTP/1.0\\r\\nHost: %s\\r\\n\\r\\n' >&3 && head -1 <&3\" 2>/dev/null | awk '{print $2}'); "
               "[ -n \"$c\" ] || c=000" % (q(dst), pth, dst))
        rc, out = run_on(f"a=$(timeout 6 getent hosts {q(dst)} | awk '{{print $1; exit}}'); "
                         f"if command -v curl >/dev/null; then c=$(curl -s -m 8 -o /dev/null -w '%{{http_code}}' http://{q(dst)}{pth}); else {raw}; fi; echo \"$a $c\"", 25)
        parts = out.split()
        ans = parts[0] if len(parts) > 1 else ""
        code = parts[-1] if parts else "000"
        got = "ALLOW" if code.isdigit() and code != "000" else "BLOCK"
        synthetic = ans.startswith("fc00:") or bool(re.match(r"100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.", ans))
        detail = f"{dst} -> {ans or 'no answer'}{' (ZPA synthetic IP)' if synthetic else ''} -> HTTP {code}"
    elif kind == "url":
        # ZIA URL filtering: plain HTTP so the verdict is visible without SSL inspection
        rc, out = run_on(f"c=$(curl -s -m 8 -o /tmp/zb -w '%{{http_code}}' {q(dst)}); "
                                   f"z=$(grep -ci 'zscaler' /tmp/zb 2>/dev/null); rm -f /tmp/zb; echo \"$c ${{z:-0}}\"", 25)
        parts = out.split()
        code = parts[0] if parts else "000"
        hits = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
        if code == "403" and hits:
            got, why = "BLOCK", "Zscaler block page"
        elif code.isdigit() and code != "000":
            got, why = "ALLOW", "site content"
        else:
            got, why = "BLOCK", "no answer"
        detail = f"{dst} -> HTTP {code} ({why})"
    elif kind == "egress":
        rc, out = run_on("curl -s -m 10 https://ip.zscaler.com/ | tr -s ' \\n' ' ' | "
                                   "grep -oE \"(not going through the Zscaler proxy|going through the Zscaler proxy|Zscaler Cloud: [A-Za-z ]+ ?[IVX]*)\" | head -2", 25)
        o = out.strip()
        if "not going through" in o:
            got = "DIRECT"
        elif o:
            got = "ZIA"
        else:
            got = "BLOCK"
        detail = o[:120] or "no answer"
    elif kind == "lease":
        rc, out = run_on("ip -4 -o addr show dev eth0 | awk '{print $4; exit}'; ip route show default | awk '{print $3; exit}'", 15)
        lines = out.split()
        addr = lines[0] if lines else ""
        got = "/" + addr.split("/")[1] if "/" in addr else "NONE"
        detail = f"{addr} gw {lines[1] if len(lines) > 1 else '?'}"
    elif kind == "scan":
        rc, out = run_on(f"nmap -Pn -n -T4 --max-retries 1 --host-timeout 40s --top-ports 100 {q(dst)} -oG - 2>&1 | grep -o '[0-9]*/open/' | wc -l", 60)
        o = out.strip().split()[-1] if out.strip() else ""
        nopen = int(o) if o.isdigit() else -1
        got = "BLOCK" if nopen == 0 else ("ALLOW" if nopen > 0 else "ERROR")
        detail = f"nmap top 100 ports on {dst}: {nopen if nopen >= 0 else '?'} open"
    elif kind == "ba":
        rc, out = run_on(f"curl -s -m 10 -o /dev/null -w '%{{http_code}} %{{redirect_url}}' {q(dst)}", 20)
        parts = out.split()
        code = parts[0] if parts else "000"
        loc = parts[1] if len(parts) > 1 else ""
        if code in ("301", "302", "303", "307") and re.search(r"zpa-auth|zslogin|zscaler", loc):
            got = "ZPA LOGIN"
            detail = f"HTTP {code} -> {urlparse(loc).netloc} (sign in first, no session = no access)"
        elif code.isdigit() and code != "000":
            got, detail = "OPEN", f"HTTP {code} without sign-in"
        else:
            got, detail = "BLOCK", "no answer"
    elif kind == "seenas":
        # the DC server echoes the source address it sees: proves policy-based SNAT across the routed tunnel
        rc, out = run_on(f"timeout 8 wget -qO- -T 5 http://{dst}:{port} 2>/dev/null || timeout 8 curl -s -m 5 http://{dst}:{port}", 20)
        m = re.search(r"sees you as (\S+)", out)
        seen = m.group(1) if m else ""
        got = "NAT" if seen.startswith("172.31.") else ("ORIGINAL" if seen else "BLOCK")
        detail = f"server sees source {seen}" + (" (SNAT pool 172.31.80.10-20)" if got == "NAT" else "") if seen else "no answer"
    elif kind == "snmp":
        # raw SNMPv3 engine-discovery probe: an allowed source gets a reply, anyone else gets silence (no credentials used)
        pkt = "303a020103300f02024a69020300ffe30401040201030410300e0400020100020100040004000400301204000400a00c020237f00201000201003000"
        rc, out = run_on("python3 -c \"import socket;s=socket.socket(2,2);s.settimeout(3);s.sendto(bytes.fromhex('" + pkt + "'),('" + dst + "',161))\n"
                         "try:\n print('ANSWER',len(s.recv(2048)))\nexcept Exception:\n print('SILENT')\"", 15)
        got = "ALLOW" if "ANSWER" in out else "BLOCK"
        detail = f"SNMPv3 probe udp/161 {dst}: " + ("answered" if got == "ALLOW" else "silent (source not an allowed SNMP client)")
    elif kind == "pse":
        # bytes the DC1 Private Service Edge exchanges with this site's WAN during 10 ZPA requests
        wan = t.get("wan", "")
        def pse_bytes():
            rc, out = node_cmd("pve", [PSEBYTES, wan], 20)
            m = re.search(r"(\d+)\s*$", out.strip())
            return int(m.group(1)) if rc == 0 and m else None
        b0 = pse_bytes()
        rc, out = run_on(f"n=0; for i in $(seq 10); do c=$(curl -s -m 6 -o /dev/null -w '%{{http_code}}' http://{q(dst)}/); [ \"$c\" != 000 ] && n=$((n+1)); done; echo $n", 90)
        b1 = pse_bytes()
        ok = int(out.split()[-1]) if out.split() and out.split()[-1].isdigit() else 0
        delta = (b1 - b0) if b0 is not None and b1 is not None else None
        if ok == 0:
            got, detail = "BLOCK", f"{dst}: 0/10 requests answered"
        elif delta is None:
            got, detail = "ERROR", "could not read the PSE counters (ssh rocky@192.168.1.200)"
        else:
            got = "PSE" if delta > 4000 else "PUBLIC"
            detail = (f"{ok}/10 answered; {delta/1024:.1f} KB crossed PSE DC1-Lab-PSE (192.168.1.200) from {wan}"
                      + ("" if got == "PSE" else " - only keepalives: this site's ZPA is using the public cloud"))
    elif kind == "nac":
        # NAC proof: try the flow, then read the NAC rule's hit counter (via ZTB Watch) for a change
        rname = t.get("nac_rule", "NAC-UNTRUSTED-MAC-DROP")
        def nac_hits():
            d = rules_data(fresh=True)
            for r in (d.get("sites", {}).get("STL01") or []):
                if r.get("name") == rname:
                    return int(r.get("hits") or 0)
            return None
        h0 = nac_hits()
        if port:
            rc, out = run_on(f"for i in 1 2 3; do timeout 4 bash -c 'echo > /dev/tcp/{dst}/{port}' 2>/dev/null && exit 0; done; exit 1", 25)
            what = f"tcp {dst}:{port}"
        else:
            rc, out = run_on(f"ping -c 3 -W 2 {q(dst)} >/dev/null 2>&1", 20)
            what = f"icmp {dst}"
        delta = None
        for _ in range(6):
            h1 = nac_hits()
            delta = (h1 - h0) if h0 is not None and h1 is not None else None
            if rc == 0 or (delta or 0) > 0:
                break
            time.sleep(3)
        if rc == 0:
            got, detail = "ALLOW", f"{what} connected" + (f"; {rname} hits +{delta}" if delta is not None else "")
        elif (delta or 0) > 0:
            got, detail = "NAC DROP", f"{what} no answer; {rname} hits +{delta} (source MAC not trusted)"
        else:
            got, detail = "BLOCK", f"{what} no answer; {rname} hits unchanged" + (" (counter unreadable)" if delta is None else "")
    else:
        got, detail = "ERROR", f"unknown kind {kind}"
    exp = t["expect"]
    res = {"id": tid, "got": got, "expect": exp, "pass": got == exp, "detail": detail,
           "ms": int((time.time() - t0) * 1000), "dst_ip": dst}
    log("test", **res)
    return res


# ------------------------------------------------------------------ kill switch
def ks_status():
    rc, out = node_cmd("pve", [KSCALL, "status"], 20)
    try:
        return json.loads(out[out.index("{"):]).get("levels", {})
    except Exception:
        return {}


def ks_set(site, level):
    body = json.dumps({"site": site, "level": level})
    rc, out = node_cmd("pve", [KSCALL, "reset", body], 25)
    KS_STATE[site] = {"level": level, "since": time.time(), "by_app": level != "green"}
    log("killswitch", site=site, level=level, rc=rc)
    return rc == 0


def job_ks(job, site, level, tests, settle):
    try:
        job["step"] = f"Setting {site} to {level.upper()}"
        ks_set(site, level)
        for s in range(settle, 0, -1):
            job["step"] = f"{site} is {level.upper()} - waiting {s}s for the appliance to apply the policy"
            time.sleep(1)
        job["step"] = f"Running {len(tests)} flows at {level.upper()}"
        futs = [POOL.submit(run_test_level, tid, level) for tid in tests]
        for f in futs:
            job["results"].append(f.result())
    finally:
        job["step"] = f"Done - {site} stays {level.upper()} until you press Release to Green"
        job["done"] = True


def run_test_level(tid, level):
    r = run_test(tid)
    exp = TESTS[tid].get("ks", {}).get(level, TESTS[tid]["expect"])
    r["expect"] = exp
    r["pass"] = r["got"] == exp
    return r


def job_decoy(job, settle):
    d = CFG["killswitch"]["decoy"]
    site = d["site"]
    try:
        before = ks_status().get(site, "?")
        job["step"] = f"{site} is {before}. Attacker {d['attacker_host']} probes the OT decoy {d['decoy_ip']}:{d['port']}"
        t0 = time.time()
        ct_sh(d["attacker_host"], f"timeout 4 bash -c 'echo > /dev/tcp/{d['decoy_ip']}/{d['port']}'", 15)
        lvl = before
        while time.time() - t0 < 25:
            lvl = ks_status().get(site, "?")
            if lvl == "red":
                break
            time.sleep(0.5)
        secs = time.time() - t0
        KS_STATE[site] = {"level": lvl, "since": time.time(), "by_app": True}
        job["tripped"] = {"level": lvl, "seconds": round(secs, 1)}
        log("decoy", site=site, level=lvl, seconds=round(secs, 1))
        for s in range(settle, 0, -1):
            job["step"] = f"Kill switch tripped to {lvl.upper()} in {secs:.1f}s by the decoy - letting the policy apply ({s}s)"
            time.sleep(1)
        job["step"] = "Running plant flows under lockdown"
        futs = [POOL.submit(run_test_level, tid, "red") for tid in d["tests"]]
        for f in futs:
            job["results"].append(f.result())
    finally:
        job["step"] = f"Done - {site} stays locked down until you press Release to Green"
        job["done"] = True


def ks_test_now(site):
    """Run a site's kill-switch flows at whatever level the site is at right now (no level change)."""
    level = ks_status().get(site, "green")
    if level not in LEVELS:
        level = "green"
    tests = KS_SITES[site]["tests"]
    futs = [POOL.submit(run_test_level, tid, level) for tid in tests]
    res = [f.result() for f in futs]
    log("ks-test", site=site, level=level, passed=sum(r["pass"] for r in res), total=len(res))
    return {"site": site, "level": level, "results": res}


# ------------------------------------------------------------------ SFO Enhanced HA live failover test
HA = CFG.get("ha_test", {})


def sfo_state():
    """Role / VRRP / health of each SFO unit, from ZTB Watch (/api/status)."""
    import urllib.request
    try:
        with urllib.request.urlopen(WATCH_URL + "/api/status", timeout=5) as r:
            d = json.loads(r.read().decode())
        return [{k: g.get(k, "") for k in ("name", "operational", "vrrp", "health", "error")}
                for g in d.get("gateways", []) if g.get("site") == "SFO"]
    except Exception as e:
        return [{"name": "?", "error": str(e)}]


def ha_probe(host):
    """One sample from an SFO client: ICMP to the internet through ZIA, and a ZPA app by name."""
    rc, out = ct_sh(host, "a=$(ping -c1 -W1 8.8.8.8 2>/dev/null | grep -o 'time=[0-9.]*' | cut -d= -f2); "
                          "b=$(curl -s -m 2 -o /dev/null -w '%{http_code}' http://dc1-web.vbztbranch.us/); "
                          "g=$(ping -c1 -W1 192.168.10.254 >/dev/null 2>&1 && echo up || echo down); echo \"${a:-x} ${b:-000} $g\"", 8)
    p = (out.strip().split("\n") or [""])[-1].split()
    icmp = float(p[0]) if p and p[0] not in ("x", "") and re.match(r"^[\d.]+$", p[0]) else None
    zpa = p[1] if len(p) > 1 else "000"
    gw = p[2] if len(p) > 2 else "down"
    return icmp, zpa, gw


def job_ha(job, seconds, host):
    try:
        t0 = time.time()
        job["samples"], job["state"] = [], []
        last_state = 0
        while time.time() - t0 < seconds and not job.get("stop"):
            ts = time.time()
            icmp, zpa, gw = ha_probe(host)
            job["samples"].append({"t": round(ts - t0, 1), "icmp": icmp, "zpa": zpa, "gw": gw})
            if ts - last_state > 4:
                last_state = ts
                job["state"].append({"t": round(ts - t0, 1), "units": sfo_state()})
            n = len(job["samples"])
            lost = sum(1 for x in job["samples"] if x["icmp"] is None)
            job["step"] = f"{int(ts - t0)}s / {seconds}s: {n} samples, {lost} without an internet reply"
            time.sleep(max(0, 1 - (time.time() - ts)))
    finally:
        S = job.get("samples", [])
        lost = [x for x in S if x["icmp"] is None]
        zlost = [x for x in S if x["zpa"] in ("000", "")]
        # longest run of consecutive lost samples
        run = best = 0
        for x in S:
            run = run + 1 if x["icmp"] is None else 0
            best = max(best, run)
        job["summary"] = {"samples": len(S), "icmp_lost": len(lost), "zpa_lost": len(zlost), "longest_gap_s": best}
        job["step"] = f"Done: {len(S)} samples, {len(lost)} without an internet reply (longest gap {best} s), {len(zlost)} ZPA misses"
        log("ha-test", **job["summary"])
        job["done"] = True


# ------------------------------------------------------------------ internet-down (cloud cut)
CUT = os.path.join(HERE, "cloudcut.sh")


def cut_set(on):
    rc, out = node_cmd("pve", [CUT, "on" if on else "off"], 20)
    log("cloudcut", on=on, rc=rc)
    return rc == 0


def cut_status():
    rc, out = node_cmd("pve", [CUT, "status"], 10)
    return out.strip().endswith("on")


def job_cut(job, tests, recover, settle):
    """Cut STL01 off the internet, prove local policy still works, restore, prove the cloud paths come back."""
    try:
        job["step"] = "Cutting St. Louis off the internet (WAN can reach only the local LAN; auto-restore in 180 s)"
        cut_set(True)
        job["cut"] = True
        for s in range(settle, 0, -1):
            job["step"] = f"St. Louis has no internet: ZIA, ZPA and the ZTB cloud are unreachable. Letting sessions drain ({s}s)"
            time.sleep(1)
        job["step"] = f"Running {len(tests)} flows with the internet down"
        futs = [POOL.submit(run_test, tid) for tid in tests]
        for f in futs:
            job["results"].append(f.result())
    finally:
        job["step"] = "Restoring the internet link"
        cut_set(False)
        job["cut"] = False
    try:
        t0 = time.time()
        left = list(recover)
        while left and time.time() - t0 < 150:
            job["step"] = f"Link restored {int(time.time() - t0)}s ago: waiting for ZIA / ZPA tunnels to come back ({', '.join(left)})"
            for tid in list(left):
                r = run_test(tid)
                if r["pass"]:
                    r["recovered_s"] = int(time.time() - t0)
                    job.setdefault("recovered", []).append(r)
                    left.remove(tid)
            if left:
                time.sleep(5)
        for tid in left:
            r = run_test(tid)
            r["recovered_s"] = None
            job.setdefault("recovered", []).append(r)
    finally:
        rec = job.get("recovered", [])
        job["step"] = "Done: link restored. " + (f"Cloud paths back in {max(r['recovered_s'] or 0 for r in rec)}s" if rec and all(r['pass'] for r in rec) else "Some cloud paths not back yet - check ZTB Watch")
        job["done"] = True


_ASSETS = {"t": 0, "d": {}}


def assets_data():
    """Live IP and MAC of every container host (cached 5 min)."""
    if time.time() - _ASSETS["t"] < 300 and _ASSETS["d"]:
        return _ASSETS["d"]

    def one(k):
        h = HOSTS[k]
        if not h.get("ct"):
            return k, {"ip": h.get("ip", ""), "mac": ""}
        rc, out = ct_sh(k, "ip -4 -o addr show dev eth0 | awk '{print $4; exit}'; cat /sys/class/net/eth0/address", 20)
        lines = [x.strip() for x in out.splitlines() if x.strip()]
        ip = next((x for x in lines if re.match(r"\d+\.\d+\.\d+\.\d+/\d+$", x)), "")
        mac = next((x for x in lines if re.match(r"([0-9a-f]{2}:){5}[0-9a-f]{2}$", x, re.I)), "")
        return k, {"ip": ip, "mac": mac.upper()}
    d = dict(POOL.map(one, list(HOSTS)))
    _ASSETS.update(t=time.time(), d=d)
    return d


def watchdog():
    """Never leave a site locked down by the demo: back to green after max_minutes."""
    lim = CFG["killswitch"].get("max_minutes", 5) * 60
    while True:
        time.sleep(30)
        busy = any(not j["done"] for j in JOBS.values())
        for site, st in list(KS_STATE.items()):
            if st["by_app"] and st["level"] != "green" and not busy and time.time() - st["since"] > lim:
                ks_set(site, "green")
                log("watchdog_reset", site=site)


LEASE_POOL = ThreadPoolExecutor(max_workers=12)
LEASE_SH = r"""a=$(ip -4 -o addr show dev eth0 2>/dev/null | head -1)
echo "ADDR=$(echo "$a" | awk '{print $4}')"
echo "LFT=$(echo "$a" | grep -o 'valid_lft [^ ]*' | awk '{print $2}')"
echo "GW=$(ip route show default 2>/dev/null | awk '{print $3; exit}')"
if ls /run/systemd/netif/leases/* >/dev/null 2>&1; then echo CLIENT=networkd; grep -h -E '^(SERVER_ADDRESS|LIFETIME)=' /run/systemd/netif/leases/* | head -2
elif f=$(ls -t /var/lib/dhcp/dhclient*.leases 2>/dev/null | head -1) && [ -n "$f" ]; then echo CLIENT=dhclient; ip0=$(echo "$a" | awk '{print $4}' | cut -d/ -f1); awk -v ip="$ip0" '/^lease/{fa="";s="";l=""} /fixed-address/{fa=$2;gsub(";","",fa)} /dhcp-server-identifier/{s=$3} /dhcp-lease-time/{l=$3} /^}/{if(fa==ip){S=s;L=l}} END{gsub(";","",S);gsub(";","",L);print "SERVER_ADDRESS="S;print "LIFETIME="L}' "$f"
else echo CLIENT=none; fi"""
RENEW_SH = r"""if ls /run/systemd/netif/leases/* >/dev/null 2>&1 || systemctl is-active -q systemd-networkd 2>/dev/null; then
 echo "DHCP client: systemd-networkd (release, then a fresh DISCOVER)"; rm -f /run/systemd/netif/leases/*; systemctl restart systemd-networkd
 for i in $(seq 20); do sleep 1; ls /run/systemd/netif/leases/* >/dev/null 2>&1 && break; done
 journalctl -u systemd-networkd --since '-30 s' --no-pager -o cat 2>/dev/null | grep -iE 'dhcp' | tail -4
else
 echo "DHCP client: dhclient (release, then a fresh DISCOVER)"
 dhclient -r -v eth0 2>&1 | grep -E 'DHCPRELEASE'
 timeout 40 dhclient -1 -v eth0 2>&1 | grep -E 'DHCPDISCOVER|DHCPOFFER|DHCPREQUEST|DHCPACK|bound to|No DHCPOFFERS'
fi"""


def lease_expect(h):
    m = (h.get("mode") or "").lower()
    if h.get("site") in ("DC1", "SFO"):
        return ""
    if "/28" in m or "micro" in m:
        return "/28"
    if "/24" in m:
        return "/24"
    if "/32" in m or "dhcp" in m or "relay" in m or "server" in m:
        return "/32"
    return ""


def lease_all_info(host):
    """Address, DHCP mode and lease of one inventory host: DHCP vs static from its Proxmox config, lease from the container."""
    h = HOSTS[host]
    base = dict(host=host, site=h.get("site", ""), vlan=h.get("vlan", ""), mode=h.get("mode", ""), role=h.get("role", ""),
                node=h.get("node", ""), ct=h.get("ct", 0), expect=lease_expect(h))
    if not h.get("ct"):
        ip = h.get("ip", "")
        return dict(base, dhcp=False, running=True, client="static", addr=ip, gw="", server="", lifetime="", remaining="")
    ct = int(h["ct"])
    sh = ("grep -E '^net0:' /etc/pve/lxc/%d.conf 2>/dev/null | grep -o 'ip=[^,]*' | head -1; lxc-info -s -n %d 2>/dev/null; echo ---; "
          "lxc-attach -n %d -- sh -c %s 2>/dev/null" % (ct, ct, ct, shlex.quote(LEASE_SH)))
    rc, out = node_cmd(h["node"], ["sh", "-c", sh], 30)
    head, _, body = out.partition("---")
    dhcp = "ip=dhcp" in head and not (h.get("mode") or "").lower().startswith("static")
    running = "RUNNING" in head.upper()
    kv = dict(l.split("=", 1) for l in body.splitlines() if "=" in l)
    lft = kv.get("LFT", "")
    return dict(base, dhcp=dhcp, running=running, client=(kv.get("CLIENT", "") if dhcp else "static"),
                addr=kv.get("ADDR", ""), gw=kv.get("GW", ""), server=kv.get("SERVER_ADDRESS", "") if dhcp else "",
                lifetime=kv.get("LIFETIME", "") if dhcp else "", remaining=lft.replace("sec", "") if lft and lft != "forever" else "")


SITE_ORDER = {"STL01": 0, "DAL": 1, "DC1": 2, "SFO": 3}


def leases_all():
    keys = sorted(HOSTS, key=lambda k: (SITE_ORDER.get(HOSTS[k].get("site"), 9), int(HOSTS[k].get("vlan") or 0), k))
    return list(LEASE_POOL.map(lease_all_info, keys))


def job_renew(job, host):
    try:
        job["step"] = f"Reading the current lease on {host}"
        job["before"] = lease_all_info(host)
        if not job["before"]["dhcp"]:
            job["step"] = f"{host} has a static address: nothing to renew"
            return
        job["step"] = f"Releasing the lease on {host} and asking for a new one"
        rc, out = ct_sh(host, RENEW_SH, 75)
        job["log"] = [l.strip() for l in out.splitlines() if l.strip()][-10:]
        _ip_cache.pop(host, None)
        _ASSETS["t"] = 0
        job["after"] = lease_all_info(host)
        job["results"].append(job["after"])
        b, a = job["before"], job["after"]
        job["step"] = (f"Renewed: {a['addr'] or 'no address'} from DHCP server {a['server'] or '?'}"
                       + ("" if b["addr"] == a["addr"] else f" (was {b['addr'] or 'none'})"))
        log("renew", host=host, before=b["addr"], after=a["addr"])
    finally:
        job["done"] = True


def lease_info(host):
    rc, out = ct_sh(host, "ip -4 -o addr show dev eth0 | awk '{print $4; exit}'; echo '|'; ip route show default | awk '{print $3; exit}'; echo '|';"
                          " cat /run/systemd/netif/leases/* 2>/dev/null | grep -E '^(SERVER_ADDRESS|LIFETIME|NETMASK)=' | tr '\\n' ' '", 15)
    parts = [p.strip() for p in out.split("|")]
    addr = parts[0] if parts else ""
    lease = dict(kv.split("=", 1) for kv in (parts[2].split() if len(parts) > 2 else []) if "=" in kv)
    return {"host": host, "addr": addr, "gw": parts[1] if len(parts) > 1 else "",
            "server": lease.get("SERVER_ADDRESS", ""), "lifetime": lease.get("LIFETIME", "static"),
            "netmask": lease.get("NETMASK", "")}


# ------------------------------------------------------------------ preflight, reset, MAC spoof
SPOOF = CFG.get("spoof", {})
TESTS.update({t["id"]: t for t in SPOOF.get("tests", [])})
ROGUE_CT, HMI_CT = 441, 422                     # ot-rogue-01, l2-hmi-01 (both on pve)
ROGUE_MAC, HMI_MAC = "BC:24:11:29:25:D9", "BC:24:11:5A:3C:7A"
ROGUE_NET = "name=eth0,bridge=stl_switch,tag=60,ip=dhcp,hwaddr={}"
PSESCOPE = "/usr/local/sbin/pse-scope.sh"


def pve_sh(script, timeout=120):
    return node_cmd("pve", ["bash", "-c", script], timeout)


def watch_status():
    import urllib.request
    with urllib.request.urlopen(WATCH_URL + "/api/status", timeout=10) as r:
        return json.loads(r.read().decode())


def pse_split_on():
    rc, out = node_cmd("dc1", [PSESCOPE, "status"], 15)
    return rc == 0 and "192.168.1.13" in out


def preflight():
    checks = []

    def add(group, name, ok, detail, fix=""):
        checks.append(dict(group=group, name=name, ok=bool(ok), detail=detail, fix="" if ok else fix))
    smoke = {tid: POOL.submit(run_test, tid) for tid in ("T01", "T02", "Z02", "M02")}
    try:
        now = time.time()
        for g in watch_status().get("gateways", []):
            age = int(now - (g.get("last_update") or 0))
            ok = g.get("health") == "green" and age < 300
            add("Appliances", f"{g['name']} ({g.get('site')})", ok,
                f"{g.get('operational')} - health {g.get('health')} - last seen {age}s ago",
                "Fix or avoid this site's scenarios; check the ZTB console")
    except Exception as e:
        add("Appliances", "ZTB Watch", False, f"unreachable: {e}", "Start ZTB Watch (CT 117 on dc1)")
    lv = ks_status()
    for site in KS_SITES:
        lvl = lv.get(site, "unknown")
        add("Demo state", f"Kill switch {site}", lvl == "green", f"level {lvl}", "Reset lab sets it to Green")
    cut = cut_status()
    add("Demo state", "St. Louis internet", not cut, "cut" if cut else "connected", "Reset lab removes the cut")
    try:
        on = pse_split_on()
        add("Demo state", "PSE split (STL public, Dallas private)", on,
            "St. Louis blocked from the DC1 PSE" if on else "not active", "Reset lab re-applies it")
    except Exception as e:
        add("Demo state", "PSE split", False, str(e), "Check dc1 reachability")
    rc, out = pve_sh(f"pct config {ROGUE_CT} | grep -io 'hwaddr=[^,]*'; pct status {HMI_CT}", 20)
    ok = ROGUE_MAC.lower() in out.lower() and "running" in out
    add("Demo state", "MAC-spoof demo restored", ok, " - ".join(out.split("\n")).strip(" -"),
        "Reset lab restores the rogue MAC and restarts l2-hmi-01")
    d = rules_data(False)
    add("Demo state", "Live rule counters", bool(d.get("sites")), f"{len(d.get('sites', {}))} sites readable",
        "ZTB Watch cannot read rules; check its API key")
    for tid, f in smoke.items():
        r = f.result()
        add("Smoke tests", f"{tid}: {TESTS[tid]['story'][:70]}", r["pass"], f"got {r['got']}, expect {r['expect']}",
            "Check the plant containers and the site policy")
    return {"t": time.time(), "ok": all(c["ok"] for c in checks), "checks": checks}


def spoof_restore():
    pve_sh(f"pct stop {ROGUE_CT} >/dev/null 2>&1; pct set {ROGUE_CT} -net0 {ROGUE_NET.format(ROGUE_MAC)}; "
           f"pct start {ROGUE_CT}; pct status {HMI_CT} | grep -q running || pct start {HMI_CT}", 150)
    for h in ("ot-rogue-01", "l2-hmi-01"):
        _ip_cache.pop(h, None)


def job_reset(job):
    try:
        job["step"] = "Kill switches to Green"
        for site in KS_SITES:
            ks_set(site, "green")
        job["step"] = "Reconnecting St. Louis to the internet"
        if cut_status():
            cut_set(False)
        job["step"] = "Re-applying the PSE split"
        if not pse_split_on():
            node_cmd("dc1", [PSESCOPE, "on"], 15)
        job["step"] = "Restoring the MAC-spoof demo"
        rc, out = pve_sh(f"pct config {ROGUE_CT} | grep -io 'hwaddr=[^,]*'; pct status {HMI_CT}", 20)
        if ROGUE_MAC.lower() not in out.lower() or "running" not in out:
            spoof_restore()
        job["step"] = "Checking the lab"
        job["preflight"] = preflight()
    finally:
        job["step"] = "Lab reset" + (" - all checks pass" if job.get("preflight", {}).get("ok") else " - see checks below")
        job["done"] = True


def job_spoof(job, tests):
    try:
        job["step"] = "1/4 The real Line 2 HMI goes offline (the attacker unplugs it)"
        pve_sh(f"pct stop {HMI_CT}", 60)
        job["step"] = "2/4 The attacker's laptop takes the HMI's MAC address"
        pve_sh(f"pct stop {ROGUE_CT} >/dev/null 2>&1; pct set {ROGUE_CT} -net0 {ROGUE_NET.format(HMI_MAC)}; pct start {ROGUE_CT}", 90)
        _ip_cache.pop("ot-rogue-01", None)
        job["step"] = "3/4 Waiting for the ZTB to hand it an address"
        ip = ""
        for _ in range(20):
            ip, pfx = host_ip("ot-rogue-01", fresh=True)
            if ip and ip.startswith("10.10.60."):
                break
            time.sleep(2)
        job["ip"] = f"{ip}/{pfx}" if ip else "no lease"
        job["step"] = f"4/4 Attacking as the cloned HMI ({job['ip']})"
        for tid in tests:
            job["results"].append(run_test(tid))
    finally:
        job["step"] = "Restoring: rogue gets its own MAC back, the real HMI comes back online"
        spoof_restore()
        job["step"] = "Done - lab restored"
        job["done"] = True


# ------------------------------------------------------------------ remote access (ZPA PRA + Browser Access), evidence from the devices
PRA = {
    "portal": "https://plant-vendors-vbztbranch-us.pra.two.zscalerportal.net/",
    "portal_name": "Plant Vendor Portal", "connector": "10.10.60.209", "user": "plantvendor",
    "rules": ["PRA-APPC-TO-LINE1-SSH", "PRA-APPC-OT-ADMIN-DROP"],
    "consoles": [
        {"id": "l1plc", "name": "Line 1 Filler PLC - SSH", "host": "l1-plc-01", "expect": "ACCESS", "rule": "PRA-APPC-TO-LINE1-SSH"},
        {"id": "l1hmi", "name": "Line 1 HMI - SSH", "host": "l1-hmi-01", "expect": "ACCESS", "rule": "PRA-APPC-TO-LINE1-SSH"},
        {"id": "l2plc", "name": "Line 2 Labeler PLC - SSH", "host": "l2-plc-01", "expect": "BLOCKED", "rule": "PRA-APPC-OT-ADMIN-DROP"},
    ],
    "ba": [
        {"name": "Demo console", "url": "https://demo-x0a-vbztbranch-us.two.zsproxy.net/", "test": "O07"},
        {"name": "Proxmox GUI", "url": "https://pve-x07-vbztbranch-us.two.zsproxy.net/", "test": "O08"},
    ],
}


def pra_console(c, minutes):
    """What the device itself saw from the ZTB's built-in App Connector: vendor logins and reachability checks."""
    conn = PRA["connector"]
    rc, out = ct_sh(c["host"], "journalctl -u ssh -u sshd --since '-%d min' --no-pager -o short-unix 2>/dev/null"
                    " | grep -E '%s|Accepted|Failed password|Invalid user|session closed for user'" % (minutes, re.escape(conn)), 25)
    ev, probes, seen = [], 0, 0
    for line in sorted(set(out.splitlines())):
        m = re.match(r"(\d+)\.\d+ \S+ sshd\[\d+\]: (.*)", line)
        if not m:
            continue
        ts, msg = int(m.group(1)), m.group(2)
        if conn in msg:
            seen += 1
        if "Accepted" in msg:
            u = re.search(r"for (\S+) from (\S+)", msg)
            ev.append({"t": ts, "kind": "login", "user": u.group(1) if u else "", "src": u.group(2) if u else ""})
        elif "Failed password" in msg or "Invalid user" in msg:
            u = re.search(r"(?:for (?:invalid user )?|Invalid user )(\S+)(?: from (\S+))?", msg)
            ev.append({"t": ts, "kind": "badpw", "user": u.group(1) if u else "", "src": (u.group(2) or "") if u else ""})
        elif "session closed for user" in msg:
            ev.append({"t": ts, "kind": "logout", "user": msg.rsplit(" ", 1)[-1], "src": ""})
        elif "closed by" in msg or "kex_exchange" in msg:
            probes += 1
    ev.sort(key=lambda e: e["t"])
    return dict(c, events=ev[-8:], connector_seen=seen, probes=probes)


def pra_status(minutes=30):
    d = rules_data(fresh=True)
    rs = {r.get("name"): r for r in (d.get("sites", {}).get("STL01") or [])}
    rules = {n: {"hits": int((rs.get(n) or {}).get("hits") or 0), "seq": (rs.get(n) or {}).get("seq"),
                 "action": (rs.get(n) or {}).get("action", "")} for n in PRA["rules"]}
    cons = list(POOL.map(lambda c: pra_console(c, minutes), PRA["consoles"]))
    return {"t": time.time(), "minutes": minutes, "rules": rules, "consoles": cons}



# ------------------------------------------------------------------ EDR-driven device quarantine
QCALL = "/root/ks/qcall.sh"
EDRSIM = "/root/ks/edr-sim.sh"
Q_SITES = ("STL01", "DAL")
Q_SKIP = {t["id"] for s in CFG["scenarios"] if s.get("cut") or s.get("ha") for t in s["tests"]}
Q_KINDS = {"tcp", "ping", "https", "http", "url", "zpa", "dns", "egress"}


def q_json(out):
    out = out.strip()
    try:
        return json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        return {"action": "failed", "note": out[-300:] or "no answer from the quarantine guard"}


def q_status():
    rc, out = node_cmd("pve", [QCALL, "status"], 40)
    return q_json(out)


def q_tests(host):
    """Flows that involve the flagged device, and flows of its neighbours at the same site."""
    ip = host_ip(host)[0]
    site = HOSTS[host]["site"]
    mine, neigh = [], []
    for tid, t in TESTS.items():
        if tid in Q_SKIP or t.get("kind") not in Q_KINDS or t.get("from") == "outside":
            continue
        dst = str(t.get("to", ""))
        involves = t["from"] == host or dst == host or dst.split(":")[0] == ip or t.get("app_host") == host
        if involves:
            mine.append(tid)
        elif HOSTS.get(t["from"], {}).get("site") == site and t["from"] not in ("ot-rogue-01", "ot-decoy-01"):
            neigh.append(tid)
    pref = [x for x in KS_SITES.get(site, {}).get("tests", []) if x in neigh]
    neigh = (pref + [x for x in neigh if x not in pref])[:8]
    return mine[:10], neigh


def job_quarantine(job, host, settle):
    try:
        ip = host_ip(host, fresh=True)[0]
        site = HOSTS[host]["site"]
        mine, neigh = q_tests(host)
        job.update(host=host, ip=ip, site=site, mine=mine, neigh=neigh, before={}, after={})
        job["step"] = f"1/4 Baseline: {len(mine)} flows of {host} and {len(neigh)} flows of its neighbours"
        for tid, f in [(t, POOL.submit(run_test, t)) for t in mine + neigh]:
            job["before"][tid] = f.result()
        job["step"] = f"2/4 EDR alert: simulated Falcon detection on {host} ({ip}) sent to the quarantine guard"
        t0 = time.time()
        rc, out = node_cmd("pve", [EDRSIM, site, ip, host], 90)
        rec = q_json(out)
        rec["roundtrip_ms"] = int((time.time() - t0) * 1000)
        job["edr"] = rec
        log("quarantine", host=host, ip=ip, action=rec.get("action"), note=rec.get("note"), ms=rec.get("roundtrip_ms"))
        if rec.get("action") not in ("quarantined", "none", "dry-run"):
            job["step"] = f"Stopped: the guard answered {rec.get('action')}: {rec.get('note')}"
            return
        for s in range(settle, 0, -1):
            job["step"] = f"3/4 {host} quarantined in {rec['roundtrip_ms']/1000:.1f}s - letting the appliance apply it ({s}s)"
            time.sleep(1)
        job["step"] = "4/4 Same flows again"
        for tid, f in [(t, POOL.submit(run_test, t)) for t in mine + neigh]:
            r = f.result()
            job["after"][tid] = r
            job["results"].append(r)
        cut = sum(1 for t in mine if job["before"][t]["got"] not in ("BLOCK", "NAC DROP") and job["after"][t]["got"] in ("BLOCK", "NAC DROP"))
        same = sum(1 for t in neigh if job["before"][t]["got"] == job["after"][t]["got"])
        job["summary"] = {"device_cut": cut, "device_total": sum(1 for t in mine if job["before"][t]["got"] not in ("BLOCK", "NAC DROP")), "neigh_same": same, "neigh_total": len(neigh)}
        job["step"] = (f"Done: {host} is quarantined ({cut} of its working flows now blocked); "
                       f"{same}/{len(neigh)} neighbour flows unchanged. It stays quarantined until you release it.")
    finally:
        job["done"] = True

# ---- monitor first, then enforce: a logged allow rule becomes a drop (same rule, logging stays on) ----
ENF_SITES = {"STL01": "STL01", "DAL": "ZTB-US-DAL-Dallas02"}
_ENF_SKIP = re.compile(r"(^|-)KS-|EDR-|QUARANTINE|^NAC-|^System", re.I)


def enf_candidates():
    """Site rules that carry at least one scripted ALLOW flow: rule -> {rule, site, tests}."""
    out = {}
    for tid, t in TESTS.items():
        if tid in Q_SKIP or t.get("kind") not in Q_KINDS or t.get("policy") != "Security" or t.get("expect") != "ALLOW":
            continue
        rule = str(t.get("rule") or "")
        site = HOSTS.get(t.get("from"), {}).get("site")
        if site not in ENF_SITES or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]+", rule) or _ENF_SKIP.search(rule):
            continue
        c = out.setdefault(rule, {"rule": rule, "site": site, "tests": []})
        if len(c["tests"]) < 6:
            c["tests"].append(tid)
    return out


def enf_rule(rule, fresh=False):
    """(action, hits) of one rule from the live ZTB rule list (read through ZTB Watch)."""
    d = rules_data(fresh) or {}
    for site_rules in (d.get("sites") or {}).values():
        for r in site_rules:
            if r.get("name") == rule:
                return r.get("action"), r.get("hits") or 0
    return None, None


def enf_state():
    rows = []
    for rule, c in sorted(enf_candidates().items(), key=lambda kv: (kv[1]["site"], kv[0])):
        action, hits = enf_rule(rule)
        if action is None:   # not a ZTB rule (e.g. L2 inside a /28) or not readable right now
            continue
        rows.append(dict(c, action=action, hits=hits))
    return {"rules": rows, "flowlogs": "https://console.zscaler.com/segmentation/flow-log"}


def job_enforce(job, rule, mode, settle, reason):
    try:
        c = enf_candidates()[rule]
        mine = c["tests"]
        neigh = [x for x in KS_SITES.get(c["site"], {}).get("tests", []) if x not in mine and TESTS.get(x, {}).get("rule") != rule][:5]
        action0, hits0 = enf_rule(rule, True)
        job.update(rule=rule, mode=mode, site=c["site"], mine=mine, neigh=neigh, before={}, after={},
                   action_before=action0, hits_before=hits0)
        job["step"] = f"1/4 Baseline: {len(mine)} flows that {rule} carries and {len(neigh)} other flows at {c['site']}"
        for tid, f in [(t, POOL.submit(run_test, t)) for t in mine + neigh]:
            job["before"][tid] = f.result()
        want = "Drop" if mode == "enforce" else "Accept"
        job["step"] = f"2/4 {'Enforce' if mode == 'enforce' else 'Back to monitor'}: set {rule} to {want} through the ZTB API (logging stays on)"
        t0 = time.time()
        rc, out = node_cmd("pve", [QCALL, mode, json.dumps({"name": rule, "source": "demo-console", "reason": reason})], 90)
        rec = q_json(out)
        rec["roundtrip_ms"] = int((time.time() - t0) * 1000)
        job["api"] = rec
        log("rule-mode", rule=rule, mode=mode, action=rec.get("action"), note=rec.get("note") or rec.get("error"), ms=rec.get("roundtrip_ms"))
        if rec.get("action") not in ("enforced", "monitoring", "none", "dry-run"):
            job["step"] = f"Stopped: the guard answered {rec.get('action') or 'an error'}: {rec.get('note') or rec.get('error')}"
            return
        for s in range(settle, 0, -1):
            job["step"] = f"3/4 {rule} is now {want} ({rec['roundtrip_ms']/1000:.1f}s) - letting the appliance apply it ({s}s)"
            time.sleep(1)
        job["step"] = "4/4 Same flows again"
        for tid, f in [(t, POOL.submit(run_test, t)) for t in mine + neigh]:
            r = f.result()
            job["after"][tid] = r
            job["results"].append(r)
        blocked = ("BLOCK", "NAC DROP")
        if mode == "enforce":
            n = sum(1 for t in mine if job["before"][t]["got"] not in blocked and job["after"][t]["got"] in blocked)
        else:
            n = sum(1 for t in mine if job["after"][t]["got"] not in blocked)
        same = sum(1 for t in neigh if job["before"][t]["got"] == job["after"][t]["got"])
        job["action_after"], _ = enf_rule(rule, True)
        job["summary"] = {"changed": n, "total": len(mine), "neigh_same": same, "neigh_total": len(neigh)}
        job["step"] = (f"Done: {rule} enforced - {n}/{len(mine)} of its flows now dropped, {same}/{len(neigh)} other flows unchanged. "
                       "Logging stays on, so every blocked attempt is still in the flow logs." if mode == "enforce" else
                       f"Done: {rule} back in monitor (Accept, logged) - {n}/{len(mine)} of its flows pass again.")
    finally:
        job["done"] = True


# ---- evidence history for the Executive / Compliance views: read back from the demo log ----
_EVID = {"t": 0, "d": None, "size": -1}
EVENT_KINDS = ("killswitch", "decoy", "quarantine", "quarantine-release", "rule-mode", "cloudcut", "ha-test")


def evidence_data():
    """Per test: last verdict and when; plus the latest security actions. Cached until the log grows."""
    try:
        size = os.path.getsize(LOG)
    except OSError:
        return {"tests": {}, "events": [], "since": None}
    if _EVID["d"] is not None and (size == _EVID["size"] or time.time() - _EVID["t"] < 15):
        return _EVID["d"]
    tests, events, since = {}, [], None
    with open(LOG) as fh:
        for line in fh:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            ts = e.get("ts")
            since = since or ts
            ev = e.get("event")
            if ev == "test" and e.get("id"):
                t = tests.setdefault(e["id"], {"runs": 0, "passes": 0})
                t["runs"] += 1
                t["passes"] += 1 if e.get("pass") else 0
                t.update(last=ts, got=e.get("got"), ok=bool(e.get("pass")))
                if e.get("pass"):
                    t["last_pass"] = ts
            elif ev in EVENT_KINDS:
                events.append({k: e.get(k) for k in ("ts", "event", "site", "level", "seconds", "host", "ip", "action",
                                                      "note", "rule", "mode", "on", "ms") if e.get(k) is not None})
    d = {"tests": tests, "events": events[-60:][::-1], "since": since, "runs": sum(t["runs"] for t in tests.values()),
         "now": time.strftime("%Y-%m-%d %H:%M:%S")}
    _EVID.update(t=time.time(), d=d, size=size)
    return d


def new_job(kind, target, *args):
    jid = uuid.uuid4().hex[:10]
    job = {"id": jid, "kind": kind, "step": "Starting", "results": [], "done": False, "started": time.time()}
    JOBS[jid] = job
    threading.Thread(target=target, args=(job,) + args, daemon=True).start()
    return jid


# ------------------------------------------------------------------ http

# ---- Operations view: numbers come from ZTB Watch's shared (redacted) view ----
WATCH_URL = os.environ.get("ZTBWATCH_URL", "http://192.168.1.236:8081")
_OPS = {"t": 0, "d": None}


_RULES = {"t": 0, "d": None}


def rules_data(fresh=False):
    """Live ZTB security-rule hit counts, read through ZTB Watch (it holds the API key)."""
    import urllib.request
    age = time.time() - _RULES["t"]
    if _RULES["d"] is not None and age < (1.5 if fresh else 4):
        return _RULES["d"]
    try:
        with urllib.request.urlopen(WATCH_URL + "/api/rules" + ("?fresh=1" if fresh else ""), timeout=25) as r:
            d = json.loads(r.read().decode())
    except Exception as e:
        return {"error": str(e), "sites": (_RULES["d"] or {}).get("sites", {})}
    _RULES.update(t=time.time(), d=d)
    return d


def ops_data():
    import urllib.request
    if _OPS["d"] is not None and time.time() - _OPS["t"] < 30:
        return _OPS["d"]
    out = {"watch": WATCH_URL}
    for key, path in (("analytics", "/api/analytics"), ("status", "/api/status")):
        try:
            with urllib.request.urlopen(WATCH_URL + path, timeout=6) as r:
                out[key] = json.loads(r.read().decode())
        except Exception as e:  # monitor down or unreachable: show it, don't fail the page
            out.setdefault("error", f"{path}: {e}")
    _OPS.update(t=time.time(), d=out)
    return out

class H(BaseHTTPRequestHandler):
    server_version = "ztbdemo/1.0"

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path in ("/", "/index.html"):
            return self.send(200, open(os.path.join(HERE, "index.html"), "rb").read(), "text/html; charset=utf-8")
        if u.path == "/api/config":
            return self.send(200, CFG)
        if u.path == "/api/test":
            tid = q.get("id", "")
            if tid not in TESTS:
                return self.send(404, {"error": "unknown test"})
            return self.send(200, run_test(tid))
        if u.path == "/api/ips":
            futs = {h: POOL.submit(host_ip, h) for h, v in HOSTS.items() if v.get("ct")}
            out = {h: "/".join(f.result()) for h, f in futs.items()}
            out.update({h: v["ip"] for h, v in HOSTS.items() if v.get("ip") and not v.get("ct")})
            return self.send(200, out)
        if u.path == "/api/leases":
            return self.send(200, leases_all())
        if u.path == "/api/ks":
            return self.send(200, {"levels": ks_status(), "app": KS_STATE})
        if u.path == "/api/rules":
            return self.send(200, rules_data("fresh" in q))
        if u.path == "/api/ops":
            return self.send(200, ops_data())
        if u.path == "/api/assets":
            return self.send(200, assets_data())
        if u.path == "/api/cloudcut":
            return self.send(200, {"on": cut_status()})
        if u.path == "/api/kstest":
            site = q.get("site", "")
            if site not in KS_SITES:
                return self.send(400, {"error": "unknown site"})
            return self.send(200, ks_test_now(site))
        if u.path == "/api/sfostate":
            return self.send(200, {"units": sfo_state()})
        if u.path == "/api/pra":
            m = q.get("min", "30")
            return self.send(200, pra_status(int(m) if m.isdigit() and 1 <= int(m) <= 240 else 30))
        if u.path == "/api/pracfg":
            return self.send(200, PRA)
        if u.path == "/api/qstate":
            return self.send(200, q_status())
        if u.path == "/api/evidence":
            return self.send(200, evidence_data())
        if u.path == "/api/enfstate":
            return self.send(200, enf_state())
        if u.path == "/api/preflight":
            return self.send(200, preflight())
        if u.path == "/api/job":
            j = JOBS.get(q.get("id", ""))
            return self.send(200 if j else 404, j or {"error": "no job"})
        return self.send(404, {"error": "not found"})

    def do_POST(self):
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            body = {}
        if any(not j["done"] and j["kind"] in ("ks", "decoy") for j in JOBS.values()) and u.path in ("/api/ks", "/api/decoy"):
            return self.send(409, {"error": "a kill-switch demo is already running"})
        if u.path == "/api/ks":
            site, level = body.get("site"), body.get("level")
            if site not in KS_SITES or level not in LEVELS[1:]:
                return self.send(400, {"error": "bad site/level"})
            tests = KS_SITES[site]["tests"]
            settle = int(CFG["killswitch"].get("settle", 45))
            return self.send(200, {"job": new_job("ks", job_ks, site, level, tests, settle)})
        if u.path == "/api/ks-green":
            site = body.get("site")
            if site not in KS_SITES:
                return self.send(400, {"error": "bad site"})
            ks_set(site, "green")
            return self.send(200, {"ok": True})
        if u.path == "/api/decoy":
            return self.send(200, {"job": new_job("decoy", job_decoy, int(CFG["killswitch"].get("settle", 45)))})
        if u.path == "/api/hatest":
            if body.get("stop"):
                for j in JOBS.values():
                    if j["kind"] == "ha" and not j["done"]:
                        j["stop"] = True
                return self.send(200, {"ok": True})
            if any(not j["done"] and j["kind"] == "ha" for j in JOBS.values()):
                return self.send(409, {"error": "an HA test is already running"})
            secs = int(body.get("seconds", 150))
            secs = max(30, min(secs, 300))
            return self.send(200, {"job": new_job("ha", job_ha, secs, "sfo-client-01")})
        if u.path == "/api/cloudcut":
            if any(not j["done"] and j["kind"] in ("cut", "ks", "decoy") for j in JOBS.values()):
                return self.send(409, {"error": "another live demo job is running"})
            sc = next(s for s in CFG["scenarios"] if s.get("cut"))
            return self.send(200, {"job": new_job("cut", job_cut, [t["id"] for t in sc["tests"]], sc.get("recover", []), 20)})
        if u.path in ("/api/reset", "/api/spoof"):
            if any(not j["done"] and j["kind"] in ("cut", "ks", "decoy", "reset", "spoof", "ha") for j in JOBS.values()):
                return self.send(409, {"error": "another live demo job is running"})
            if u.path == "/api/reset":
                return self.send(200, {"job": new_job("reset", job_reset)})
            return self.send(200, {"job": new_job("spoof", job_spoof, [t["id"] for t in SPOOF.get("tests", [])])})
        if u.path in ("/api/quarantine", "/api/qrelease"):
            host = body.get("host")
            h = HOSTS.get(host) or {}
            if not h.get("ct") or h.get("site") not in Q_SITES or host in ("ot-decoy-01",):
                return self.send(400, {"error": "pick a St. Louis or Dallas device"})
            if u.path == "/api/qrelease":
                rc, out = node_cmd("pve", [QCALL, "release", json.dumps({"site": h["site"], "ip": host_ip(host)[0], "host": host})], 70)
                log("quarantine-release", host=host)
                return self.send(200, q_json(out))
            if any(not j["done"] and j["kind"] in ("quarantine", "enforce", "ks", "decoy", "cut", "spoof", "reset") for j in JOBS.values()):
                return self.send(409, {"error": "another live demo job is running"})
            return self.send(200, {"job": new_job("quarantine", job_quarantine, host, int(body.get("settle", 20)))})
        if u.path == "/api/enforce":
            rule, mode = str(body.get("rule") or ""), body.get("mode")
            if mode not in ("enforce", "monitor") or rule not in enf_candidates():
                return self.send(400, {"error": "pick a site rule from the list and enforce or monitor"})
            if any(not j["done"] and j["kind"] in ("enforce", "quarantine", "ks", "decoy", "cut", "spoof", "reset") for j in JOBS.values()):
                return self.send(409, {"error": "another live demo job is running"})
            return self.send(200, {"job": new_job("enforce", job_enforce, rule, mode, int(body.get("settle", 25)),
                                                  str(body.get("reason") or "")[:200])})
        if u.path == "/api/renew":
            host = body.get("host")
            if host not in HOSTS or not HOSTS[host].get("ct"):
                return self.send(400, {"error": "unknown host"})
            if any(not j["done"] and j["kind"] == "renew" and j.get("host") == host for j in JOBS.values()):
                return self.send(409, {"error": "already renewing"})
            jid = new_job("renew", job_renew, host)
            JOBS[jid]["host"] = host
            return self.send(200, {"job": jid})
        return self.send(404, {"error": "not found"})


if __name__ == "__main__":
    # no watchdog: a kill-switch level stays until a person releases it
    threading.Thread(target=lambda: list(POOL.map(host_ip, [k for k, v in HOSTS.items() if v.get("ct")])), daemon=True).start()
    if os.path.exists(CUT):
        cut_set(False)   # never start with a site left offline by an interrupted demo
    log("start", port=PORT)
    print(f"ztbdemo listening on 0.0.0.0:{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()

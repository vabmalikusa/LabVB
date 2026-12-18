"""ZTB device quarantine guard: turns an EDR detection into a one-device quarantine.

Runs next to ZTB Watch and the kill-switch guard and reuses their API login
(config.yaml `ztb:` section) and token (KS_TOKEN). Where the kill switch locks a
whole site, this isolates ONE endpoint: the device the EDR flagged. Its
neighbours keep running.

    python3 -m ztbwatch.quarantine -c /opt/ztb-watch/config.yaml

Flow for a detection:
  1. find the device by IP in the site's active-device list (gives its MAC)
       GET <base>/api/v2/devices/active?site_id=...      (zscaler-sdk-python ztb.devices)
  2. quarantine it the way the console's own button does
       PUT <base>/api/v2/groups/quarantine-mac  {"client_mac","quarantine":true,"site_id"}
     (MAC goes into System-Quarantined-Macs-Group; release = same call with quarantine:false)
  3. read the device again and report is_quarantined

Only a person releases a device: POST /release (or the console).

Endpoints (all but /health need the token, as `X-KS-Token` or `Authorization: Bearer`):
    GET  /health
    GET  /status                     quarantined devices + recent events
    POST /quarantine {"site","ip","host"?,"source"?,"reason"?,"detection"?}
    POST /release    {"site","ip"}
    GET  /rule?name=<rule>           current action(s) of one site rule
    POST /enforce    {"name","reason"?}   monitor first, then enforce: set the rule's action to drop
    POST /monitor    {"name","reason"?}   back to accept (still logged)
Rule flips use the console's own calls: GET /api/v2/group-policies/name/<name>, then PUT /api/v2/group-policies/bulk.
Note: ZTB resets a rule's hit counter when the rule is changed.
System, kill-switch, NAC and quarantine rules are refused.
"""
import argparse
import hmac
import json
import logging
import os
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import config, notify
from .api import ApiError, ZtbClient

log = logging.getLogger("ztbwatch.quarantine")

DEFAULTS = {
    "enabled": True,
    "dry_run": False,
    "listen": "0.0.0.0",
    "port": 8091,
    "token": "",
    "sites": {},                                   # name -> ZTB site id (defaults to killswitch.sites)
    "device_list": "/api/v2/devices/active",
    "device_params": {"site_id": "{site_id}", "search": "{ip}"},
    # The call the ZTB console's own "Quarantine device" button makes (found in its code, 2026-12-17):
    # the device's MAC goes into the built-in System-Quarantined-Macs-Group and its System-Quarantined policy.
    "set": {"method": "PUT", "path": "/api/v2/groups/quarantine-mac",
            "body": {"client_mac": "{mac}", "quarantine": True, "site_id": "{site_id}"}},
    "clear": {"method": "PUT", "path": "/api/v2/groups/quarantine-mac",
              "body": {"client_mac": "{mac}", "quarantine": False, "site_id": "{site_id}"}},
    "allowed_sources": ["edr", "siem", "soar", "manual", "test"],
    "notify": True,
    "event_log": "data/quarantine.jsonl",
    "keep_events": 50,
}


def _fill(v, ctx):
    if isinstance(v, str):
        for k, x in ctx.items():
            v = v.replace("{" + k + "}", str(x))
        return v
    if isinstance(v, dict):
        return {k: _fill(x, ctx) for k, x in v.items()}
    if isinstance(v, list):
        return [_fill(x, ctx) for x in v]
    return v


def _rows(res):
    """Device lists come back as a bare list or wrapped (result/data/items/content)."""
    if isinstance(res, list):
        return res
    if isinstance(res, dict):
        for k in ("rows", "result", "data", "items", "content", "devices", "list"):
            v = res.get(k)
            if isinstance(v, list):
                return v
            if isinstance(v, dict):
                r = _rows(v)
                if r:
                    return r
    return []


class QGuard:
    def __init__(self, cfg, client):
        q = dict(DEFAULTS)
        q.update(cfg.get("quarantine") or {})
        if not q.get("sites"):
            q["sites"] = (cfg.get("killswitch") or {}).get("sites") or {}
        tok = str(q.get("token") or (cfg.get("killswitch") or {}).get("token") or "")
        if not tok or tok.startswith("${"):
            tok = os.environ.get("KS_TOKEN", "")
        q["token"] = tok
        self.q, self.cfg, self.client = q, cfg, client
        self.lock = threading.Lock()
        self.events = []
        self.held = {}          # ip -> record of the device we quarantined
        self._load_history()

    def _load_history(self):
        """Reload recent events (and still-held devices) from the event log, so a restart keeps the record."""
        path = self.q.get("event_log")
        if not path or not os.path.exists(path):
            return
        try:
            with open(path, encoding="utf-8") as fh:
                lines = fh.readlines()[-500:]
        except OSError:
            return
        for line in lines:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            self.events.append(rec)
            if rec.get("action") == "quarantined":
                self.held[rec.get("ip")] = rec
            elif rec.get("action") == "released":
                self.held.pop(rec.get("ip"), None)
        del self.events[:-int(self.q["keep_events"])]

    def resolve(self, site):
        site = str(site or "")
        sites = {str(k): str(v) for k, v in (self.q.get("sites") or {}).items()}
        if site in sites:
            return site, sites[site]
        for name, sid in sites.items():
            if sid == site or name.lower() == site.lower():
                return name, sid
        raise KeyError(f"unknown site {site!r}; configured: {', '.join(sites) or 'none'}")

    def call(self, method, path, body=None, params=None):
        c = self.client
        if method == "GET":
            return c.get(path, params or {})
        if not c._token or time.time() >= c._token_exp:
            c._login()
        url = c.base + path
        hdr = lambda: {"Authorization": f"Bearer {c._token}"}
        try:
            return c._http(method, url, body=body if body is not None else {}, headers=hdr())
        except ApiError as e:
            if "HTTP 401" not in str(e):
                raise
            c._login()
            return c._http(method, url, body=body if body is not None else {}, headers=hdr())

    def find(self, sid, ip):
        params = _fill(self.q["device_params"], {"site_id": sid, "ip": ip})
        res = self.call("GET", self.q["device_list"], params=params)
        for d in _rows(res):
            dip = str(d.get("ip_address") or d.get("ipAddress") or d.get("ip") or "").split("/")[0]
            if dip == ip:
                return d
        return None

    def act(self, ev, release=False):
        name, sid = self.resolve(ev.get("site"))
        ip = str(ev.get("ip") or "").split("/")[0]
        if not ip:
            raise ValueError("ip is required")
        source = str(ev.get("source") or ("manual" if release else "edr"))
        if not release and source not in self.q["allowed_sources"]:
            raise ValueError(f"source {source!r} not allowed")
        rec = {"time": time.time(), "site": name, "ip": ip, "host": ev.get("host"), "source": source,
               "action_req": "release" if release else "quarantine",
               "reason": str(ev.get("reason") or "")[:300], "detection": ev.get("detection")}
        t0 = time.time()
        with self.lock:
            try:
                dev = self.find(sid, ip)
            except ApiError as e:
                dev, rec["lookup_error"] = None, str(e)[-200:]
            rec["device_id"] = dev.get("id") if dev else None
            rec["hostname"] = (dev or {}).get("hostname")
            rec["before"] = (dev or {}).get("is_quarantined")
            rec["mac"] = (dev or {}).get("mac")
            spec = self.q["clear" if release else "set"]
            if not dev:
                rec["action"], rec["note"] = "failed", f"no active device with IP {ip} at {name}"
            elif not spec.get("path"):
                rec["action"], rec["note"] = "not-configured", "quarantine call not set in config (quarantine.set/clear)"
            elif not release and rec["before"] is True:
                rec["action"], rec["note"] = "none", "already quarantined"
            elif self.q["dry_run"]:
                rec["action"], rec["note"] = "dry-run", f"would {rec['action_req']} {ip}"
            else:
                ctx = {"device_id": dev.get("id"), "site_id": sid, "ip": ip,
                       "mac": str(dev.get("mac") or ev.get("mac") or "").lower()}
                try:
                    self.call(spec.get("method", "PUT").upper(), _fill(spec["path"], ctx), _fill(spec.get("body") or {}, ctx))
                    rec["action"] = "released" if release else "quarantined"
                    rec["note"] = "API call accepted"
                except ApiError as e:
                    rec["action"], rec["note"] = "failed", str(e)[-300:]
            if rec["action"] in ("quarantined", "released"):
                try:
                    d2 = self.find(sid, ip)
                    rec["after"] = (d2 or {}).get("is_quarantined")
                except ApiError:
                    rec["after"] = None
                if release:
                    self.held.pop(ip, None)
                else:
                    self.held[ip] = rec
            rec["ms"] = int((time.time() - t0) * 1000)
            self._record(rec)
        log.warning("%s %s at %s: %s (%s, %s ms)", rec["action"], ip, name, rec["note"], source, rec["ms"])
        if rec["action"] in ("quarantined", "released", "failed") and self.q.get("notify", True):
            threading.Thread(target=self._notify, args=(rec,), daemon=True).start()
        return rec

    def _record(self, rec):
        self.events.append(rec)
        del self.events[:-int(self.q["keep_events"])]
        path = self.q.get("event_log")
        if path:
            try:
                os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec) + "\n")
            except OSError as e:
                log.error("event log: %s", e)

    def _notify(self, rec):
        verb = {"quarantined": "Device quarantined", "released": "Device released",
                "failed": "Device quarantine FAILED"}[rec["action"]]
        who = rec.get("hostname") or rec.get("host") or rec["ip"]
        detail = [f"Device: {who} ({rec['ip']}) at {rec['site']}", f"Source: {rec['source']}"]
        if rec.get("reason"):
            detail.append(f"Reason: {rec['reason']}")
        detail.append(f"Result: {rec['note']} (is_quarantined: {rec.get('before')} -> {rec.get('after')})")
        detail.append("The rest of the site keeps running. Release from the ZTB console or POST /release once the device is clean.")
        c = {"title": f"{verb}: {who} at {rec['site']}", "severity": "critical" if rec["action"] != "released" else "info",
             "site": rec["site"], "since": rec["time"], "detail": "\n".join(detail)}
        for ch, err in notify.dispatch(self.cfg.get("notify") or {}, "fire" if rec["action"] != "released" else "resolve", c):
            if err:
                log.error("notify %s: %s", ch, err)

    # ---- monitor first, then enforce: flip one logged site rule between accept and drop ----
    _NOFLIP = ("system-", "ks-", "edr-", "dal-edr-", "nac-")

    def rule_get(self, name):
        r = self.call("GET", "/api/v2/group-policies/name/" + urllib.parse.quote(name, safe=""))
        return r.get("result", r) if isinstance(r, dict) else r

    @staticmethod
    def _bulk_body(cur, want):
        """The flat object the console's own editor sends to PUT /api/v2/group-policies/bulk."""
        pol = cur.get("policy") or {}
        rs = cur.get("policy_rules") or []
        r0 = rs[0] if rs else {}
        uniq = lambda key: sorted({r.get(key) for r in rs if r.get(key) not in (None, 0)})
        return {
            "sequence_number": r0.get("sequence_number"), "name": pol.get("name"),
            "src_group_negate": bool(r0.get("src_group_negate")), "src_group_id_set": uniq("src_group_id"),
            "dst_group_id_set": uniq("dst_group_id"), "dst_group_negate": bool(r0.get("dst_group_negate")),
            "action": want, "site_id": r0.get("site_id"),
            "dst_port_group_id": r0.get("dst_port_group_id") or 0, "dst_port_group_negate": bool(r0.get("dst_port_group_negate")),
            "ts_group_id": r0.get("ts_group_id") or 0, "type": pol.get("type") or "user",
            "rks": cur.get("rks") or {"green": True, "yellow": False, "orange": False, "red": False},
            "policy_description": pol.get("policy_description") or "",
            "disable_log_throttling": True, "disable_logging": False,
            "src_zone_group_id": r0.get("src_zone_group_id") or 0, "src_zone_group_negate": bool(r0.get("src_zone_negate")),
            "dst_zone_group_id": r0.get("dst_zone_group_id") or 0, "dst_zone_group_negate": bool(r0.get("dst_zone_negate")),
            "dst_app_segment_id_set": uniq("dst_app_segment_id"), "policy_id": pol.get("policy_id"),
        }

    def rule_mode(self, ev, mode):
        """mode 'enforce' -> every policy_rule action 'drop'; 'monitor' -> 'accept'. Logging is forced on."""
        name = str(ev.get("name") or "").strip()
        if not name:
            raise KeyError("name required")
        low = name.lower()
        if low.startswith(self._NOFLIP) or "ks-" in low or "quarantine" in low:
            raise ValueError(f"{name} is a protected rule (system, kill switch, quarantine or NAC)")
        cur = self.rule_get(name)
        pol = cur.get("policy") or {}
        if pol.get("type") != "user" or pol.get("template_id"):
            raise ValueError(f"{name} is not a site (user) rule")
        want = "drop" if mode == "enforce" else "accept"
        before = sorted({r.get("action") for r in cur.get("policy_rules") or []})
        rec = {"time": time.time(), "kind": "rule-mode", "name": name, "mode": mode, "source": ev.get("source") or "api",
               "reason": str(ev.get("reason") or "")[:300], "before": before, "action": "failed", "note": ""}
        if self.q["dry_run"]:
            rec.update(action="dry-run", note=f"would set {name} to {want}")
        elif before == [want]:
            rec.update(action="none", after=before, note=f"{name} already {want}")
        else:
            body = self._bulk_body(cur, want)
            t0 = time.time()
            try:
                self.call("PUT", "/api/v2/group-policies/bulk", body=[body])
                after = sorted({r.get("action") for r in (self.rule_get(name).get("policy_rules") or [])})
                rec.update(after=after, ms=int((time.time() - t0) * 1000),
                           action=("enforced" if mode == "enforce" else "monitoring") if after == [want] else "failed",
                           note=f"{name}: {'/'.join(before)} -> {'/'.join(after)}")
            except ApiError as e:
                rec["note"] = str(e)[:300]
        log.info("rule-mode %s %s: %s %s", mode, name, rec["action"], rec["note"])
        self._record(rec)
        return rec

    def status(self):
        return {"dry_run": self.q["dry_run"], "configured": bool(self.q["set"].get("path")),
                "quarantined": list(self.held.values()), "events": self.events[-20:]}


def make_handler(g):
    class H(BaseHTTPRequestHandler):
        server_version = "ztb-quarantine/1.0"

        def log_message(self, fmt, *a):
            log.info("%s %s", self.address_string(), fmt % a)

        def _send(self, code, obj):
            data = json.dumps(obj, indent=1).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _authed(self):
            tok = self.headers.get("X-KS-Token") or ""
            auth = self.headers.get("Authorization") or ""
            if auth.lower().startswith("bearer "):
                tok = tok or auth[7:].strip()
            return bool(g.q["token"]) and hmac.compare_digest(tok, g.q["token"])

        def do_GET(self):
            if self.path == "/health":
                return self._send(200, {"ok": True, "dry_run": g.q["dry_run"], "configured": bool(g.q["set"].get("path"))})
            if not self._authed():
                return self._send(401, {"error": "token required"})
            if self.path == "/status":
                return self._send(200, g.status())
            if self.path.startswith("/rule?"):
                q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                try:
                    cur = g.rule_get((q.get("name") or [""])[0])
                    return self._send(200, {"name": cur.get("policy", {}).get("name"),
                                            "actions": sorted({r.get("action") for r in cur.get("policy_rules") or []}),
                                            "logging": not (cur.get("policy") or {}).get("disable_logging")})
                except Exception as e:
                    return self._send(404, {"error": str(e)[:200]})
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.path not in ("/quarantine", "/release", "/enforce", "/monitor"):
                return self._send(404, {"error": "not found"})
            if not self._authed():
                log.warning("rejected %s from %s: bad token", self.path, self.address_string())
                return self._send(401, {"error": "token required"})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if n > 16384:
                    raise ValueError("body too large")
                ev = json.loads(self.rfile.read(n) or b"{}") if n else {}
                if self.path in ("/enforce", "/monitor"):
                    rec = g.rule_mode(ev, self.path[1:])
                    return self._send(502 if rec["action"] == "failed" else 200, rec)
                rec = g.act(ev, release=(self.path == "/release"))
                code = 502 if rec["action"] == "failed" else 501 if rec["action"] == "not-configured" else 200
                return self._send(code, rec)
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                return self._send(400, {"error": str(e)})

    return H


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ztbwatch.quarantine", description=__doc__.split("\n")[0])
    ap.add_argument("-c", "--config", default="config.yaml")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg, problems = config.load(args.config)
    g = QGuard(cfg, ZtbClient(cfg["ztb"]))
    if args.dry_run:
        g.q["dry_run"] = True
    if not g.q["token"]:
        log.error("no token: KS_TOKEN must be set in .env")
        return 2
    if not g.q["sites"]:
        log.error("no sites (quarantine.sites or killswitch.sites)")
        return 2
    srv = ThreadingHTTPServer((g.q["listen"], int(g.q["port"])), make_handler(g))
    log.info("quarantine guard on %s:%s, sites %s, configured=%s, dry_run=%s", g.q["listen"], g.q["port"],
             ", ".join(g.q["sites"]), bool(g.q["set"].get("path")), g.q["dry_run"])
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

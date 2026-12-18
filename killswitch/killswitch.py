"""ZTB kill-switch guard: turns a detection into a Ransomware Kill Switch change.

Runs next to ZTB Watch and reuses its API login (config.yaml `ztb:` section).
Detections arrive as HTTP POSTs from decoy sensors or from an EDR, SIEM or
SOAR webhook. The guard looks up the site, reads its current level and, when
the detection asks for a higher one, sets it through the same API call the
console uses:

    PUT <base>/api/v3/ransomware-kill/state/{site_id}/{color}

It only escalates. Going back down (to green) is a person's decision:
POST /reset, or the dial in the console.

    python3 -m ztbwatch.killswitch -c /opt/ztb-watch/config.yaml

Endpoints (all but /health need the token, as `X-KS-Token: <token>` or
`Authorization: Bearer <token>`):

    GET  /health                      liveness, no token
    GET  /status                      level per site + recent events
    POST /trigger  {"site","source","level"?,"attacker"?,"port"?,"reason"?}
    POST /reset    {"site","level"?}  manual change, may go down (default green)
"""
import argparse
import hmac
import json
import logging
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import config, notify
from .api import ApiError, ZtbClient

log = logging.getLogger("ztbwatch.killswitch")

LEVELS = ["green", "yellow", "orange", "red"]
RANK = {c: i for i, c in enumerate(LEVELS)}

DEFAULTS = {
    "enabled": True,
    "dry_run": False,
    "listen": "0.0.0.0",
    "port": 8090,
    "token": "",
    "path_state": "/api/v3/ransomware-kill/state/",
    "path_set": "/api/v3/ransomware-kill/state/{site_id}/{color}",
    "sites": {},                       # name -> ZTB site id
    "default_site": "",
    "source_levels": {"decoy": "red"},  # detection source -> level it asks for
    "default_level": "orange",
    "notify": True,
    "event_log": "data/killswitch.jsonl",
    "keep_events": 50,
}


class Guard:
    def __init__(self, cfg, client):
        ks = dict(DEFAULTS)
        ks.update(cfg.get("killswitch") or {})
        tok = str(ks.get("token") or "")
        if not tok or tok.startswith("${"):
            tok = os.environ.get("KS_TOKEN", "")
        ks["token"] = tok
        self.ks, self.cfg, self.client = ks, cfg, client
        self.lock = threading.Lock()
        self.events = []

    # -- sites ----------------------------------------------------------------
    def resolve(self, site):
        site = str(site or self.ks.get("default_site") or "")
        sites = {str(k): str(v) for k, v in (self.ks.get("sites") or {}).items()}
        if site in sites:
            return site, sites[site]
        for name, sid in sites.items():
            if sid == site or name.lower() == site.lower():
                return name, sid
        raise KeyError(f"unknown site {site!r}; configured: {', '.join(sites) or 'none'}")

    # -- API ------------------------------------------------------------------
    def current(self, sid):
        res = self.client.get(self.ks["path_state"], {"site_id": sid}) or {}
        return res.get("result")

    def put(self, sid, color):
        """ZtbClient only does GET; reuse its login and transport for the PUT."""
        c = self.client
        if not c._token or time.time() >= c._token_exp:
            c._login()
        url = c.base + self.ks["path_set"].format(site_id=sid, color=color)
        try:
            return c._http("PUT", url, body={}, headers={"Authorization": f"Bearer {c._token}"})
        except ApiError as e:
            if "HTTP 401" not in str(e):
                raise
            c._login()
            return c._http("PUT", url, body={}, headers={"Authorization": f"Bearer {c._token}"})

    # -- decisions ------------------------------------------------------------
    def handle(self, ev, manual=False):
        name, sid = self.resolve(ev.get("site"))
        source = str(ev.get("source") or ("manual" if manual else "webhook"))
        want = ev.get("level") or (
            "green" if manual else
            self.ks["source_levels"].get(source, self.ks["default_level"]))
        want = str(want).lower()
        if want not in RANK:
            raise ValueError(f"level must be one of {', '.join(LEVELS)}")

        rec = {"time": time.time(), "site": name, "site_id": sid, "source": source,
               "wanted": want, "attacker": ev.get("attacker"), "port": ev.get("port"),
               "reason": str(ev.get("reason") or "")[:300]}
        t0 = time.time()
        with self.lock:
            try:
                before = self.current(sid)
            except ApiError as e:
                before = None
                log.warning("could not read current level for %s: %s", name, e)
            rec["before"] = before
            if not manual and before in RANK and RANK[want] <= RANK[before]:
                rec["action"] = "none"
                rec["note"] = f"already at {before}"
            elif self.ks["dry_run"]:
                rec["action"] = "dry-run"
                rec["note"] = f"would set {before} -> {want}"
            else:
                try:
                    self.put(sid, want)
                    rec["action"] = "set"
                    rec["note"] = f"{before} -> {want}"
                except ApiError as e:
                    rec["action"] = "failed"
                    rec["note"] = str(e)[-300:]
            rec["ms"] = int((time.time() - t0) * 1000)
            self._record(rec)
        log.warning("kill switch %s %s: %s (%s, %s ms) %s", rec["action"], name,
                    rec["note"], source, rec["ms"], rec["reason"])
        if rec["action"] in ("set", "failed", "dry-run") and self.ks.get("notify", True):
            threading.Thread(target=self._notify, args=(rec,), daemon=True).start()
        return rec

    def _record(self, rec):
        self.events.append(rec)
        del self.events[:-int(self.ks["keep_events"])]
        path = self.ks.get("event_log")
        if path:
            try:
                os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec) + "\n")
            except OSError as e:
                log.error("event log: %s", e)

    def _notify(self, rec):
        verb = {"set": "Ransomware kill switch set", "failed": "Ransomware kill switch FAILED",
                "dry-run": "Ransomware kill switch (dry run)"}[rec["action"]]
        lvl = rec["wanted"].upper()
        detail = [f"Level: {rec.get('before') or '?'} -> {rec['wanted']} ({rec['note']})",
                  f"Source: {rec['source']}"]
        if rec.get("attacker"):
            detail.append(f"Offending host: {rec['attacker']}" +
                          (f" port {rec['port']}" if rec.get("port") else ""))
        if rec.get("reason"):
            detail.append(f"Reason: {rec['reason']}")
        detail.append(f"API call took {rec['ms']} ms")
        detail.append("Return to green from the ZTB console or POST /reset once the site is clean.")
        c = {"title": f"{verb}: {rec['site']} {lvl}", "severity": "critical",
             "site": rec["site"], "since": rec["time"], "detail": "\n".join(detail)}
        for ch, err in notify.dispatch(self.cfg.get("notify") or {}, "fire", c):
            if err:
                log.error("notify %s: %s", ch, err)

    def status(self):
        out = {}
        for name, sid in (self.ks.get("sites") or {}).items():
            try:
                out[name] = self.current(str(sid))
            except ApiError as e:
                out[name] = f"error: {str(e)[-120:]}"
        return {"dry_run": self.ks["dry_run"], "levels": out, "events": self.events[-20:]}


def make_handler(guard):
    class H(BaseHTTPRequestHandler):
        server_version = "ztb-ks-guard/1.0"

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
            return bool(guard.ks["token"]) and hmac.compare_digest(tok, guard.ks["token"])

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 8192:
                raise ValueError("body too large")
            raw = self.rfile.read(n) if n else b"{}"
            return json.loads(raw or b"{}")

        def do_GET(self):
            if self.path == "/health":
                return self._send(200, {"ok": True, "dry_run": guard.ks["dry_run"]})
            if not self._authed():
                return self._send(401, {"error": "token required"})
            if self.path == "/status":
                return self._send(200, guard.status())
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.path not in ("/trigger", "/reset"):
                return self._send(404, {"error": "not found"})
            if not self._authed():
                log.warning("rejected %s from %s: bad token", self.path, self.address_string())
                return self._send(401, {"error": "token required"})
            try:
                ev = self._body()
                ev.setdefault("sender", self.client_address[0])
                rec = guard.handle(ev, manual=(self.path == "/reset"))
                return self._send(200 if rec["action"] != "failed" else 502, rec)
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                return self._send(400, {"error": str(e)})

    return H


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ztbwatch.killswitch", description=__doc__.split("\n")[0])
    ap.add_argument("-c", "--config", default="config.yaml")
    ap.add_argument("--dry-run", action="store_true", help="decide and log, never change a level")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg, problems = config.load(args.config)
    for p in problems:
        log.debug("config: %s", p)
    guard = Guard(cfg, ZtbClient(cfg["ztb"]))
    if args.dry_run:
        guard.ks["dry_run"] = True
    if not guard.ks.get("enabled", True):
        log.error("killswitch.enabled is false; exiting")
        return 1
    if not guard.ks["token"]:
        log.error("no token: set KS_TOKEN in .env (killswitch.token: ${KS_TOKEN})")
        return 2
    if not guard.ks.get("sites"):
        log.error("no sites under killswitch.sites")
        return 2
    def keep_token_warm():
        # log in ahead of time so a detection costs one API call, not a login + call
        while True:
            c = guard.client
            try:
                if not c._token or time.time() >= c._token_exp - 120:
                    with guard.lock:
                        c._login()
            except Exception as e:  # noqa: BLE001 - retry next round
                log.warning("token warm-up failed: %s", e)
            time.sleep(60)

    threading.Thread(target=keep_token_warm, daemon=True).start()
    srv = ThreadingHTTPServer((guard.ks["listen"], int(guard.ks["port"])), make_handler(guard))
    log.info("kill-switch guard on %s:%s, sites %s, dry_run=%s", guard.ks["listen"],
             guard.ks["port"], ", ".join(guard.ks["sites"]), guard.ks["dry_run"])
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

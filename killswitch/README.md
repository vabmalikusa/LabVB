# Automated ransomware kill switch: STL01 lab

When an attacker touches the OT decoy, ZTB Watch flips STL01's Ransomware Kill Switch to Red through the ZTB API. Nobody has to touch the console.

```
IT endpoint (CT 102, 10.10.20.102)
   │  SMB/RDP/SSH/Modbus probe
   ▼  ZTB rule 15 KS-DECOY-TRAP (green, any → NET-DECOY-OT, accept)
OT decoy ot-decoy-01 (CT 440, 10.10.60.100/32 on VLAN 60; eth1 192.168.1.187)
   │  POST /trigger {site:STL01, source:decoy, attacker, port}   (X-KS-Token)
   ▼
ztb-ks-guard (CT 117 "ztnbranch" on dc1-ms01, 192.168.1.236:8090), next to ZTB Watch
   │  reuses ZTB Watch's API-key login
   ▼  PUT /api/v3/ransomware-kill/state/{site_id}/red
ZTB tenant → STL01 = RED, then a Gmail alert through ZTB Watch's notify channels
```

## Verified 2026-12-15

| Step | Result |
|---|---|
| Probe from CT 102 to 10.10.60.100:445 | 16:00:10.37: decoy saw the touch |
| Guard set STL01 green → red | 16:00:16.38: **~6 s from first packet to Red** (API call 5.8 s) |
| Flows at Red | T01 T08 T13 T15 T16 T19 T21 T26 all BLOCK; T07 (PLC↔PLC inside /28, L2) still ALLOW |
| Reset to green (`POST /reset`) | 0.67 s; all flows ALLOW again |
| Wrong token | HTTP 401, logged |

## API (found in the ZTB console's own code, matches the zscaler-sdk-python `ztb.ransomware_kill`)
- Read: `GET <base>/api/v3/ransomware-kill/state/?site_id=<id>` → `{"result":"green"}`
- Set: `PUT <base>/api/v3/ransomware-kill/state/<site_id>/<green|yellow|orange|red>`
- On OneAPI the prefix is `/ztb/api/v3/...` (set `killswitch.path_state` / `path_set`).
- Site IDs = the console `siteId`: STL01 4f430130-…, DAL 2a6d25c1-…, DC1 f28a59cb-…, SFO 41dc33bd-…, NYC c9a410a7-…

## Guard behaviour (`ztbwatch/killswitch.py`)
- Escalates only. A request at or below the current level does nothing. Going back down needs a person: `POST /reset`, the console dial, or Release to Green in the demo console. Since 2026-12-16 the demo console no longer returns a site to Green on its own (no watchdog).
- `source_levels`: decoy → red, edr → orange, siem → orange, test → yellow. Any other source gets `default_level` (orange). The request body can set `level` explicitly.
- Every decision is logged to `data/killswitch.jsonl` and emailed through ZTB Watch's `notify:` channels.
- Keeps the API login warm, so a detection costs one GET and one PUT.
- `dry_run: true` in config.yaml logs decisions without changing anything.

## Operating it (from pve)
- `/root/ks/ransomware-demo.sh` runs the end-to-end demo (probe, then time until Red).
- `/root/ks/kscall.sh status` shows the level per site and recent events.
- `/root/ks/kscall.sh reset '{"site":"STL01"}'` puts the site back to green.
- `/root/ks/kscall.sh trigger '{"site":"STL01","source":"edr","attacker":"10.10.20.102","reason":"Falcon high sev"}'` is what an EDR/SIEM/SOAR webhook would send.
- The token lives only in CT 117 `/opt/ztb-watch/.env` (KS_TOKEN) and CT 440 `/etc/ot-decoy.env`. The scripts read it and never print it.

## Gotchas
- A new import + reorder took about a minute to reach the appliance. The first probe right after the rule change was still dropped.
- The Debian template's sshd holds tcp/22, so it is disabled on the decoy (manage it with `pct enter 440`).
- Leave the decoy out of labcheck flows and scanners, or add the scanner's IP to `DECOY_IGNORE`. Any touch is treated as an attack.
- The decoy reports over eth1 (lab LAN), which bypasses the ZTB on purpose: a sensor's alarm channel should not depend on the network it protects.

## Customer talking point
The kill switch becomes a SOAR action. Any detection source (Zscaler Deception decoy, CrowdStrike Falcon Fusion, Sentinel/Splunk alert, or our own decoy) can call one authenticated endpoint. In about 6 seconds the site's tiered lockdown is enforced on the ZTB, with no change to the PLCs and no firewall rule pushes.

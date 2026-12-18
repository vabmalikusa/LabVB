# EDR-driven device quarantine (STL01 / DAL) — verified 2026-12-17

Quarantines ONE endpoint when an EDR flags it. The kill switch locks a whole site; this isolates only the flagged device and its neighbours keep running.

```
Simulated Falcon detection (edr-sim.sh on pve)
   │  POST /quarantine {site, ip, host, source:edr, reason, detection{...}}   (X-KS-Token)
   ▼
ztb-quarantine guard (CT 117 on dc1, 192.168.1.236:8091), next to the kill-switch guard; same ZTB login + KS_TOKEN
   │  1. GET  /api/v2/devices/active?site_id=<site>&search=<ip>   → {"result":{"count","rows":[{id, mac, ip_address, is_quarantined, ...}]}}
   │  2. PUT  /api/v2/groups/quarantine-mac {"client_mac":<mac>,"quarantine":true,"site_id":<site>}
   ▼
ZTB: MAC added to System-Quarantined-Macs-Group ("Quarantined Macs"). Release = same PUT with "quarantine": false.
   ▼
Rule 1 on each site: EDR-QUARANTINE-ALL-DROP (STL01) / DAL-EDR-QUARANTINE-ALL-DROP (DAL)
   Source = Quarantined Macs · Destination = All IPv4 Networks · Ports = All · Drop · logging on
```
The PUT is what the console's own "Quarantine device" button sends (found in its code: groupRouterService.putQuarantineMac).

## Verified run: it-endpoint-stl-01 (10.10.20.102)
| | Result |
|---|---|
| EDR alert → API accepted | 2.2 s |
| Device's working local flows | T16 (historian 443) ALLOW → BLOCK, T19 (label printer 9100) ALLOW → BLOCK: **2 of 2 cut** |
| Neighbours at STL01 | T01 T07 T08 T13 T21 T03 T09 T14: **8/8 unchanged** |
| Release | 1.0 s; T16, T19 ALLOW again |

## Run 2 with the rule-1 drop added (internet cut too)
| | Result |
|---|---|
| Device's flows | T16 ALLOW → BLOCK, T19 ALLOW → BLOCK, **G03 internet via ZIA → BLOCK**: **3 of 3 cut** |
| DNS (Z01) | still answers: the ZTB appliance itself serves branch DNS, so the device can resolve names but cannot connect anywhere |
| Neighbours at STL01 | **8/8 unchanged** |
| Release | API accepted; device back to normal |

## Findings
- **The built-in quarantine alone leaves the internet open.** The system rule System-Quarantined-Macs-* (drop) sits at the very bottom of every site policy (seq 2147483646, 0 hits), so the normal allow rules above it still match the device's internet traffic. **Fix (done):** a user rule at position 1 on each site with source "Quarantined Macs" → All IPv4, all ports, Drop. With it, G03 (internet via ZIA) is blocked too. Keep it at rule 1 whenever rules are reordered.
- Rule names are unique across the tenant, so the Dallas copy is named DAL-EDR-QUARANTINE-ALL-DROP.
- DAL rule committed; not yet traffic-tested with a DAL device.
- `is_quarantined` in `/api/v2/devices/active` stayed `false` during the quarantine, so it is not a reliable read-back. Proof is the traffic test, not the flag.
- The device list ignores nothing useful without `search=<ip>`: `site_id` alone returned all 72 devices.

## Operating it
- Demo console → Kill switch tab → "EDR-driven quarantine" card: pick a device, **Send simulated EDR alert**, then **Release device**. Traffic tab shows a pulsing QUARANTINED ring (360° view) and "1 device quarantined" in the KPI strip.
- CLI from pve: `/root/ks/edr-sim.sh STL01 10.10.20.102 it-endpoint-stl-01`, `/root/ks/qcall.sh status`, `/root/ks/qcall.sh release '{"site":"STL01","ip":"10.10.20.102"}'`.
- A real EDR/SOAR webhook posts the same JSON to `http://192.168.1.236:8091/quarantine` with the `X-KS-Token` header.
- Only a person releases. No automatic release.

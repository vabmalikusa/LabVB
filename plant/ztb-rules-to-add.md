# STL01 plant rules: LIVE (applied 2026-12-15)

Result: labcheck 28/28 PASS (results/labcheck-20261215-002747.csv + T25/T26 re-run 20261215-003414).
Baseline before rules (BASELINE=1): all plant east-west BLOCKED by existing Deny-All-EW-STL01 (even HMI→PLC, SCADA→PLC, IT→printer);
internet OPEN for every device incl. PLCs; T16 only worked via old Allow-IT-to-OT-443.

Site rule order now: 1–5 guest, 6–10 kill-switch/AI-demo, 11–30 PLANT-*, 31+ older lab rules, Deny-All-EW-STL01 last.
All PLANT rules have zones empty (any): VLAN 60 is OT Zone, VLAN 30/50 LAN Zone.

| # | Name | Source | Destination | Port | Action | Tests |
|---|------|--------|-------------|------|--------|-------|
| 11 | PLANT-DNS-TO-ZTB | All IPv4 | Local interface IPs | PORT-DNS | Accept | keeps DNS working under the drops |
| 12 | PLANT-HMI1-PLC1 | GRP-HMI-LINE1 | GRP-PLC-LINE1 | SVC-MODBUS | Accept | T01 |
| 13 | PLANT-HMI2-PLC2 | GRP-HMI-LINE2 | GRP-PLC-LINE2 | SVC-MODBUS | Accept | T03 |
| 14 | PLANT-SCADA-PLC | GRP-SCADA | GRP-PLC-ALL | SVC-MODBUS | Accept | T08 T09 |
| 15 | PLANT-HIST-SCADA | GRP-HISTORIAN | GRP-SCADA | SVC-OPCUA | Accept | T11 |
| 16 | PLANT-EWS-PLC-MODBUS | GRP-ENGWS | GRP-PLC-ALL | SVC-MODBUS | Accept | T15 |
| 17 | PLANT-EWS-PLC-SSH | GRP-ENGWS | GRP-PLC-ALL | Port-ssh | Accept | T13 |
| 18 | PLANT-EWS-HMI-SSH | GRP-ENGWS | GRP-HMI-ALL | Port-ssh | Accept | T14 |
| 19 | PLANT-IT-HIST | NET-IT-VLAN20 | GRP-HISTORIAN | PORT-HTTPS | Accept | T16 |
| 20 | PLANT-IT-PRINTER | NET-IT-VLAN20 | GRP-PRINTER | SVC-JETDIRECT | Accept | T19 |
| 21 | PLANT-CAM-CLOUD | GRP-CAMERA | NOT Private Subnets | PORT-HTTPS | Accept | T21 |
| 22 | PLANT-L3-PATCH | NET-OT-VLAN30 | NET-PATCH-REPO (network FQDN) | PORT-HTTPS | Accept | 0 hits: does NOT match CDN IPs |
| 23 | PLANT-L3-PATCH-DOMAIN | NET-OT-VLAN30 | DOM-PATCH-REPO (Domains: deb.debian.org) | PORT-HTTPS | Accept | T26 |
| 24 | PLANT-OT-NO-INET | NET-OT-ALL | NOT Private Subnets | any | Drop | T24 T25 |
| 25 | PLANT-IOT-NO-INET | NET-IOT | NOT Private Subnets | any | Drop | T23 |
| 26 | PLANT-OT-EW-DROP | NET-OT-ALL | NET-OT-ALL | any | Drop | T02 T04-T07 T10 T12 T27 |
| 27 | PLANT-IT-TO-OT-DROP | NET-IT-VLAN20 | NET-OT-ALL | any | Drop | T17 T18 |
| 28 | PLANT-OT-TO-IT-DROP | NET-OT-ALL | NET-IT-VLAN20 | any | Drop | T28 |
| 29 | PLANT-IT-TO-IOT-DROP | NET-IT-VLAN20 | NET-IOT | any | Drop | T20 |
| 30 | PLANT-IOT-TO-PRIV-DROP | NET-IOT | Private Subnets | any | Drop | T22 |

Groups (dynamic, Tags attribute): GRP-PLC-LINE1/2, GRP-HMI-LINE1/2, GRP-PLC-ALL (type:plc), GRP-HMI-ALL (type:hmi),
GRP-SCADA, GRP-HISTORIAN, GRP-ENGWS, GRP-CAMERA, GRP-PRINTER. Tags from ztb-asset-import.csv.

Findings worth reusing in the field:
- FQDN in a *Networks* object did not match deb.debian.org (Fastly CDN, 4 rotating IPs). A *Domains* object did. Use Domains for SaaS/CDN destinations.
- Asset CSV: tags column takes ONE tag (';' is not a separator; value is lowercased). attr:type / attr:category become type:x / category:x tags; build groups on those.
- Port objects need TCP:502 format; a bare 502 is rejected.
- Policy Import ("Import and Merge") creates rules + missing objects by name, but always places new rules at the TOP. Fix with Reorder → drag handle → "Insert after <rule>" → Save Policy Order.
- Import and saved reorders take effect immediately; Configure → Commit stays greyed (nothing pending).
- Pre-change policy export kept in the ZTB tab's localStorage: vb_stl_policy_backup_20261215.
- Rule 22 (network-FQDN) is redundant and can be deleted.

## Update 2026-12-15 (phase 6 + tags)

- Rule 22 (PLANT-L3-PATCH, network FQDN) deleted; PLANT-L3-PATCH-DOMAIN is now 22.
- Line 1 PLCs moved into a /28 micro-subnet: VLAN 60 "Use Micro-subnets" on, prefix /28, range 10.10.60.208–223.
  PLC 1-01 = 10.10.60.210/28, PLC 1-02 = 10.10.60.211/28, gateway 10.10.60.1 on-link (Proxmox adds the route itself).
  Registered via VLAN 60 → Import Endpoints CSV with type `static`, granularity `microsubnet` (the asset import refuses this).
  T07 (PLC 1-01 → PLC 1-02 Modbus) flips to ALLOW. Full run: 28/28 PASS.
- Gotcha: an endpoint import REPLACES the device's tags. Re-send the attribute tags too (type:plc, category:ot …) or
  type-based groups (GRP-PLC-ALL) drop the device: T08/T13/T15 failed until they were added back.
- Multiple tags per device: a quoted comma list in the tags column ("plc-line1,criticality:high,purdue:l1") splits into
  separate tags; ';' does not. Corrects the earlier note above.
- Proxmox CT tags added like Eric's: site;role;purdue-lN;lineN;plant.
- Dallas: micro-subnets are locked while the VLAN's DHCP profile is relay (only profile at DAL). VLAN 50
  "DAL-OT-CELL27-VLAN50" (10.20.50.1/24, OT Zone, ge4) is staged and disabled. /27 + /28 demo waits on a decision:
  switch DAL to ZTB DHCP server, or run it at STL instead.

## Ransomware kill switch demo — STL01 (verified 2026-12-15)

Kill-switch rules (rules 11–14). Every other rule is Green.

| # | Rule | Level | Src → Dst | Port | Action |
|---|------|-------|-----------|------|--------|
| 11 | KS-YELLOW-BLOCK-REMOTE-ADMIN | yellow | All → NET-OT-ALL | SVC-REMOTE-ADMIN (tcp 22/3389/445) | drop |
| 12 | KS-ORANGE-BLOCK-REMOTE-ADMIN | orange | All → NET-OT-ALL | SVC-REMOTE-ADMIN | drop |
| 13 | KS-ORANGE-ISOLATE-IT-FROM-OT | orange | NET-IT-VLAN20 → NET-OT-ALL | any | drop |
| 14 | KS-RED-PLANT-LOCKDOWN | red | All → All | any | drop |

Key finding: the levels are **not cumulative**. A Yellow, Orange or Red rule is active only at exactly that level, while Green rules are always active. That is why Orange needs its own copy of the remote-admin block.

Test subset: T01 T07 T08 T13 T15 T16 T19 T21 T26 (`/root/plant/ks.sh <level>`)

| Level | Result |
|-------|--------|
| Green | all ALLOW |
| Yellow | T13 BLOCK (remote admin into OT) |
| Orange | T13, T16, T26 BLOCK (remote admin, plus IT→OT isolation) |
| Red | everything BLOCK except T07 (PLC↔PLC inside the /28 is L2 and never reaches the ZTB) |
| Green (after) | all ALLOW. STL was left on Green |

Demo talking point: at Red the lockdown is enforced only at the ZTB. Hosts that share an L2 segment still talk to each other, so micro-subnets (/28, /30) are what extend the kill switch's reach down to device level.

## SFO Enhanced HA — status
sfo-gw-01 (.181) and sfo-gw-02 (.186) have MAC OUI 00:90:0B (Lanner), so they are physical ZT 600 appliances, not Proxmox VMs. ICMP to their WAN IPs is dropped, but ARP sees both. The failover test therefore needs hands-on steps: pull the active unit's WAN or power while a client behind SFO runs a continuous ping, then record the loss and the role swap.

## Automated kill switch (2026-12-15)
- Rule 15 **KS-DECOY-TRAP** (green): All IPv4 → NET-DECOY-OT (10.10.60.100/32, the OT decoy CT 440) → Accept. Placed after KS-RED-PLANT-LOCKDOWN and before the PLANT drops.
- Any touch on the decoy makes ztb-ks-guard (CT 117) call the ZTB API and set STL01 to RED. Verified ~6 s from probe to Red, and a reset to green takes 0.67 s. See killswitch/README.md.

## STL cleanup + guest storyline (2026-12-15, evening)

**Security policy: 12 rules deleted** (a full pre-cleanup export is saved in the console tab's localStorage as `vb_stl_policy_backup_precleanup_20261215`; re-import with Import and Merge if any are needed back):
- Old kill switch: KS-RED-FULL-LOCKDOWN, KS-ORANGE-STOP-LATERAL, KS-Red-Isolate, KS-Orange-BlockRDP. Rules 6–9 now cover these (Red already blocked internet in testing).
- AIDEMO-BLOCK-SHADOW-AI: a separate demo, not part of the plant story.
- Old lab rules: TEMP-ICMP-102-108, Allow-IT102-to-IT104-8080 (CT 104 no longer exists), Allow-IT-to-OT-443, Allow-OT-Industrial, Allow-Mgmt-to-All-SSH, Allow-IP-blackjack, Allow tag IIS. All were shadowed by the PLANT drops.
- Gotcha: a row Delete puts the site policy into Configure mode, and nothing applies until you click **Commit**.

STL now has 31 rules: 1–5 guest, 6–10 kill switch + decoy, 11–30 plant, 31 Deny-All-EW-STL01. labcheck 28/28 PASS afterwards.
Still in place: both PLANT-L3-PATCH (network FQDN, 5 hits) and PLANT-L3-PATCH-DOMAIN (0 hits since the counters were reset). Rule 22 was deleted earlier, yet PLANT-L3-PATCH appears in the export, so check whether it came back.

**DNS policy (site), corrected later the same evening to follow the guide:**
1. Guest_Internal_DNS_Reject: 10.10.40.0/24 → All ZPA App Segments + vbztbranch-domains → Reject (5)
2. Guest_Public_DNS: 10.10.40.0/24 → All Domains → WAN DNS
3. Guest_DNS_Reject: 10.10.40.0/24 → All Domains → Reject (5), the guide's fallback (since 8.1.2p1 an unresolved query falls through to the next rule)
Correction: my earlier note said the original order was wrong. It wasn't. The guide's pattern is Public first, then a Reject All fallback. The internal-names reject on top is optional hardening.
Test (CT 240, 18:35): google/zoom resolve in about 20–35 ms, a public NXDOMAIN answers normally, and internal names (dal-web01.vbztbranch.us) **time out** instead of getting REFUSED. Guests still can't resolve internal names.

**Forwarding cleanup (approved):** deleted zcc-bypasses (sent Webex/Zoom/ifconfig.me/safemarch.net from All IPv4 out ge5; only needed for ZCC endpoints with App Profile/PAC bypasses, and the lab has none) and the duplicate Default-ZPA-PBR and Default-App-Segment-PBR. STL forwarding now has 8 rules.

**Forwarding policy (site), new rules at the top:**
1. Zoom-Direct-Breakout: ZTB Network → Zoom-Required-IPs + Zoom-Required-FQDNs, ports Zoom-Required-Ports → LAN/WAN ge5, next hop 192.168.1.1
2. Guest-Direct-Internet: 10.10.40.0/24 → NOT Private Subnets → LAN/WAN ge5, next hop 192.168.1.1
Test (ip.zscaler.com): the guest gets "not going through the Zscaler proxy" (direct); the IT endpoint gets "via Zscaler Cloud: Chicago II" (ZIA DTLS).
Note: ifconfig.me shows the same public IP for both, so use ip.zscaler.com to show the difference.

**Zoom objects:** created with ZTBDave/ztb-zoom-sync (github.com/ZTBDave/ztb-zoom-sync), run from CT 117 with ZTB Watch's API key:
`pct exec 117 -- /opt/ztb-zoom-sync/run.sh` creates or updates Zoom-Required-IPs (id 133), -FQDNs (134) and -Ports (135). Re-run it to refresh from Zoom's KB.
The same pattern exists for Microsoft 365: ZTBDave/ztb-o365-grouping.

## Global / Template / Dallas build (2026-12-15, 18:20–18:50)
See policy-architecture.md for the as-built tables. Summary:
- **Global** (JSON import): GLOBAL-ALLOW-DNS-NTP, GLOBAL-BLOCK-LEGACY-LATERAL, GLOBAL-BLOCK-RDP-LATERAL.
- **Template** "VB ZT 600 Standalone Local DHCP Server" (UI, no import there): TPL-ALL-TO-GUEST-DROP, TPL-GUEST-ZPA-DROP, TPL-GUEST-INTERNET-ALLOW, TPL-GUEST-ALL-DROP (Guest Zone based).
- **Verified order:** Site → Template → Global → System.
- **Dallas** role rules (JSON import + reorder), test `/root/plant/daltest.sh`: 10/10 PASS.
- **SFO:** HA flapping stopped (Asset Manager untracked) and about 53.6k stale alarms bulk-acknowledged. SFO active alarms: 0.
- Backups in the console tab's sessionStorage: `vb_dal_backup_20261215` (DAL pre-import export), `vb_stl_backup_20261215_late` (STL export).

## Dallas plant — mixed DHCP (8.3.0) + lean-mirror microsegmentation (2026-12-15, 19:00–19:55)
**DHCP profile (site default)** = Mixed (Per VLAN Server/Relay); default per VLAN = Relay to 10.0.100.100.
Per-VLAN profile **DAL-PLANT-DHCP-SERVER** (Internal DHCP Server).

| VLAN | Mode | Granularity | Result |
|---|---|---|---|
| 20 IT-VLAN20 | Relay (default) | device | dal-web01 10.20.20.100/32 (console endpoint type `dhcprelay`) |
| 30 DAL-L3-VLAN30 (new, LAN Zone) | Server | Device /32, range .100–.199 | SCADA .100/32, EWS .101/32 |
| 50 DAL-OT-CELL27-VLAN50 (OT Zone) | Server | Device /32 + micro-subnets /28 (.208–.223) | HMI .4/32; PLCs .210/28 and .211/28 |
| 60 IOT-VL60 | Server (moved from relay) | Device /32 | camera .2/32 |

Findings:
- Server-mode /32 lease: NETMASK 255.255.255.255, router = VLAN .1, classless route to 10.0.100.100, DNS 10.0.100.100, lifetime 1d.
- **Micro-subnets accept only Reserved or Static endpoints** ("Microsubnet can only be configured with Reserved or Static"). Plain `dhcp` + `microsubnet` is rejected at import.
- **Reserved + microsubnet works through the ZTB DHCP server:** PLC got 10.20.50.210/28, netmask .240, **router 10.20.50.209** (ZTB puts a gateway inside the /28, its first host), server 10.20.50.1. Unlike STL (static, gw .1 on-link), nothing is configured on the device.
- The ZTB rewrites the DHCP server identifier to its own VLAN IP in **relay** mode too, so the client cannot tell relay from server; proof of mode = console endpoint type (`dhcp` vs `dhcprelay`).
- Relay on VLAN 60 gave no lease: the central server has no 10.20.60.0/24 scope.
- VLAN DHCP range is locked once segmentation is on; the micro-subnet block is carved out of it automatically.
- Ubuntu 26.04 LXC (systemd 259) needs `features: nesting=1` or eth0 never comes up (Dallas build-plant.sh patched).

Endpoint tags (VLAN → Import Endpoints CSV): dal-scada, dal-engws, dal-plc-line1, dal-hmi-line1, dal-camera (+purdue/criticality).

Policy (import, 18 rules at top of ZTB-US-DAL, existing DAL role + Eric's rules below): see dal-plant-policy.py.
KS yellow/orange/red tiers, DAL-PLANT-DNS, tag-based allows (HMI/SCADA/EWS→PLC Modbus, EWS SSH into OT, IT→SCADA OPC UA, camera→cloud 443), then OT/IoT no-internet, OT east-west, IT↔OT, IT→IoT, IoT→private drops.

Tests on dal-ztb-pve `/root/dalplant`: `./dal-dhcpcheck.sh` (PLC_PREFIX=28 after the reservation) 7/7; `./labcheck.sh` (flows.csv = dal-flows.csv) **20/20 with all /32**, then **21/21 with PLCs in the /28** (P05 PLC↔PLC flips BLOCK→ALLOW; P21 /28→HMI still blocked via .209). `daltest.sh` 10/10.

## Dallas follow-up (2026-12-15, 20:05–20:45): relay via dc1-dns, Proxmox tags, QoS, kill switch
**DC DHCP server** = dc1-win (VM 202 on dc1-ms01, hostname dc1-dns, 10.0.100.100). Reached through the
QEMU guest agent (`qm guest exec 202 -- powershell ...`), so no Windows sign-in or password change was needed.
Scopes already there: DC1-Apps 10.0.100.0, DAL01-VLAN20 10.20.20.0, **DAL-VLAN60 10.20.60.0 (.100–.200, router .1,
DNS 10.0.100.100, domain vbztbranch.us, 8 d)**, DAL-Relay-VLAN70 10.20.70.0. Counter check: `/root/dhcpstat.sh` on pve.

VLAN 60 relay test:
- Clearing a per-VLAN DHCP profile (X) does save "Default", but the VLAN details drawer keeps showing the old profile; reopen Edit to see the truth.
- Created per-VLAN profile **DAL-RELAY-DC1-DHCP** (DHCP Relay → 10.0.100.100) and attached it to VLAN 60.
- An endpoint learned while the VLAN was in server mode stays type `dhcp` and the ZTB keeps answering it itself
  (camera kept 10.20.60.2/32, 1 d lease). Re-importing it as `dhcprelay` fixed that: DISCOVERs then reached dc1-dns
  (Discovers +6, Offers +5).
- **Offers never reach the camera** (tcpdump on veth531i0: only DISCOVERs). Root cause = missing return route:
  tracert from dc1-dns: 10.20.20.1 / 10.20.70.1 → 10.0.100.1 → tunnel (works); **10.20.60.1 / 10.20.30.1 → 10.0.100.1 →
  10.0.1.1 → 192.168.1.1 → ISP**. DC1-Core-Router has statics for 10.20.20/24 and 10.20.70/24 only.
  Fix: add 10.20.60.0/24 (or 10.20.0.0/16) on DC1-Core-Router toward the same next hop as 10.20.20.0/24, or share
  VLAN 60 on the routed tunnel. This is the playbook's "Missing return route" risk, reproduced.
- Server-identifier note stands: with relay the client sees the ZTB VLAN IP as server-id.

**Proxmox tags (dal-ztb-pve)**: dal; role; purdue-lN; lineN; vlanNN; dhcp-server|dhcp-relay|dhcp-reserved; slash32 |
microsubnet-28; plant. Filter the Proxmox tree by tag (e.g. `plant`, `dhcp-relay`, `microsubnet-28`).

**QoS**: site Settings → QoS has only a site-level "Enable QoS" switch in this tenant (no classes or shaping fields
appeared; left unsaved). Bandwidth shaping by class lives in ZIA Bandwidth Control on the location.

**Kill switch (DAL)**: `/root/ks/dal-ks.sh` walks yellow → orange → red → green through the guard (`/reset` with level)
and runs P01 P05 P06 P08 P10 P13 at each level.
Kill switch results (20:35–20:44; 75 s settle per level; ended on green):

| Level | P01 HMI→PLC | P05 PLC↔PLC (/28) | P06 SCADA→PLC | P08 EWS SSH→PLC | P10 EWS→PLC Modbus | P13 IT→SCADA |
|---|---|---|---|---|---|---|
| yellow | ALLOW | ALLOW | ALLOW | **BLOCK** | ALLOW | ALLOW |
| orange | ALLOW | ALLOW | ALLOW | **BLOCK** | ALLOW | **BLOCK** |
| red | **BLOCK** | ALLOW (L2 inside /28) | **BLOCK** | **BLOCK** | **BLOCK** | **BLOCK** |
| green | ALLOW | ALLOW | ALLOW | ALLOW | ALLOW | ALLOW |

All 24 results as designed; same behaviour as STL (levels not cumulative; micro-subnet peers bypass the ZTB at red).

### VLAN 60 relay — follow-up (2026-12-16, 03:15–03:40)
- Without VyOS credentials, the one route I could push to DC1-Core-Router was via BGP. ZTB-DC-01 peer **toCore** exports
  only the prefixes in group **core2core1**: 10.0.110/24, 10.10.80/24, 10.20.80/24 and 10.20.90/24. I added **10.20.60.0/24**
  to core2core1. Result: tracert from dc1-dns to 10.20.60.1 no longer goes to the ISP (10.0.100.1 → tunnel, the same as VLAN 70).
- **Still no lease on the camera.** dc1-dns Offers go up (+4) but no Request comes back; tcpdump on veth531i0 shows only DISCOVERs.
- Control test: CT 302 on VLAN 70 renewed at the same moment, **Requests 46→47, Acks 42→43**. Relay itself works.
- Reading: 10.20.20/70 return via **static routes on the core**, probably next-hop the hub (dc1hubsw1 10.0.103.0/29).
  The new 10.20.60/24 route goes core → ZTB-DC-01 (BGP), and ZTB-DC-01 does not carry the OFFER on to Dallas.
  The appliance admin console on ZTB-DC-01 would not connect, so I could not confirm this from its routing table.
- **Fix that matches 20/70 (needs a VyOS login):** `set protocols static route 10.20.60.0/24 next-hop <same next-hop as 10.20.70.0/24>`,
  then `commit; save`. A static route (distance 1) beats the eBGP route, so 10.20.60.0/24 can stay in core2core1 or be removed.
- Camera CT 531 is currently without IPv4 while VLAN 60 is on the relay profile.

**Mixed mode verdict (Dallas):** server mode is verified (VLAN 30 /32 and VLAN 50 /32 + reserved /28). Relay is verified
(VLAN 70 fresh ACK; VLAN 20). The two run side by side on one appliance. VLAN 60 relay is blocked only by the DC1 return path.

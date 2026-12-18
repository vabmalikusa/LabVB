# ZTB lab policy architecture: Global / Template / Site (as built 2026-12-15)

Sources: ZTB Guest VLAN & Traffic Isolation Guide, ZT Branch Deployment Guide – Cafe-like Branch v1.8 (Guardrails, Appendix C Enhanced HA), Syslog Forwarding over ZPA v1.0, Zscaler blog "Field guide: OT microsegmentation principles & how".

## Evaluation order (verified with "Show All" on STL01)
**Site rules → Template rules → Global rules → System defaults** (System-Allow-Local-Traffic, System-All-Networks accept).
So the site is where specific allows and site deny-alls live. Template rules catch what the site didn't decide. Global is the last safety net before the implicit allow. A site that ends with its own deny-all (STL01, DAL) never reaches Template/Global for lateral traffic. Global matters most for new or thin sites like NYC and SFO.

## Principles we apply (customer-facing)
1. **Three levels.** Global = true for every site. Template = true for a type of site (e.g. "branch with guest Wi-Fi"). Site = this location's applications. Customers own all three. Build global and template rules once, and every new site inherits them.
2. **Block known-bad protocols, scope allows, end with deny.** Legacy Windows and clear-text protocols used for lateral movement: SMB 445, NetBIOS 137–139, RPC 135, LLMNR 5355, Telnet 23, FTP 21, TFTP udp/69, RDP 3389.
3. **Every allow names a source group, a destination group, a port object and a reason** (the description field). No any-any allows.
4. **Use zones and tags, not IP lists, wherever possible.** Template guest rules key on *Guest Zone*, so they work at any site whatever its guest subnet.
5. **Infrastructure flows stay allowed**: DNS and NTP to internal resolvers.
6. **Observe before enforcing**: log new drops first. Retire rules that never fire (done at STL on 2026-12-15).
7. **Kill-switch tiers** (yellow/orange/red) sit above the green allows. Levels are not cumulative.
8. **Keep site rules above broad rules and use dedicated objects** (Cafe guide guardrail).

## Global policy (live)
| # | Name | Src → Dst | Port object | Action |
|---|---|---|---|---|
| 1 | GLOBAL-ALLOW-DNS-NTP | Private Subnets → Private Subnets | PORT-DNS-NTP (tcp/udp 53, udp 123) | Accept |
| 2 | GLOBAL-BLOCK-LEGACY-LATERAL | Private Subnets → Private Subnets | PORT-LEGACY-LATERAL (tcp 21,23,135,139,445; udp 69,137,138,5355) | Drop |
| 3 | GLOBAL-BLOCK-RDP-LATERAL | Private Subnets → Private Subnets | Port 3389 | Drop |
Built by JSON import (Global → menu → Import → Validate → Submit). Because Global is evaluated last, it does not hide SMB from the STL decoy (KS-DECOY-TRAP is a site rule).

## Template policy, "VB ZT 600 Standalone Local DHCP Server" (STL, NYC) (live)
| # | Name | Zones | Src → Dst | Action |
|---|---|---|---|---|
| 1 | TPL-ALL-TO-GUEST-DROP | any → Guest Zone | All → All | Drop |
| 2 | TPL-GUEST-ZPA-DROP | Guest Zone → any | All → All ZPA App Segments | Drop |
| 3 | TPL-GUEST-INTERNET-ALLOW | Guest Zone → any | All → NOT Private Subnets | Accept |
| 4 | TPL-GUEST-ALL-DROP | Guest Zone → any | All → All | Drop |
Template has no import option: built in Configure → Add Rule, then Commit and reorder. New template rules land at the top.
The guide's "Guest → SVIs" rule stays site-level (STL `Local_Int_GUEST-DROP`) because it needs a site-specific interface group, and a template version could block guest DNS/DHCP to the gateway.
STL still carries its own five guest rules (site, evaluated first), so the template is a no-op there today. To show pure template inheritance, delete STL rules 1–5 (needs approval).

**Guest DNS at STL (live):**
1. Guest_Internal_DNS_Reject: 10.10.40.0/24 → All ZPA App Segments + vbztbranch-domains → Reject (5)
2. Guest_Public_DNS: 10.10.40.0/24 → All Domains → WAN DNS
3. Guest_DNS_Reject (guide fallback): 10.10.40.0/24 → All Domains → Reject (5)

Observed: internal names (dal-web01.vbztbranch.us, vbztbranch.us) never resolve for guests, but the client sees a **timeout, not REFUSED**, on this build. Public and NXDOMAIN answers return in about 20–35 ms.

**Guest forwarding (live):** Zoom-Direct-Breakout, Guest-Direct-Internet (guest → NOT private → ge5), above Default ZIA. zcc-bypasses and the duplicate Default-ZPA-PBR / Default-App-Segment-PBR rules were removed (approved). STL forwarding now has 8 rules.

## Site policy: STL01 (bottling plant)
1–5 guest (site copies), 6–9 kill-switch tiers, 10 KS-DECOY-TRAP, 11–30 PLANT-* scoped rules, 31 Deny-All-EW-STL01.

## Site policy: DAL (east-west by role) (live, built by JSON import)
| Group | Type | Members |
|---|---|---|
| GRP-DAL-WEB | network | 10.20.20.100, .101, .102 /32 |
| GRP-DAL-IOT | network | 10.20.20.107–.111 /32 |
| GRP-DAL-JUMP | network | 10.20.90.50/32 (TestVMRT, VLAN 90) |
| GRP-DAL-VLAN20-HOSTS | network | all of the above VLAN 20 hosts (not the .1 gateway) |
| NET-DAL-ALL | network | 10.20.0.0/16 |
| PORT-HTTP | l4port | tcp:80 |

| # | Name | Src → Dst | Port | Action | KS |
|---|---|---|---|---|---|
| 1 | DAL-KS-YELLOW-BLOCK-REMOTE-ADMIN | NET-DAL-ALL → GRP-DAL-IOT | SVC-REMOTE-ADMIN | Reject | yellow |
| 2 | DAL-KS-RED-LOCKDOWN | NET-DAL-ALL → NET-DAL-ALL | any | Reject | red |
| 3 | DAL-IOT-TO-WEB-TELEMETRY | GRP-DAL-IOT → GRP-DAL-WEB | PORT-HTTP | Accept | |
| 4 | DAL-WEB-POLL-IOT | GRP-DAL-WEB → GRP-DAL-IOT | Port 8080 | Accept | |
| 5 | DAL-JUMP-SSH | GRP-DAL-JUMP → GRP-DAL-VLAN20-HOSTS | Port-ssh | Accept | |
| 6–8 | Protocol Block / Lab-Trusted / Lab-EW-Block | Eric's tag-based Lab-IOT / lab-trusted rules (kept) | | | |
| 9 | DAL-DENY-ALL-EW | NET-DAL-ALL → GRP-DAL-VLAN20-HOSTS | any | Reject | |
The deny is placed **below** the Lab rules so the lab-trusted pair (.108↔.110) still works. Test with `/root/plant/daltest.sh` on pve: **10/10 PASS** (18:30).

## Detection → response
Syslog over ZPA (guide): send ZTB policy and system logs to a SIEM. ZTB Watch already listens on 514 (CT 117). A burst of deny hits from one source can POST to ztb-ks-guard `/trigger` (source "siem" → Orange).

## SFO Enhanced HA: root cause and workaround (no cabling)
- Symptom: about 120 mastership flips per appliance in 4 h ("Changing effective priority 254→244 Reason: zeek not running", then preempt) and about 53.6k active alarms.
- Cause: no LAN connected (ge2/ge2.100/ge3 down on both units), so zeek keeps stopping. Asset Manager was a tracked HA service with Preempt on.
- Workaround applied: removed Asset Manager from Advanced Track Options. No role change since 23:59:28 UTC. Bulk-acknowledged all SFO alarms (Alarms → filter SFO → Settings → Acknowledged → select all → Acknowledge; API `alarm/bulkAcknowledgeAll`). SFO active alarms are now 0.
- When cabled later: Track Interface ge2, optionally re-add Asset Manager, then run the guide's failover tests (`run reboot` on the active unit, pull ge2).

## Dallas plant (ZTB-US-DAL) — as built 2026-12-15
Rules 1–18 DAL-PLANT-* (imported, see dal-plant-policy.py), then the DAL role rules and Eric's Lab rules, ending with DAL-DENY-ALL-EW.
| # | Rule | Src → Dst | Port | Action | KS |
|---|---|---|---|---|---|
| 1 | DAL-PLANT-KS-YELLOW-REMOTE-ADMIN | NET-DAL-ALL → NET-DAL-OT | SVC-REMOTE-ADMIN | drop | yellow |
| 2 | DAL-PLANT-KS-ORANGE-REMOTE-ADMIN | NET-DAL-ALL → NET-DAL-OT | SVC-REMOTE-ADMIN | drop | orange |
| 3 | DAL-PLANT-KS-ORANGE-ISOLATE-IT | NET-DAL-IT → NET-DAL-OT | any | drop | orange |
| 4 | DAL-PLANT-KS-RED-LOCKDOWN | NET-DAL-ALL → NET-DAL-ALL | any | drop | red |
| 5 | DAL-PLANT-DNS | NET-DAL-ALL → NET-DAL-DNS (10.0.100.100) | PORT-DNS | accept | |
| 6 | DAL-PLANT-HMI1-PLC1 | GRP-DAL-HMI-LINE1 → GRP-DAL-PLC-LINE1 | SVC-MODBUS | accept | |
| 7 | DAL-PLANT-SCADA-PLC | GRP-DAL-SCADA → GRP-DAL-PLC-LINE1 | SVC-MODBUS | accept | |
| 8 | DAL-PLANT-EWS-PLC-MODBUS | GRP-DAL-ENGWS → GRP-DAL-PLC-LINE1 | SVC-MODBUS | accept | |
| 9 | DAL-PLANT-EWS-OT-SSH | GRP-DAL-ENGWS → NET-DAL-OT | Port-ssh | accept | |
| 10 | DAL-PLANT-IT-SCADA-OPCUA | NET-DAL-IT → GRP-DAL-SCADA | SVC-OPCUA | accept | |
| 11 | DAL-PLANT-CAM-CLOUD | GRP-DAL-CAMERA → NOT Private | PORT-HTTPS | accept | |
| 12–18 | OT-NO-INET, IOT-NO-INET, OT-EW-DROP, IT-TO-OT, OT-TO-IT, IT-TO-IOT, IOT-TO-PRIV | scoped drops | any | drop | |
Groups: NET-DAL-OT (10.20.30.0/24, 10.20.50.0/24), NET-DAL-IT (10.20.20.0/24), NET-DAL-IOT (10.20.60.0/24); tag groups GRP-DAL-* match endpoint tags, so policy follows a device from /32 to /28.

# ZTB live lab demo console

Small web app on the Proxmox host `pve` that runs the lab's demo flows on demand and shows the results live.

- URL: http://192.168.1.30:8088 (service `ztb-demo`, files in `/opt/ztb-demo`)
- Python 3 standard library only. Tests run inside containers with `lxc-attach` (locally) or over SSH to dal-ztb-pve (.45) and dc1-ms01 (.20).
- Every button maps to a fixed action in `scenarios.json`. Nothing typed in the page is executed.
- Kill switch: uses `/root/ks/kscall.sh` (token read from CT 117, never printed). Each level (and the decoy attack) waits 45 s, runs the flows, then **stays at that level until someone presses Release to Green** (on the Kill switch tab or the red banner shown at the top of every page while a site is locked). No watchdog, no auto-revert (changed 2026-12-16).
- Log of every test and level change: `/opt/ztb-demo/demo-log.jsonl`.

## Files
- `ztbdemo.py` server, `index.html` page (map, scenarios, kill switch, addressing, inventory, policies, HA)
- `gen_config.py` builds `scenarios.json` from `../plant/flows.csv`, `../plant/dal-flows.csv` and `policies.json`
- `ztb-demo.service`, `install.sh` (copy to pve, run `./install.sh`)

## Verified 2026-12-16
85 tests: STL 28/28, DAL 21/21, guest 8/8, ZPA 4/4, routed tunnel 5/5 (R04 = BLOCK by design), roles 10/10, DHCP 9/9.
Kill switch: DAL Yellow 6/6; decoy attack tripped STL01 to Red in 1.6 s, Red flows 7/7, auto-return to Green.

## Added 2026-12-16 (afternoon)
**Internet, AI and geo-blocking** (scenario `inet`, 13 tests, 13/13 pass)
- ZTB STL01: new Domains objects `DOM-CAMERA-CLOUD` (verkada.com, *.verkada.com) and `DOM-PRINTER-CLOUD` (hpsmart.com, hpeprint.com + subdomains). `PLANT-CAM-CLOUD` now points at DOM-CAMERA-CLOUD (it used to allow any non-private destination). New rule `PLANT-PRINTER-CLOUD` (GRP-PRINTER -> DOM-PRINTER-CLOUD, 443), placed after the kill-switch rules and before PLANT-IOT-NO-INET.
- ZIA SaaS Application Policy > AI & ML: `LAB-AI-BLOCK-DEEPSEEK` (all 11 DeepSeek apps, lab locations, Block). ChatGPT and Gemini stay allowed.
- ZIA Firewall: `LAB-GEO-BLOCK-RU-KP-CN` (rule 4, destination country Russia, North Korea, China, lab locations, Block/Reset, full logging).
- Tests: printer -> HP cloud allowed, anything else blocked; camera -> Verkada allowed, anything else and api.openai.com blocked; PLC -> OpenAI blocked; user -> ChatGPT/Gemini allowed, DeepSeek block page; yandex.ru, kcna.kp, tsinghua.edu.cn get the Zscaler block page; example.com still loads.

**Dark plant** (scenario `dark`, 8 tests, 8/8 pass)
- Tests run from `outside` = the Proxmox host itself, on the lab LAN in front of the STL01 WAN (192.168.1.13).
- TCP 22/443/502, ping and an nmap top-100 scan of the WAN: nothing answers, 0 open. PLC 10.10.60.210:502 not reachable from outside.
- The only way in: ZPA Browser Access. demo-x0a-... and pve-x07-...two.zsproxy.net answer 303 to two.zpa-auth.net (sign in first).
- New test kinds in ztbdemo.py: `scan` (nmap) and `ba` (expects a redirect to Zscaler sign-in, shown as ZPA LOGIN).

## Added 2026-12-16 (evening): routed tunnel with a purpose, policy chain, address types

- **STL VLAN 80 = RT-LEGACY (10.10.80.0/24).** It holds what ZPA can't carry: a legacy MES that talks to a DC app by hard-coded IP and gets called back (DC VLAN 110, port 5201 + SFTP 22), and a paging/voice gateway (DC VLAN 120, SIP/RTP with dynamic ports and server-initiated calls). The routed tunnel is the exception path; users reach DC apps by name over ZPA.
- **Routed-tunnel tests R01-R07** rewritten with purposes. R05-R07 prove the scope: IT VLAN 20 and Dallas VLAN 90 never enter the tunnel.
- **Topology (measured with traceroute):** tunnels are encrypted and ride the internet to the RT hub dc-ztb-hub-rt in DC1. Site to site is hub-and-spoke: STL80 → DAL80 goes 10.10.80.1 → 100.64.193.93 (hub overlay) → Dallas. The lab map now draws ZTB → internet → RT hub → DC / other plant.
- **Policy chain per test:** every row and the map caption show DNS › ZTB security › forwarding › ZPA or ZIA rule. Routed-tunnel flows log `System-All-Networks` as the security rule with egress `s2s_overlay` (Flow Logs).
- **Addressing:** "Gotchas" removed. Inventory and live leases show the address type as a badge: DHCP IP (ZTB), DHCP IP (relay), Reserved IP, Static IP, plus Micro-segmented /28 or /32.

## Added 2026-12-16 (night): outcomes view, logging, PRA, SNMP/ICMP, M&A NAT, synthetic IP

**Demo console**
- New first tab **Outcomes**: 8 business outcomes, each with Today / With ZTB, a live metric, its proof tests and a "Prove it live" button (runs real traffic). The KPI strip shows proofs passing, attack paths stopped, flows logged (ZTB rule counters), STL kill-switch level, fleet availability (ZTB Watch) and platform capabilities in place. Capability states live in `PROOFS` in index.html (live / configured / building).
- New scenario **Operate it** (`plat`): N01 M&A NAT (`seenas` test kind), S01 SNMP WAN guard (`snmp` test kind, raw SNMPv3 discovery probe, no credentials). New test O09: PRA vendor portal redirects to ZPA sign-in.
- Last full run: 48/48 outcome proofs passing.

**Logging**: every non-system ZTB rule at every site has log throttling off (checked via the ZTB API); ZIA firewall rules 3, 5, 6, 7 and Default set to Full logging.

**PRA (OT vendors)**: ZPA app segment STL-Plant-PRA (SSH 22 to 10.10.60.210/.102/.103), segment group SEG-OT-Vendor-PRA, Privileged Portal "Plant Vendor Portal" (managed cert, https://plant-vendors-vbztbranch-us.pra.two.zscalerportal.net), consoles for Line 1 PLC, Line 1 HMI and Line 2 PLC, access rule PRA-OT-Vendors-STL-Plant (client type Web Browser). ZTB STL rules #11 PRA-APPC-TO-LINE1-SSH (Local interface IPs -> Line 1 PLC/HMI, ssh, accept) and #12 PRA-APPC-OT-ADMIN-DROP (Local interface IPs -> NET-OT-ALL, SVC-REMOTE-ADMIN, drop), both below the kill-switch rules, log throttling off. Line 2 console is expected to be refused by ZTB.

**SNMPv3 / ICMP**: security group ztbwatchro now SHA-512 / AES-256 (passphrases unchanged); ZTB Watch config.yaml `snmp.defaults` auth_protocol SHA-512, priv_protocol AES-256 (backup config.yaml.pre-snmpv3strong). Global: SNMPv2 off, v3 on, client 192.168.1.236. STL site: SNMP on WAN ge5 for 192.168.1.236/32; ICMP on ge5 for 192.168.1.236/32 (Troubleshooting > Debug Options). Proven: ZTB Watch gets SNMP and ping answers, pve gets silence, so the dark-plant tests still pass.

**Management**: the cloud CLI (site > Troubleshooting > Console) works with no inbound port and an allow-listed command set. Appliance Admin Console (Preview) hung at "Establishing secure terminal session". A Management Zone VLAN "MGMT" (ge1, 10.10.99.1/24, VM 100 net0 on STLMgmtSW, pve leg 10.10.99.254) worked for SSH but **broke appliance-originated traffic on 8.3.0 (ZTB DNS forwarding and ZPA connector reconnect)**. It is now **disabled**; leave it off. pve keeps 10.10.99.254 on STLMgmtSW (harmless; backup /etc/network/interfaces.pre-mgmt).

**Policy-based NAT (M&A overlap)**: STL forwarding rule #1 MA-OVERLAP-SNAT-to-DC-legacy (10.10.80.0/24 -> 10.0.110.50/32 tcp 7070, routed tunnel, Override NAT, address pool 172.31.80.10-20). STL static route MA-NAT-POOL-ADVERTISE 172.31.80.0/24 shared over RT. DC1 forwarding rule DC-SVC-TO-MA-NAT-POOL (10.0.110.0/24 -> 172.31.80.0/24 via 10.0.103.3 ge4.103, match return). dc1-rt-110 (CT 222 on dc1) runs `whoami7070` (systemd) that echoes the caller's source IP. Result: "dc1-rt-110 sees you as 172.31.80.14". R01-R05 unaffected (only tcp 7070 is translated).

**Custom ZPA synthetic IP**: STL Connectivity > Private Access > Settings: synthetic range 100.72.0.0/16 (was 100.70.0.0/16). Apps now resolve to 100.72.1.x at STL. Saving restarts Private Access on the site.

**Still open**: Site-level admin RBAC (needs a ZIdentity user with the site admin role), Private Service Edge (preview is enabled on the tenant: Integrations > Zscaler Services > Private Service Edge Certificates; needs a PSE VM).

## Added 2026-12-16 (evening): internet-down survivability, path labels, asset explorer, site admin, PSE

**Prefer local learned routes over the ZIA and ZPA policies** (Site > Forwarding Policy > Settings) is ON at STL01, DAL (were already on), SFO and ZTB-DC-01 (turned on). NYC is not activated.

**Internet down scenario ("survive", tests C01-C12).** `cloudcut.sh on|off|status|probe` (in /opt/ztb-demo) drops every frame the STL01 appliance WAN (VM 100 net4 = tap100i4 on pve) sends outside 192.168.1.0/24, using ebtables at the pve bridge. A systemd timer always removes it after 180 s; ztbdemo.py also clears it at start. The button "Cut St. Louis off the internet and run" (POST /api/cloudcut) cuts, waits 20 s, runs the 12 flows, restores, then times ZIA/ZPA recovery.
First live run: 12/12 as designed. Local plant flows kept working and blocked flows stayed blocked with no cloud; ZIA, ZPA and guest internet stopped; after restore ZPA and guest came back in 10 s, ZIA in 29 s. C09 (routed tunnel to DC) survives only because the RT hub is on the same LAN in this lab: present it as the MPLS/private-circuit case.

**Path column.** Every test has `via` = Local / Routed tunnel / ZPA / ZIA / Direct / WAN (derived from its policy chain in gen_config.py `path_for`). Each scenario shows a path-mix bar; Outcomes shows the mix for all flows and the % decided locally.

**Asset explorer (Operations tab, below the ZTB Watch panels).** Every device with live IP and MAC (/api/assets), site, VLAN, zone, protection mode (Device /32, micro-subnet /28, network, DC server), the ZTB rules that name it (with live hits; toggle for catch-all rules), its forwarding rules, and the live tests that prove it, with path mix.

**Site-level admin.** ZIdentity user stl-siteadmin@vbztbranch.us (display "St. Louis Plant IT Admin", primary email vabmalikusa@gmail.com, MFA not skipped, password set by the user from the activation email). Entitled to Zero Trust Branch with role **Site Admin**. Still to do: once ZTB syncs the user (Zero Trust Branch > Site Administrators), assign site ZTB-US-STL-StLouis01 only.

**Private Service Edge.** ZPA group **DC1-Lab-PSE** (St. Louis, MO; enrollment cert Service Edge; not publicly accessible). Provisioning key **DC1-Lab-PSE-key** (max reuse 1). VM **dc1-pse** on dc1, VMID 103, Rocky Linux 9.9 cloud image, 2 vCPU / 4 GB / 32 GB, vmbr0 DHCP **192.168.1.200**, user rocky with pve's SSH key. Zscaler EL9 repo (yum.private.zscaler.com/yum/el9, gpgcheck on) and **zpa-service-edge 27.60.2** installed, service enabled. Lab note: Zscaler supports RHEL 9; Rocky 9 is used here for the lab only.
Enrolled (OAuth device code entered by the user in Private Service Edges > Add): PSE shows **Connected**, Manager 27.60.2. ZTB > Resources > Integrations > Zscaler Services Integration > Settings > **Sync Certificates** done ("Private Service Edge certificates synced successfully"). ZPA Steering > Redirection Policy rule **ZTB-Branches-Prefer-DC1-PSE**: Client Types = Branch Connector, method **Preferred**, group DC1-Lab-PSE (uses the PSE when reachable, falls back to the public ZPA cloud). Z01, Z02, B10 pass after the change. Note: the PSE group description says VM 240; the actual VMID is 103.

## Added 2026-12-16 (night): PSE carries traffic, kill switch in place, full inventory, SFO Enhanced HA test

**PSE now carries ZPA data.** The ZTB console showed "PSE certificate changes are pending activation. Restart Private Access service" on each site (Connectivity > Private Access). After the restart at STL and DAL, 20 ZPA requests from St. Louis moved ~55 KB through the PSE (before: ~300 bytes of keepalive). New test kind `pse` (Z05 STL, Z06 DAL in the ZPA scenario): reads the PSE's socket byte counters for the site's WAN IP (`psebytes.sh`, ssh rocky@192.168.1.200), runs 10 ZPA requests, passes when >4 KB crossed the PSE. First run: Z05 26.8 KB, Z06 27.5 KB, both PASS. SFO still needs its Private Access restart (console session had expired). DC1 has no ZPA tunnel, so nothing to restart there.

**Site admin.** ZIdentity has no resend for the activation email; the user is Active. Use "Forgot password" on the Zscaler sign-in page with stl-siteadmin@vbztbranch.us (mail goes to vabmalikusa@gmail.com).

**Kill switch tab.** Each site card has "Test the current policy now" (GET /api/kstest?site=STL01|DAL): runs that site's flows at the level the site is at right now, without changing it, and shows per flow the expected result for that level, the live result, and the ZTB rule that decided it with its live hit counter and the increase since the test. Level changes and the decoy attack show the same rule column. Each test carries `ks_rule` per level (gen_config.py KS_RULES). Verified: all 8 kill-switch rules (STL #6-#9, DAL #1-#4) resolve to live rules; green run 13/13 PASS.

**Inventory.** Every host now has a Purdue level, endpoint tags and a policy group (36/36). Groups marked with ◇ (`*` in gen_config.py) are inventory groups defined by tag and are not yet referenced by a ZTB rule. KPI strip shows the count per Purdue level.

**SFO Enhanced HA live test (High availability tab + scenario `sfoha`).**
- SFO = two physical ZT 600s. LAN ge2/ge3 were down (no cable). `/root/sfo/build-sfo.sh` on pve creates VLAN-aware bridge **vmbrsfo** on spare ports nic0-nic3 (backup /etc/network/interfaces.pre-sfo) and CTs **451 sfo-client-01**, **452 sfo-client-02** on vmbrsfo VLAN 100 (ClientVLAN 192.168.10.0/24, VRRP gateway .254), DHCP. Packages installed through a temporary vmbr0 NIC that is then removed.
- **Cabling needed:** sfo-gw-01 ge2 and sfo-gw-02 ge2 into any two of pve nic0-nic3.
- Baseline H01-H06: lease, gateway .254, ZIA egress, web through ZIA, ZPA dc1-web, second client ZIA.
- Failover test (POST /api/hatest, 30-300 s, default 150): sfo-client-01 sends one internet ping, one ZPA request and one gateway ping per second; unit roles from ZTB Watch /api/status every ~5 s. The presenter pulls the ge6 WAN cable of the ACTIVE unit and plugs it back. **Do not use the console's Admin Status toggle on ge6 for this.** The template VBzt600-enhanced-ha-default now has ge3 as a second WAN, which unlocks the toggle, but turning off ge6 on sfo-gw-02 cut its management path (management does not use the transit link). The unit could not receive the re-enable until ge3 was cabled or it was power-cycled. For a failover demo, use a cable pull or a managed upstream switch port. Page shows per-second timelines, seconds without reply, longest gap, ZPA misses, and the topology with the normal path vs the path over the ge5 WAN transit link.

## NAC: trusted MAC authentication (St. Louis OT cell) - added 2026-12-16 late
- **Trusted list:** ZTB Security > Trusted MAC Authentication (global). Imported `nac/trusted-macs-stl.csv` (header `mac_address,description`, merge upload). The list has 27 entries, including every STL demo host.
- **Rule:** STL01 security rule #1 `NAC-UNTRUSTED-MAC-DROP`.
  - Source Zone = OT Zone. Source = system object *Trusted MACs* with **Negate**. Destination = All IPv4 Networks. Ports = All. Action = Drop.
  - Active at all four kill-switch levels. Logging on, throttling off.
- **Rogue device:** CT 441 `ot-rogue-01` on pve (stl_switch tag 60, DHCP, MAC BC:24:11:29:25:D9, not trusted). It still gets a /32 lease and can reach the appliance's own DNS and gateway; it reaches nothing through the ZTB.
- **Demo scenario `nac` (M01-M04):**
  - Tests M01-M04 (kind `nac`) try the flow, then read the NAC rule's hit counter through ZTB Watch.
  - Results: `ALLOW` = connected; `NAC DROP` = no answer and the NAC rule counted it; `BLOCK` = no answer but a different rule dropped it.
- **Undo:** delete the rule (or the CT) in the console. The trusted list is harmless on its own.

## Public vs private PSE split
- The redirection policy can't steer per site, so the split is done at the network.
- On dc1, `pse-scope.service` runs `/usr/local/sbin/pse-scope.sh on`, an ebtables DROP of STL WAN 192.168.1.13 -> PSE 192.168.1.200 tcp/443. STL falls back to the public ZPA cloud (Z05 expects `PUBLIC`); Dallas keeps the DC1 PSE (Z06 expects `PSE`).
- **Undo:** `pse-scope.sh off` and `systemctl disable pse-scope`.

## Story mode (default home, `#story`) - added 2026-12-16 late
Built around the deck's four objectives and the OT kill chain, so a demo runs as a business story first and drills into tests second.
- **Four objective tiles** (reduce lateral movement; secure 3rd-party and server access; secure user traffic from factories; secure OT traffic in and out). Each tile has 4 hero tests, a before/after line, a metric, and IEC 62443-3-3 / NIST CSF 2.0 mappings.
- **Lightboard per objective** in three steps: *Today* (flat network, animated attacker), *With ZTB* (every device a /32 cell, attack stops at the ZTB), and *Proven live* (runs the hero tests and colours each path green or red from the real results).
- **Kill-chain strip** (recon, initial access, C2, lateral movement, OT recon, OT impact). A stage is crossed out only when all of its proof tests pass right now. "Run the kill chain" runs them all.
- **Spoofed-MAC attack** (X01-X04, `POST /api/spoof`): stops the Line 2 HMI (CT 422), clones its MAC onto ot-rogue-01 (CT 441), and proves the clone gets only the HMI's role: Modbus to its own PLC is allowed; Line 1 PLCs, SCADA and the internet are blocked. The lab always restores itself afterwards (original MAC, HMI started again). Talk track: pair ZTB with 802.1X/port security or ISE for strong identity; the decoy trips the kill switch if the clone scans.
- **Pre-demo check** (`GET /api/preflight`): checks appliance health and freshness, kill switch levels, cloud-cut off, PSE split on, spoof restored, rule counters, and runs smoke tests T01, T02, Z02 and M02.
- **Reset lab** (`POST /api/reset`): kill switch to green on all sites, cloud cut off, PSE split on, spoof restored, then runs the pre-demo check.
- **Presenter mode** (header toggle): hides rule-hit detail, chains and paths for an exec audience. The setting is saved in the browser.
- Validated 2026-12-16: objective 1 4/4; spoof X01-X04 all pass (the clone got 10.10.60.104/32) and the lab restored; pre-demo check green except SFO.

## Lab map: click a device
Click any device on the Lab map to see everything it may and may not talk to, drawn on the map:
- Green paths and halos: allowed. Red: dropped at the ZTB (red ✕ where it was dropped, dashed red line to the device it was trying to reach). Amber halo: some ports allowed, others dropped.
- The panel under the map lists each flow with direction (→ it starts, ← aimed at it), port, ACCEPT/DROP and the ZTB rule. Hover or click a row to draw just that flow.
- "per policy" is the expected verdict; "Test these N flows live" sends the real traffic and swaps in the live result.
- Built from the scenario tests, so it always matches the Scenarios tab. Circuit-cut (C) and SFO failover (H) tests are left out because they only hold while that failure is simulated.
- Click the device again, empty map space, or Clear to reset. ZTB, cloud, internet and switch icons aren't clickable.

## Traffic tab (command center)
A dashboard view of every flow the lab proves, built from the scenario tests plus live ZTB rule counters.
- **Flow view:** ribbons from who starts the traffic (device groups) → where Zscaler enforces it (ZTB local policy, ZPA, ZIA, routed tunnel, direct breakout, WAN edge) → where it was going. Green = allowed, red = blocked (✕ where it was denied). Animated packets move along the ribbons. "By live hits" sizes ribbons by the real rule hit counters.
- **360° view:** every device on a ring grouped by site (St. Louis, Dallas, DC, cloud & internet), connections bundled through the Zero Trust Exchange in the centre.
- Hover anything to trace it; click to pin and get the flow table with "Test these flows live"; +/−, pinch or Ctrl/⌘+scroll to zoom; drag to pan; double-click to zoom in. Filters: site, allowed/blocked.
- KPI strip: devices, flows, allowed, blocked attempts, total flows logged by ZTB rules (live), % decided on the appliance, kill-switch level. Bottom: enforcement points, busiest ZTB rules (live), attack paths stopped.
- Circuit-cut (C) and SFO failover (H) tests are left out: they only hold while that failure is simulated. The Lab map tab is unchanged.

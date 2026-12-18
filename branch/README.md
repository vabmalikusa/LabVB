# Branch services simulation (2026-12-16)

Shows ZTB segmentation, the routed tunnel, ZPA and ZIA working together for a typical branch with centralized DC services.
Live in the demo console (http://192.168.1.30:8088 > Scenarios > "Branch services"), tests B01-B22, 15/15 passing at build time.

## Containers
| CT | Node | Name | Address | Role (branchsvc.py) |
|---|---|---|---|---|
| 230 | dc1 | dc1-print | 10.0.110.60/24, VLAN 110 | printsrv: IPP 631, `POST /print?printer=IP` pushes to printer:9100 |
| 231 | dc1 | dc1-nvr | 10.0.110.70/24, VLAN 110 | nvr: RTSP 554 ingest, HTTP 8080 /cams |
| 232 | dc1 | dc1-callmgr | 10.0.110.80/24, VLAN 110 | callmgr: SIP 5060 UDP/TCP (moved from VLAN 120: core had no route to 10.10.70.0/24) |
| 233 | dc1 | dc1-apps | 10.0.100.110/24, untagged | apps: HTTP 80, hr / finance by Host header |
| 433 | pve | stl-phone-01 | VLAN 70, ZTB DHCP /32 | phone: registers to 10.0.110.80 |
| 431 | pve | iot-cam-01 (existing) | VLAN 50 | + campush to 10.0.110.70 |

DNS on DC1 Windows: print.vbztbranch.us -> 10.0.110.60, hr / finance.vbztbranch.us -> 10.0.100.110.

## ZTB changes
- STL01: new VLAN 70 VOICE-VLAN70 (10.10.70.1/24, DHCP /32). VLANs 50 and 70 shared on the routed tunnel. Forwarding RT-to-DC sources: 10.10.80/24, 10.10.50/24, 10.10.70/24, with "Match return traffic".
- STL01 security: BR-PHONE-TO-DC-CALLMGR, BR-DC-PRINTSRV-TO-PRINTER, BR-CAM-TO-DC-NVR (accept), BR-DC-TO-BRANCH-DROP, BR-VOICE-TO-PRIV-DROP (drop).
- DC-01: DC-APPC-TO-PRINTSRV-IPP; forwarding DC-SVC-TO-BRANCH (10.0.110.0/24 -> 10.10.0.0/16 via hub 10.0.103.3); static routes for 10.10.50/24 and 10.10.70/24 via 10.0.103.3 and 10.0.100/24 via core 10.0.101.2. Static routes were used because editing the BGP filter objects did not change the advertised routes.
- Objects: NET-DC-NVR, NET-DC-PRINTSRV, NET-DC-CALLMGR, NET-STL-VOICE, NET-DC-CORE-SERVERS, SVC-RTSP, SVC-SIP, SVC-IPP; RT SPOKE SUBNETS, core2core1 and Core Voice VLAN extended.

## ZPA
- App segments (DC1-SG, DC1-Server-Group): DC1-Print-Service (print.vbztbranch.us TCP 631), DC1-HR-Portal (hr TCP 80), DC1-Finance-Portal (finance TCP 80).
- Access policy: STL-----DC1-App-FQDN adds Print + HR (branch connector STL01). DAL------DC1-App-FQDN adds Print + HR + Finance (ZTB-US-DAL-Dallas02). Finance from STL falls to BLOCK-BranchConnector (rule 18), so STL gets no synthetic IP.

## ZIA (scoped to STL01, Dallasnew, DallasClub; Dallas traffic logs as DallasClub)
- URL filtering: LAB-BRANCH-BLOCK-GAMBLING (Block). Verified: 403 Zscaler block page from STL and Dallas.
- Inline Web DLP: LAB-BRANCH-DLP-PCI-BLOCK (PCI engine, Block). NOT yet verified: plain-HTTP POSTs of synthetic card data passed. Check the DLP license or engine threshold on the tenant before demoing it.

## Files
build-branch.sh (creates CTs + services), branchsvc.py (all roles), probe5.sh (segmentation matrix), probe7.sh (ZPA/ZIA/DLP checks from CT 102).

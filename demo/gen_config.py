#!/usr/bin/env python3
"""Generate scenarios.json for ztbdemo.py from the lab's as-built data (2026-12-16)."""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PLANT = os.path.join(HERE, "..", "plant")

nodes = {"pve": "local", "dal": "root@192.168.1.45", "dc1": "root@192.168.1.20"}

# ---------------------------------------------------------------- hosts
# key: {node, ct, site, vlan, role, purdue, mode, ztb_tags, pve_tags, groups, pos:[x,y], icon}
H = {}


def host(key, node, ct, site, vlan, role, icon, pos, purdue="", mode="", ztb_tags="", groups="", note="", ip=""):
    H[key] = dict(node=node, ct=ct, site=site, vlan=vlan, role=role, icon=icon, pos=pos, purdue=purdue,
                  mode=mode, ztb_tags=ztb_tags, groups=groups, note=note)
    if ip:
        H[key]["ip"] = ip


# STL01 (pve) - ZTB is DHCP server for every VLAN
host("it-endpoint-stl-01", "pve", 102, "STL01", 20, "IT user (L4)", "laptop", [70, 300], "L4", "ZTB DHCP /32", "", "NET-IT-VLAN20", "Existing IT endpoint")
host("stl-scada-01", "pve", 401, "STL01", 30, "SCADA", "server", [70, 395], "L3", "ZTB DHCP /32", "scada, criticality:high, purdue:l3, type:scada", "GRP-SCADA, NET-OT-ALL, NET-OT-VLAN30", "Polls every PLC on Modbus 502; OPC UA 4840")
host("stl-hist-01", "pve", 402, "STL01", 30, "Historian", "server", [150, 395], "L3", "ZTB DHCP /32", "historian, criticality:medium, purdue:l3", "GRP-HISTORIAN", "Pulls from SCADA 4840; dashboard 443")
host("stl-ews-01", "pve", 403, "STL01", 30, "Engineering WS", "workstation", [230, 395], "L3", "ZTB DHCP /32", "engws, criticality:high, purdue:l3", "GRP-ENGWS", "SSH + Modbus into the cell")
host("stl-guest-01", "pve", 240, "STL01", 40, "Guest Wi-Fi client", "laptop", [330, 300], "", "ZTB DHCP /32 (Guest Zone)", "", "Guest Zone", "Guest VLAN 40")
host("iot-cam-01", "pve", 431, "STL01", 50, "IP camera", "camera", [330, 395], "IoT", "ZTB DHCP /32", "camera, criticality:medium, purdue:iot", "GRP-CAMERA, NET-IOT", "Stream on 80; vendor cloud 443")
host("iot-printer-01", "pve", 432, "STL01", 50, "Label printer", "printer", [410, 395], "IoT", "ZTB DHCP /32", "printer, criticality:low, purdue:iot", "GRP-PRINTER, NET-IOT", "JetDirect 9100")
host("l1-hmi-01", "pve", 413, "STL01", 60, "Line 1 HMI", "hmi", [70, 495], "L2", "ZTB DHCP /32", "hmi-line1, purdue:l2, line:1, type:hmi", "GRP-HMI-LINE1, GRP-HMI-ALL", "Polls Line 1 PLCs every 5 s")
host("l1-plc-01", "pve", 411, "STL01", 60, "Line 1 filler PLC", "plc", [160, 495], "L1", "Static /28 micro-subnet", "plc-line1, purdue:l1, line:1, type:plc", "GRP-PLC-LINE1, GRP-PLC-ALL", "10.10.60.210/28, gw .1 on-link")
host("l1-plc-02", "pve", 412, "STL01", 60, "Line 1 capper PLC", "plc", [235, 495], "L1", "Static /28 micro-subnet", "plc-line1, purdue:l1, line:1, type:plc", "GRP-PLC-LINE1, GRP-PLC-ALL", "10.10.60.211/28")
host("l2-hmi-01", "pve", 422, "STL01", 60, "Line 2 HMI", "hmi", [330, 495], "L2", "ZTB DHCP /32", "hmi-line2, purdue:l2, line:2, type:hmi", "GRP-HMI-LINE2, GRP-HMI-ALL", "Polls Line 2 PLC")
host("l2-plc-01", "pve", 421, "STL01", 60, "Line 2 labeler PLC", "plc", [410, 495], "L1", "ZTB DHCP /32", "plc-line2, purdue:l1, line:2, type:plc", "GRP-PLC-LINE2, GRP-PLC-ALL", "")
host("ot-decoy-01", "pve", 440, "STL01", 60, "OT decoy (trap)", "decoy", [490, 495], "L2", "Static /32", "", "NET-DECOY-OT", "Any touch trips the kill switch")
host("stl-rt-lxc01", "pve", 101, "STL01", 80, "Legacy MES + paging gateway (RT-LEGACY)", "server", [490, 300], "", "ZTB DHCP /24", "", "RT SPOKE SUBNETS", "VLAN 80 RT-LEGACY: only VLAN in the routed tunnel; talks by IP to DC VLAN 110 (legacy app) and 120 (voice)")

# DAL (dal-ztb-pve) - mixed DHCP: per-VLAN server or relay
host("dal-web01", "dal", 301, "DAL", 20, "Web/IT host", "server", [1110, 300], "L4", "Relay to DC1 Windows DHCP, /32", "dal-web", "GRP-DAL-WEB, NET-DAL-IT", "VLAN 20 relay")
host("dal-iot-01", "dal", 311, "DAL", 20, "IoT sensor (lab)", "sensor", [1190, 300], "IoT", "Relay /32", "Lab-IOT, lab-trusted", "GRP-DAL-IOT", "Eric-style IoT tags")
host("dal-iot-04", "dal", 314, "DAL", 20, "IoT sensor (lab)", "sensor", [1270, 300], "IoT", "Relay /32", "Lab-IOT", "GRP-DAL-IOT", "")
host("dal-testrelay", "dal", 302, "DAL", 70, "Relay test host", "laptop", [1350, 300], "", "Relay to DC1 Windows DHCP, /32", "", "", "VLAN 70 relay")
host("dal-jump", "dal", 107, "DAL", 90, "Jump host (TestVMRT)", "workstation", [1450, 300], "", "Static /24", "", "GRP-DAL-JUMP", "VLAN 90 shared on routed tunnel")
host("dal-scada-01", "dal", 501, "DAL", 30, "SCADA", "server", [1110, 395], "L3", "ZTB DHCP server /32", "dal-scada", "GRP-DAL-SCADA, NET-DAL-OT", "")
host("dal-ews-01", "dal", 502, "DAL", 30, "Engineering WS", "workstation", [1190, 395], "L3", "ZTB DHCP server /32", "dal-engws", "GRP-DAL-ENGWS", "")
host("dal-iot-cam-01", "dal", 531, "DAL", 60, "IP camera", "camera", [1450, 395], "IoT", "ZTB DHCP server /32", "dal-camera", "GRP-DAL-CAMERA, NET-DAL-IOT", "")
host("dal-l1-hmi-01", "dal", 513, "DAL", 50, "Line 1 HMI", "hmi", [1110, 495], "L2", "ZTB DHCP server /32", "dal-hmi-line1", "GRP-DAL-HMI-LINE1", "")
host("dal-l1-plc-01", "dal", 511, "DAL", 50, "Line 1 PLC", "plc", [1230, 495], "L1", "DHCP reservation in /28 micro-subnet", "dal-plc-line1", "GRP-DAL-PLC-LINE1", "10.20.50.210/28, gw .209 from ZTB")
host("dal-l1-plc-02", "dal", 512, "DAL", 50, "Line 1 PLC", "plc", [1310, 495], "L1", "DHCP reservation in /28 micro-subnet", "dal-plc-line1", "GRP-DAL-PLC-LINE1", "10.20.50.211/28")

# DC1 (dc1-ms01) - destinations only
host("dc1-web", "dc1", 204, "DC1", 100, "Web app (ZPA app segment)", "server", [660, 578], ip="10.0.100.101", note="dc1-web.vbztbranch.us")
host("dc1-dns", "dc1", 0, "DC1", 100, "Windows DNS/DHCP", "server", [760, 578], ip="10.0.100.100", note="dc1-dns, VM 202")
host("dc1-rt-110", "dc1", 222, "DC1", 110, "Legacy app server (VLAN 110)", "server", [865, 578], ip="10.0.110.50", note="Fixed-IP legacy app (data port 5201, SFTP 22); no FQDN, calls branch back by IP")
host("dc1-voice-120", "dc1", 223, "DC1", 120, "Voice / paging server (VLAN 120)", "phone", [965, 578], ip="10.0.120.10", note="SIP/RTP: dynamic UDP ports, server-initiated calls")
for k in ("dc1-web", "dc1-dns", "dc1-rt-110", "dc1-voice-120"):
    H[k].pop("ct", None)
    H[k]["ct"] = 0

# Branch services (added 2026-12-16): centralized print, NVR, call manager and internal apps in DC1,
# plus a desk phone on the new STL voice VLAN 70. Built by branch/build-branch.sh, services by branchsvc.py.
host("stl-phone-01", "pve", 433, "STL01", 70, "Desk phone (SIP)", "phone", [490, 395], "", "ZTB DHCP /32", "", "NET-STL-VOICE", "Registers to the DC call manager over the routed tunnel")
host("dc1-print", "dc1", 230, "DC1", 110, "Print server (IPP 631)", "printer", [705, 505], ip="10.0.110.60", note="print.vbztbranch.us; pushes jobs to branch printers on 9100")
host("dc1-nvr", "dc1", 231, "DC1", 110, "Video recorder (NVR)", "camera", [790, 505], ip="10.0.110.70", note="Branch cameras push RTSP 554 over the routed tunnel")
host("dc1-callmgr", "dc1", 232, "DC1", 110, "Call manager (SIP)", "phone", [875, 505], ip="10.0.110.80", note="SIP 5060 UDP/TCP")
host("dc1-apps", "dc1", 233, "DC1", 100, "HR + Finance portals", "server", [960, 505], ip="10.0.100.110", note="hr / finance.vbztbranch.us, ZPA app segments")
# NAC demo: an unknown device plugged into the OT cell. Its MAC is NOT in ZTB Security > Trusted MAC Authentication.
host("ot-rogue-01", "pve", 441, "STL01", 60, "Unknown device (MAC not trusted)", "laptop", None, "", "ZTB DHCP /32", "", "", "MAC BC:24:11:29:25:D9 - not on the Trusted MAC list")


# Inventory completeness (2026-12-16 night): every host carries a Purdue level, endpoint tags and a policy group.
# Groups ending in * are inventory groups defined by tag, not yet referenced by a ZTB rule.
for _k, (_p, _t, _g) in {
 'it-endpoint-stl-01': ('L4', 'it-user, criticality:low, purdue:l4, site:stl', 'NET-IT-VLAN20, GRP-IT-USERS*'),
 'stl-guest-01': ('L5', 'guest, criticality:none, purdue:l5, zone:guest', 'Guest Zone, GRP-GUEST*'),
 'ot-decoy-01': ('L2', 'decoy, honeypot, criticality:high, purdue:l2', 'NET-DECOY-OT, GRP-DECOY*'),
 'stl-rt-lxc01': ('L3', 'mes, legacy, criticality:high, purdue:l3, rt:legacy', 'RT SPOKE SUBNETS, GRP-MES-LEGACY*'),
 'dal-web01': ('L4', 'dal-web, criticality:medium, purdue:l4', 'GRP-DAL-WEB, NET-DAL-IT'),
 'dal-iot-01': ('IoT', 'Lab-IOT, lab-trusted, type:sensor, purdue:iot', 'GRP-DAL-IOT'),
 'dal-iot-04': ('IoT', 'Lab-IOT, type:sensor, purdue:iot', 'GRP-DAL-IOT'),
 'dal-testrelay': ('L4', 'it-user, relay-test, criticality:low, purdue:l4', 'GRP-DAL-IT-USERS*'),
 'dal-jump': ('L3.5', 'jump-host, criticality:high, purdue:l3.5, rt:shared', 'GRP-DAL-JUMP'),
 'dal-scada-01': ('L3', 'dal-scada, type:scada, criticality:high, purdue:l3', 'GRP-DAL-SCADA, NET-DAL-OT'),
 'dal-ews-01': ('L3', 'dal-engws, type:engws, criticality:high, purdue:l3', 'GRP-DAL-ENGWS'),
 'dal-iot-cam-01': ('IoT', 'dal-camera, type:camera, criticality:medium, purdue:iot', 'GRP-DAL-CAMERA, NET-DAL-IOT'),
 'dal-l1-hmi-01': ('L2', 'dal-hmi-line1, type:hmi, line:1, purdue:l2', 'GRP-DAL-HMI-LINE1'),
 'dal-l1-plc-01': ('L1', 'dal-plc-line1, type:plc, line:1, purdue:l1', 'GRP-DAL-PLC-LINE1'),
 'dal-l1-plc-02': ('L1', 'dal-plc-line1, type:plc, line:1, purdue:l1', 'GRP-DAL-PLC-LINE1'),
 'stl-phone-01': ('L4', 'voip-phone, criticality:medium, purdue:l4', 'NET-STL-VOICE, GRP-VOICE*'),
 'dc1-web': ('L4', 'dc-app, zpa:app-segment, criticality:high, purdue:l4', 'NET-DC-SERVERS*, ZPA: dc1-web segment'),
 'dc1-dns': ('L4', 'dc-infra, dns, dhcp, criticality:high, purdue:l4', 'NET-DC-SERVERS*'),
 'dc1-rt-110': ('L4', 'dc-legacy-app, rt:legacy, criticality:high, purdue:l4', 'NET-DC-RT-110*'),
 'dc1-voice-120': ('L4', 'dc-voice, rt:voice, criticality:medium, purdue:l4', 'NET-DC-VOICE-120*'),
 'dc1-print': ('L4', 'dc-print, rt:legacy, criticality:medium, purdue:l4', 'NET-DC-RT-110*'),
 'dc1-nvr': ('L4', 'dc-nvr, rt:legacy, criticality:medium, purdue:l4', 'NET-DC-RT-110*'),
 'dc1-callmgr': ('L4', 'dc-callmgr, rt:voice, criticality:high, purdue:l4', 'NET-DC-RT-110*'),
 'ot-rogue-01': ('L2?', 'untrusted-mac, unknown, criticality:none', 'none - dropped by NAC-UNTRUSTED-MAC-DROP'),
 'dc1-apps': ('L4', 'dc-app, zpa:app-segment, criticality:high, purdue:l4', 'NET-DC-SERVERS*, ZPA: hr/finance segments'),
}.items():
    H[_k]['purdue'] = H[_k].get('purdue') or _p
    H[_k]['ztb_tags'] = _t if not H[_k].get('ztb_tags') or len(_t) > len(H[_k]['ztb_tags']) else H[_k]['ztb_tags']
    H[_k]['groups'] = _g if not H[_k].get('groups') or '*' in _g or len(_g) > len(H[_k]['groups']) else H[_k]['groups']


# SFO (Enhanced HA, two physical ZT 600s). LAN ge2 of both units is cabled into pve bridge vmbrsfo (nic0-nic3);
# clients sit on VLAN 100 (ClientVLAN 192.168.10.0/24, VRRP gateway .254). Built by sfo/build-sfo.sh.
host("sfo-client-01", "pve", 451, "SFO", 100, "Branch user (SFO)", "laptop", None, "L4", "ZTB DHCP (ClientVLAN 100)", "it-user, site:sfo, criticality:low, purdue:l4", "NET-SFO-CLIENTVLAN*, GRP-IT-USERS*", "Behind the SFO Enhanced HA pair")
host("sfo-client-02", "pve", 452, "SFO", 100, "Branch POS / kiosk (SFO)", "workstation", None, "L4", "ZTB DHCP (ClientVLAN 100)", "pos, site:sfo, criticality:medium, purdue:l4", "NET-SFO-CLIENTVLAN*, GRP-SFO-POS*", "Behind the SFO Enhanced HA pair")

# ---------------------------------------------------------------- tests
def T(id, frm, to, port, kind, expect, rule, story, policy="Security", **kw):
    d = dict(id=id, **{"from": frm}, to=to, port=port, kind=kind, expect=expect, rule=rule, story=story, policy=policy)
    d.update(kw)
    return d


STL_RULE = {"6": "PLANT-HMI1-PLC1", "7": "PLANT-HMI2-PLC2", "8": "PLANT-SCADA-PLC", "9": "PLANT-HIST-SCADA",
            "10": "PLANT-EWS-PLC-SSH / -MODBUS / EWS-HMI-SSH", "11": "PLANT-IT-HIST", "12": "PLANT-IT-PRINTER",
            "13": "PLANT-CAM-CLOUD", "14": "PLANT-L3-PATCH-DOMAIN", "15": "PLANT-OT-NO-INET", "16": "PLANT-IOT-NO-INET",
            "17": "PLANT-OT-EW-DROP", "18": "PLANT-IT-TO-OT-DROP", "19": "PLANT-OT-TO-IT-DROP", "20": "PLANT-IT-TO-IOT-DROP",
            "21": "PLANT-IOT-TO-PRIV-DROP", "MS28": "/28 micro-subnet (L2, never reaches ZTB)"}
STL_GROUP = {}
for g, ids in {"Purdue: who may talk to a PLC": ["T01", "T03", "T08", "T09", "T15", "T13", "T14"],
               "Same VLAN, still isolated (/32)": ["T02", "T04", "T05", "T06", "T10", "T12", "T27"],
               "Micro-subnet /28 (cell peers)": ["T07"],
               "IT <-> OT boundary": ["T11", "T16", "T17", "T18", "T28"],
               "IoT devices": ["T19", "T20", "T21", "T22", "T23"],
               "Internet egress from the plant": ["T24", "T25", "T26"]}.items():
    for i in ids:
        STL_GROUP[i] = g

stl_tests = []
with open(os.path.join(PLANT, "flows.csv")) as fh:
    for r in csv.DictReader(fh):
        kind = "https" if r["kind"] == "https" else "tcp"
        stl_tests.append(T(r["id"], r["from"], r["to"], r["port"], kind, r["expect"], STL_RULE.get(r["rule"], r["rule"]),
                           r["what it proves"], group=STL_GROUP.get(r["id"], "Other")))

DAL_GROUP = {}
for g, ids in {"Purdue: who may talk to a PLC": ["P01", "P02", "P06", "P08", "P09", "P10"],
               "Same VLAN, still isolated (/32 from ZTB DHCP)": ["P03", "P04", "P07", "P11", "P12", "P21"],
               "Micro-subnet /28 (DHCP reservation)": ["P05"],
               "IT <-> OT boundary": ["P13", "P14", "P15"],
               "IoT camera": ["P16", "P17", "P18"],
               "Internet egress from the plant": ["P19", "P20"]}.items():
    for i in ids:
        DAL_GROUP[i] = g
dal_tests = []
with open(os.path.join(PLANT, "dal-flows.csv")) as fh:
    for r in csv.DictReader(fh):
        kind = "https" if r["kind"] == "https" else "tcp"
        dal_tests.append(T(r["id"], r["from"], r["to"], r["port"], kind, r["expect"], r["rule"], r["what it proves"],
                           group=DAL_GROUP.get(r["id"], "Other")))

guest_tests = [
    T("G01", "stl-guest-01", "https://www.example.com/", 443, "https", "ALLOW", "GUEST_Internet-ALLOW + fwd Guest-Direct-Internet",
      "Guest reaches the internet", group="Internet only"),
    T("G02", "stl-guest-01", "ip.zscaler.com", 443, "egress", "DIRECT", "fwd Guest-Direct-Internet (ge5, skip ZIA)",
      "Guest traffic breaks out locally - not through ZIA", policy="Forwarding", group="Internet only"),
    T("G03", "it-endpoint-stl-01", "ip.zscaler.com", 443, "egress", "ZIA", "fwd Default ZIA Rule (ZIA-DTLS)",
      "Compare: the corporate IT user goes through ZIA", policy="Forwarding", group="Internet only"),
    T("G04", "stl-guest-01", "www.zoom.us", "", "dns", "ALLOW", "DNS Guest_Public_DNS (WAN DNS)",
      "Guest resolves public names", policy="DNS", group="Guest DNS"),
    T("G05", "stl-guest-01", "dc1-web.vbztbranch.us", "", "dns", "BLOCK", "DNS Guest_Internal_DNS_Reject",
      "Guest cannot even resolve internal names", policy="DNS", group="Guest DNS"),
    T("G06", "stl-guest-01", "it-endpoint-stl-01", 22, "tcp", "BLOCK", "GUEST_All-DROP",
      "Guest cannot reach corporate devices at the site", group="No lateral movement"),
    T("G07", "stl-guest-01", "dc1-web", 80, "tcp", "BLOCK", "GUEST_All-DROP",
      "Guest cannot reach the data center", group="No lateral movement"),
    T("G08", "stl-guest-01", "dc1-web.vbztbranch.us", "", "zpa", "BLOCK", "GUEST_ZPA-DROP + DNS reject",
      "Guest cannot use private apps over ZPA", group="No lateral movement"),
]

zpa_tests = [
    T("Z01", "it-endpoint-stl-01", "dc1-web.vbztbranch.us", "", "dns", "ALLOW", "DNS Default-ZPA-DNS-Policy",
      "Branch DNS answers app FQDNs with a ZPA synthetic IP", policy="DNS", group="Branch to DC by FQDN (ZPA)"),
    T("Z02", "it-endpoint-stl-01", "dc1-web.vbztbranch.us", "", "zpa", "ALLOW", "fwd Default-ZPA-PBR",
      "STL user opens the DC web app by name - brokered by ZPA, no route to the DC", policy="Forwarding", group="Branch to DC by FQDN (ZPA)"),
    T("Z03", "dal-web01", "dc1-web.vbztbranch.us", "", "zpa", "ALLOW", "fwd Default-ZPA-PBR",
      "Dallas host opens the same app by name", policy="Forwarding", group="Branch to DC by FQDN (ZPA)"),
    T("Z04", "stl-guest-01", "dc1-web.vbztbranch.us", "", "zpa", "BLOCK", "GUEST_ZPA-DROP",
      "Guests are excluded from private apps", group="Who is excluded"),
]

rt_tests = [
    T("R01", "stl-rt-lxc01", "dc1-rt-110", 5201, "tcp", "ALLOW", "fwd RT-to-DC (routed tunnel)",
      "Legacy MES on VLAN 80 pushes batch data to the DC legacy app on a hard-coded IP and port (5201). The app has no FQDN and the server calls back by IP, so it cannot be a ZPA app segment.",
      policy="Forwarding", group="Why VLAN 80 needs the tunnel: legacy app (DC VLAN 110)"),
    T("R02", "stl-rt-lxc01", "dc1-rt-110", 22, "tcp", "ALLOW", "fwd RT-to-DC (routed tunnel)",
      "Same legacy server, nightly SFTP file drop by IP", policy="Forwarding", group="Why VLAN 80 needs the tunnel: legacy app (DC VLAN 110)"),
    T("R03", "stl-rt-lxc01", "dc1-voice-120", "", "ping", "ALLOW", "fwd RT-to-DC",
      "Paging/voice gateway on VLAN 80 reaches the DC voice server on VLAN 120. SIP/RTP uses dynamic UDP ports and the server initiates calls to the gateway; ZPA only brokers sessions started from the branch.",
      policy="Forwarding", group="Why VLAN 80 needs the tunnel: voice (DC VLAN 120)"),
    T("R04", "stl-rt-lxc01", "10.20.80.1", "", "ping", "ALLOW", "fwd RT-to-DAL",
      "Plant to plant: STL VLAN 80 replicates recipes with Dallas VLAN 80. ZPA connects users to apps, not site to site, so this rides the tunnel (via the RT hub).",
      policy="Forwarding", group="Site to site (STL VLAN 80 <-> DAL VLAN 80)"),
    T("R05", "it-endpoint-stl-01", "dc1-rt-110", 22, "tcp", "BLOCK", "No RT forwarding rule for VLAN 20",
      "The crutch is scoped: IT users on VLAN 20 get no route to the DC. They reach DC apps by name over ZPA.",
      policy="Forwarding", group="Scoped: only listed VLANs ride the tunnel"),
    T("R06", "dal-jump", "dc1-rt-110", 22, "tcp", "BLOCK", "DAL RT-to-DC is scoped to 10.20.80.0/24 only",
      "Dallas VLAN 90 has no routed-tunnel rule, so it cannot reach the DC by IP", policy="Forwarding", group="Scoped: only listed VLANs ride the tunnel"),
    T("R07", "dal-jump", "stl-rt-lxc01", "", "ping", "BLOCK", "DAL RT-to-STL is scoped to 10.20.80.0/24 only",
      "Dallas VLAN 90 cannot reach the STL legacy VLAN either: its packets take the default WAN route, not the tunnel", policy="Forwarding", group="Scoped: only listed VLANs ride the tunnel"),
]

daltest = [
    ("D01", "dal-iot-01", "10.20.20.100", 80, "ALLOW", "DAL-IOT-TO-WEB-TELEMETRY", "IoT sends telemetry to the web tier"),
    ("D02", "dal-web01", "10.20.20.109", 8080, "ALLOW", "DAL-WEB-POLL-IOT", "Web tier polls the IoT device API"),
    ("D03", "dal-jump", "10.20.20.100", 22, "ALLOW", "DAL-JUMP-SSH", "Jump host may SSH to servers"),
    ("D04", "dal-jump", "10.20.20.108", 22, "ALLOW", "DAL-JUMP-SSH", "Jump host may SSH to IoT"),
    ("D05", "dal-iot-01", "10.20.20.110", 8080, "ALLOW", "Lab-Trusted", "Tag lab-trusted pair (.108 <-> .110)"),
    ("D06", "dal-iot-04", "10.20.20.111", 8080, "BLOCK", "Lab-EW-Block", "IoT to IoT lateral movement blocked"),
    ("D07", "dal-web01", "10.20.20.102", 22, "BLOCK", "DAL-DENY-ALL-EW", "Web to web SSH blocked (same VLAN)"),
    ("D08", "dal-web01", "10.20.20.102", 80, "BLOCK", "DAL-DENY-ALL-EW", "Web to web HTTP blocked"),
    ("D09", "dal-iot-01", "10.20.20.100", 22, "BLOCK", "DAL-DENY-ALL-EW", "IoT cannot SSH the web tier"),
    ("D10", "dal-jump", "10.20.20.100", 80, "BLOCK", "DAL-DENY-ALL-EW", "Jump host gets SSH only"),
]
role_tests = [T(i, f, d, p, "tcp", e, r, s, group="Role-based east-west, one flat VLAN") for i, f, d, p, e, r, s in daltest]

lease_tests = [
    T("L01", "dal-web01", "", "", "lease", "/32", "VLAN 20 relay to DC1 Windows DHCP", "Relayed lease is still a /32", policy="DHCP", group="Dallas: mixed server + relay"),
    T("L02", "dal-testrelay", "", "", "lease", "/32", "VLAN 70 relay to DC1 Windows DHCP", "Second relay VLAN", policy="DHCP", group="Dallas: mixed server + relay"),
    T("L03", "dal-scada-01", "", "", "lease", "/32", "VLAN 30 ZTB DHCP server, Device /32", "ZTB server hands out a /32", policy="DHCP", group="Dallas: mixed server + relay"),
    T("L04", "dal-l1-hmi-01", "", "", "lease", "/32", "VLAN 50 ZTB DHCP server, Device /32", "HMI on the OT cell VLAN is a /32", policy="DHCP", group="Dallas: mixed server + relay"),
    T("L05", "dal-l1-plc-01", "", "", "lease", "/28", "VLAN 50 reservation + micro-subnet /28", "PLC gets a /28 and gateway .209 from DHCP", policy="DHCP", group="Dallas: mixed server + relay"),
    T("L06", "dal-iot-cam-01", "", "", "lease", "/32", "VLAN 60 ZTB DHCP server, Device /32", "Camera is a /32", policy="DHCP", group="Dallas: mixed server + relay"),
    T("L07", "it-endpoint-stl-01", "", "", "lease", "/32", "STL ZTB DHCP server", "STL user is a /32", policy="DHCP", group="STL01: ZTB DHCP server + static micro-subnet"),
    T("L08", "l1-plc-01", "", "", "lease", "/28", "Static endpoint, micro-subnet /28", "STL PLC is statically addressed in a /28", policy="DHCP", group="STL01: ZTB DHCP server + static micro-subnet"),
    T("L09", "stl-guest-01", "", "", "lease", "/32", "Guest VLAN 40, ZTB DHCP", "Guest is a /32 too", policy="DHCP", group="STL01: ZTB DHCP server + static micro-subnet"),
]

# kill switch expectations per level (levels are NOT cumulative)
def ks(t, y="ALLOW", o="ALLOW", r="BLOCK"):
    t["ks"] = {"yellow": y, "orange": o, "red": r}


byid = {t["id"]: t for t in stl_tests + dal_tests}
byid["T07"]["story"] = "PLC to PLC inside the Line 1 /28 micro-subnet talks at L2 (never reaches the ZTB)"
for i in ("T01", "T08", "T16", "T19", "T21"):
    ks(byid[i])
ks(byid["T07"], r="ALLOW")
ks(byid["T13"], "BLOCK", "BLOCK", "BLOCK")
byid["T16"]["ks"]["orange"] = "BLOCK"
for i in ("P01", "P06", "P10"):
    ks(byid[i])
ks(byid["P05"], r="ALLOW")
ks(byid["P08"], "BLOCK", "BLOCK", "BLOCK")
ks(byid["P13"], o="BLOCK")

G_RT = "Cameras and phones to the DC (routed tunnel)"
G_DC = "DC services into the branch (least privilege)"
G_ZPA = "Private apps by name (ZPA, per-site policy)"
G_ZIA = "Internet (ZIA from the branch)"
branch_tests = [
    T("B01", "iot-cam-01", "dc1-nvr", 554, "tcp", "ALLOW", "BR-CAM-TO-DC-NVR",
      "Branch camera streams RTSP to the DC recorder over the routed tunnel", group=G_RT),
    T("B02", "stl-phone-01", "dc1-callmgr", 5060, "tcp", "ALLOW", "BR-PHONE-TO-DC-CALLMGR",
      "Desk phone on voice VLAN 70 registers to the DC call manager (SIP)", group=G_RT),
    T("B03", "stl-phone-01", "dc1-nvr", 554, "tcp", "BLOCK", "BR-VOICE-TO-PRIV-DROP",
      "The phone can reach the call manager and nothing else private", group=G_RT),
    T("B04", "iot-cam-01", "dc1-callmgr", 5060, "tcp", "BLOCK", "PLANT-IOT-TO-PRIV-DROP",
      "The camera can reach the recorder only, not other DC services", group=G_RT),
    T("B05", "it-endpoint-stl-01", "dc1-nvr", 554, "tcp", "BLOCK", "fwd RT-to-DC covers VLANs 50/70/80 only",
      "IT users get DC apps through ZPA, not by routing into the DC", policy="Forwarding", group=G_RT),
    T("B06", "dc1-print", "iot-printer-01", 9100, "tcp", "ALLOW", "BR-DC-PRINTSRV-TO-PRINTER",
      "Central print server pushes a job to the branch label printer (JetDirect 9100)", group=G_DC),
    T("B07", "dc1-print", "iot-cam-01", 22, "tcp", "BLOCK", "BR-DC-TO-BRANCH-DROP",
      "The print server cannot touch anything else in the branch", group=G_DC),
    T("B08", "dc1-nvr", "iot-printer-01", 9100, "tcp", "BLOCK", "BR-DC-TO-BRANCH-DROP",
      "Other DC servers cannot reach the branch printer", group=G_DC),
    T("B10", "it-endpoint-stl-01", "print.vbztbranch.us", "", "zpa", "ALLOW", "ZPA STL-----DC1-App-FQDN (+DC1-Print-Service)",
      "STL user prints to the DC print server by name through ZPA (IPP 631)", policy="ZPA access", group=G_ZPA,
      path=":631/", app_host="dc1-print"),
    T("B11", "it-endpoint-stl-01", "hr.vbztbranch.us", "", "zpa", "ALLOW", "ZPA STL-----DC1-App-FQDN (+DC1-HR-Portal)",
      "STL user opens the HR portal by name", policy="ZPA access", group=G_ZPA, app_host="dc1-apps"),
    T("B12", "it-endpoint-stl-01", "finance.vbztbranch.us", "", "zpa", "BLOCK", "No STL01 rule for DC1-Finance-Portal",
      "Finance is published to Dallas only: STL gets no synthetic IP and no path", policy="ZPA access", group=G_ZPA, app_host="dc1-apps"),
    T("B13", "dal-web01", "finance.vbztbranch.us", "", "zpa", "ALLOW", "ZPA DAL------DC1-App-FQDN (+Finance)",
      "Dallas opens the same Finance portal: same app, different site, different answer", policy="ZPA access", group=G_ZPA, app_host="dc1-apps"),
    T("B20", "it-endpoint-stl-01", "http://www.888casino.com/", "", "url", "BLOCK", "ZIA LAB-BRANCH-BLOCK-GAMBLING",
      "Branch internet goes through ZIA: gambling is blocked with a Zscaler block page", policy="ZIA URL filtering", group=G_ZIA),
    T("B21", "it-endpoint-stl-01", "http://example.com/", "", "url", "ALLOW", "ZIA default allow",
      "Normal sites load as usual", policy="ZIA URL filtering", group=G_ZIA),
    T("B22", "dal-web01", "http://www.888casino.com/", "", "url", "BLOCK", "ZIA LAB-BRANCH-BLOCK-GAMBLING (DallasClub)",
      "Same ZIA policy applies at Dallas", policy="ZIA URL filtering", group=G_ZIA),
]


# ---------------------------------------------------------------- internet, AI, geo (2026-12-16)
byid["T21"]["to"] = "https://www.verkada.com/"
byid["T21"]["story"] = "Camera reaches its vendor cloud (Verkada) and nothing else"
byid["T21"]["rule"] = "PLANT-CAM-CLOUD"
byid["T23"]["story"] = "The printer cannot browse the internet (only its vendor cloud, see Internet & AI)"

G_VEN = "Devices reach only their vendor cloud (ZTB domain rules)"
G_AI = "AI apps: sanctioned yes, shadow AI no, devices never (ZIA + ZTB)"
G_GEO = "Geo-blocking by destination country (ZIA cloud firewall)"
WEB = "it-endpoint-stl-01"
inet_tests = [
    T("I01", "iot-printer-01", "https://www.hpsmart.com/", 443, "https", "ALLOW", "PLANT-PRINTER-CLOUD",
      "The label printer reaches HP's cloud (HP Smart / ePrint) for firmware and cloud print", group=G_VEN),
    T("I02", "iot-printer-01", "https://www.example.com/", 443, "https", "BLOCK", "PLANT-IOT-NO-INET",
      "...and nothing else on the internet", group=G_VEN),
    T("I03", "iot-cam-01", "https://www.verkada.com/", 443, "https", "ALLOW", "PLANT-CAM-CLOUD",
      "The camera reaches its vendor cloud (Verkada) only", group=G_VEN),
    T("I04", "iot-cam-01", "https://www.example.com/", 443, "https", "BLOCK", "PLANT-IOT-NO-INET",
      "The camera cannot browse anywhere else", group=G_VEN),
    T("I05", WEB, "https://chatgpt.com/", 443, "https", "ALLOW", "ZIA SaaS Application Policy (sanctioned GenAI)",
      "A user opens ChatGPT: sanctioned AI is allowed (and visible in ZIA logs)", policy="ZIA SaaS policy", group=G_AI),
    T("I06", WEB, "https://gemini.google.com/", 443, "https", "ALLOW", "ZIA SaaS Application Policy (sanctioned GenAI)",
      "Google Gemini is allowed too", policy="ZIA SaaS policy", group=G_AI),
    T("I07", WEB, "http://chat.deepseek.com/", "", "url", "BLOCK", "ZIA LAB-AI-BLOCK-DEEPSEEK",
      "Shadow AI: DeepSeek gets the Zscaler block page", policy="ZIA SaaS policy", group=G_AI),
    T("I08", "iot-cam-01", "https://api.openai.com/", 443, "https", "BLOCK", "PLANT-IOT-NO-INET",
      "A camera never talks to an AI API, even a sanctioned one", group=G_AI),
    T("I09", "l1-plc-01", "https://api.openai.com/", 443, "https", "BLOCK", "PLANT-OT-NO-INET",
      "A PLC has no path to any AI service", group=G_AI),
    T("I10", WEB, "http://www.yandex.ru/", "", "url", "BLOCK", "ZIA LAB-GEO-BLOCK-RU-KP-CN",
      "Russia: blocked by destination country", policy="ZIA firewall", group=G_GEO),
    T("I11", WEB, "http://kcna.kp/", "", "url", "BLOCK", "ZIA LAB-GEO-BLOCK-RU-KP-CN",
      "North Korea: blocked by destination country", policy="ZIA firewall", group=G_GEO),
    T("I12", WEB, "http://www.tsinghua.edu.cn/", "", "url", "BLOCK", "ZIA LAB-GEO-BLOCK-RU-KP-CN",
      "China: blocked by destination country", policy="ZIA firewall", group=G_GEO),
    T("I13", WEB, "http://example.com/", "", "url", "ALLOW", "ZIA default allow",
      "Everything else still works", policy="ZIA URL filtering", group=G_GEO),
]

G_SCAN = "An attacker on the internet side of the plant"
G_IN = "The only way in: ZPA, after sign-in"
STL_WAN = "192.168.1.13"
dark_tests = [
    T("O01", "outside", STL_WAN, 22, "tcp", "BLOCK", "ZTB WAN: no inbound listeners",
      "SSH to the plant's WAN address: nothing answers", group=G_SCAN, policy="ZTB WAN"),
    T("O02", "outside", STL_WAN, 443, "tcp", "BLOCK", "ZTB WAN: no inbound listeners",
      "HTTPS to the WAN: no web portal, no VPN login page to attack", group=G_SCAN, policy="ZTB WAN"),
    T("O03", "outside", STL_WAN, 502, "tcp", "BLOCK", "ZTB WAN: no inbound listeners",
      "Modbus from the internet: nothing answers", group=G_SCAN, policy="ZTB WAN"),
    T("O04", "outside", STL_WAN, "top 100", "scan", "BLOCK", "ZTB WAN: no inbound listeners",
      "Port scan of the plant's WAN (top 100 ports): zero open", group=G_SCAN, policy="ZTB WAN"),
    T("O05", "outside", STL_WAN, "", "ping", "BLOCK", "ZTB WAN: no inbound listeners",
      "It does not even answer ping", group=G_SCAN, policy="ZTB WAN"),
    T("O06", "outside", "l1-plc-01", 502, "tcp", "BLOCK", "No inbound route to plant subnets",
      "Go straight for a PLC: its address is not reachable from outside", group=G_SCAN, policy="ZTB WAN"),
    T("O07", "outside", "https://demo-x0a-vbztbranch-us.two.zsproxy.net/", "", "ba", "ZPA LOGIN",
      "ZPA Browser Access (Lab-Demo-Dashboards) + access rule Allow VB Proxmox",
      "The demo console is reachable only through ZPA: Zscaler sends you to sign in first", group=G_IN, policy="ZPA access"),
    T("O08", "outside", "https://pve-x07-vbztbranch-us.two.zsproxy.net/", "", "ba", "ZPA LOGIN",
      "ZPA Browser Access (Proxmox-Cluster-GUI) + access rule Allow VB Proxmox",
      "Same for Proxmox: identity first, then a brokered session through the App Connector", group=G_IN, policy="ZPA access"),
    T("O09", "outside", "https://plant-vendors-vbztbranch-us.pra.two.zscalerportal.net/", "", "ba", "ZPA LOGIN",
      "ZPA PRA portal Plant Vendor Portal + access rule PRA-OT-Vendors-STL-Plant",
      "OT vendor portal (Privileged Remote Access): sign in first, then a recorded SSH console to Line 1 only. No VPN, no open port at the plant",
      group=G_IN, policy="ZPA access"),
]


G_NAT0 = "M&A day one: apps by name over ZPA (the default, overlap does not matter)"
G_NAT = "Exception: a legacy app reached only by IP (NAT on the routed tunnel)"
G_MGT = "Operate it: management, monitoring"
plat_tests = [
    T("N02", "stl-rt-lxc01", "dc1-web.vbztbranch.us", "", "zpa", "ALLOW", "ZPA STL-----DC1-App-FQDN",
      "The acquired plant (10.10.80.0/24, overlapping) opens the DC app by name through ZPA. ZPA connects users to apps, not networks, so the overlap never matters: no route, no NAT, no tunnel",
      group=G_NAT0, policy="ZPA access"),
    T("N01", "stl-rt-lxc01", "10.0.110.50", 7070, "seenas", "NAT",
      "fwd MA-OVERLAP-SNAT-to-DC-legacy (policy-based SNAT, address pool 172.31.80.10-20) + route MA-NAT-POOL-ADVERTISE shared over RT",
      "The exception: one legacy app has no name and is called by IP (10.0.110.50:7070), so ZPA cannot front it. Only that flow rides the routed tunnel, and the ZTB source-NATs it to a unique pool so the DC sees 172.31.80.x and the overlap never collides. Everything else from the acquired plant stays on ZPA",
      group=G_NAT, policy="Forwarding",
      chain_fixed=[["DNS", "None: legacy app by IP"], ["Security", "System-All-Networks (flow log)"],
                   ["Forwarding", "MA-OVERLAP-SNAT-to-DC-legacy: routed tunnel + SNAT to 172.31.80.10-20"],
                   ["Forwarding", "DC1: DC-SVC-TO-MA-NAT-POOL returns replies to the hub"]]),
    T("S01", "outside", "192.168.1.13", "", "snmp", "BLOCK", "Site SNMP WAN access: ge5, client 192.168.1.236/32 only (SNMPv3 SHA-512 / AES-256)",
      "SNMPv3 on the WAN answers only the NOC (ZTB Watch). Anyone else polling the plant WAN gets silence",
      group=G_MGT, policy="Management",
      chain_fixed=[["Security", "SNMP WAN access: ge5, client 192.168.1.236/32"], ["Security", "Global: SNMPv2 off, SNMPv3 SHA-512/AES-256"]]),
]


def bygroup(tests, groups):
    order = list(dict.fromkeys(groups.values()))
    return sorted(tests, key=lambda t: (order.index(t["group"]) if t["group"] in order else 99, t["id"]))


stl_tests = bygroup(stl_tests, STL_GROUP)
dal_tests = bygroup(dal_tests, DAL_GROUP)

scenarios = [
    dict(id="stl", title="Plant floor microsegmentation - St. Louis", site="STL01",
         pitch="A bottling plant on one ZTB. Every device is a /32 (or a /28 cell), so even devices on the same VLAN can only talk through the ZTB. Policy is written with tag-based groups (type:plc, line:1, purdue:l3), not IP lists.",
         tests=stl_tests),
    dict(id="dal", title="Plant floor microsegmentation - Dallas (DHCP-driven)", site="DAL",
         pitch="Same plant design, but the devices are plain DHCP clients. The ZTB itself hands out the /32 and the /28 micro-subnet (via reservation and a gateway inside the /28), so nothing is configured on the device.",
         tests=dal_tests),
    dict(id="guest", title="Guest Wi-Fi: internet only", site="STL01",
         pitch="Guest VLAN 40 sits in the Guest Zone. Template rules keyed on the zone allow internet only, DNS rejects internal names, and forwarding sends guests straight out the local WAN instead of through ZIA.",
         tests=guest_tests),
    dict(id="zpa", title="Private apps by FQDN over ZPA (branch to DC)", site="STL01 / DAL",
         pitch="Users at the branch open dc1-web.vbztbranch.us by name. The ZTB's DNS answers with a ZPA synthetic IP and forwards the session to ZPA, which connects through the App Connector in the DC. No routes, no VPN, per-app access policy.",
         tests=zpa_tests),
    dict(id="branch", title="Branch services: cameras, voice, print, ZPA and ZIA", site="STL01 / DAL / DC1",
         pitch="A typical branch with centralized services. Cameras and phones use the routed tunnel to reach exactly one DC server each. The DC print server can push to the branch printer and nothing else. Users reach print, HR and Finance by name through ZPA, with per-site access policy. Internet goes through ZIA URL filtering. One ZTB enforces all of it.",
         tests=branch_tests),
    dict(id="inet", title="Internet, AI and geo-blocking", site="STL01",
         pitch="Most printers and cameras need their vendor cloud, so the ZTB allows each device type exactly one vendor domain set and nothing else. Users get sanctioned AI (ChatGPT, Gemini); shadow AI like DeepSeek gets a Zscaler block page; plant devices never reach any AI API. ZIA's cloud firewall drops anything going to Russia, North Korea or China.",
         tests=inet_tests),
    dict(id="dark", title="Dark plant: nothing to find from the internet", site="STL01",
         pitch="We play attacker on the WAN side of St. Louis (the lab LAN in front of the ZTB stands in for the internet). The ZTB opens no inbound ports and the plant subnets are not routable from outside, so a scan finds nothing. The only way to an app is ZPA: the user signs in to Zscaler and ZPA brokers an outbound-initiated session through the App Connector.",
         tests=dark_tests),
    dict(id="rt", title="Routed tunnel: site to DC and site to site", site="STL01 / DAL / DC1",
         pitch="The routed tunnel is a crutch, not the default: users and most apps reach the DC by name over ZPA. STL VLAN 80 (RT-LEGACY, 10.10.80.0/24) holds the two things ZPA cannot carry here: a legacy MES that talks to a DC app by hard-coded IP and is called back by it (DC VLAN 110), and a paging/voice gateway whose SIP/RTP uses dynamic ports and server-initiated calls (DC VLAN 120). The RT forwarding rules list only the VLANs that need IP routing: VLAN 80 here, plus cameras (VLAN 50) and phones (VLAN 70) in the Branch services scenario. Everything else never enters the tunnel. The tunnels are encrypted and run over the internet to the RT hub (dc-ztb-hub-rt) in DC1, which routes to the DC core (BGP) and between plants: site to site is hub-and-spoke (traceroute STL to Dallas shows the hub overlay 100.64.193.93 as hop 2).",
         tests=rt_tests),
    dict(id="roles", title="Role-based east-west on one flat VLAN - Dallas", site="DAL",
         pitch="Dallas VLAN 20 is one flat subnet with web servers, IoT sensors and a jump host. Rules by role (group or tag) decide who talks; everything else on the VLAN is denied.",
         tests=role_tests),
    dict(id="plat", title="Operate it: M&A NAT, management, monitoring", site="STL01 / DC1",
         pitch="The day-two story. An acquired plant keeps its overlapping subnet and joins on day one: its users reach DC apps by name over ZPA, which is per-app, so the overlap never matters and nothing is routed. Only an app that can be reached solely by IP needs the routed tunnel, and that one flow is source-NATed to a unique pool on a single forwarding rule. Admins get a cloud CLI to each appliance in the ZTB console, with no inbound port and an allow-listed command set. The NOC polls SNMPv3 (SHA-512 / AES-256) from one allowed address; nobody else gets an answer. Every rule logs every flow.",
         tests=plat_tests),
    dict(id="survive", title="Internet down: the plant keeps running", site="STL01", cut=True,
         pitch="We pull St. Louis off the internet (every packet from its WAN to anything beyond the local LAN is dropped at the switch), so ZIA, ZPA and the ZTB cloud are all unreachable. East-west policy lives on the appliance: allowed plant flows keep working, blocked flows stay blocked, and nothing local ever needed the cloud. Cloud paths (ZIA internet, ZPA private apps, guest internet) stop, as they should, and come back by themselves when the link returns. 'Prefer local learned routes over the ZIA and ZPA policies' is on at every site so local subnets never hairpin to the cloud.",
         tests=[]),
    dict(id="dhcp", title="Addressing: /32, /28 micro-subnet, server and relay", site="STL01 / DAL",
         pitch="How each device got its address. Dallas runs mixed mode: ZTB DHCP server on the plant VLANs and relay to the central Windows DHCP server on IT VLANs, on the same appliance.",
         tests=lease_tests),
]

dhcp_hosts = [
    dict(host="dal-web01", site="DAL", vlan=20, mode="Relay to 10.0.100.100 (DC1 Windows)", expect="/32"),
    dict(host="dal-testrelay", site="DAL", vlan=70, mode="Relay to 10.0.100.100", expect="/32"),
    dict(host="dal-scada-01", site="DAL", vlan=30, mode="ZTB server (DAL-PLANT-DHCP-SERVER)", expect="/32"),
    dict(host="dal-ews-01", site="DAL", vlan=30, mode="ZTB server", expect="/32"),
    dict(host="dal-l1-hmi-01", site="DAL", vlan=50, mode="ZTB server", expect="/32"),
    dict(host="dal-l1-plc-01", site="DAL", vlan=50, mode="ZTB server, reserved + micro-subnet", expect="/28"),
    dict(host="dal-l1-plc-02", site="DAL", vlan=50, mode="ZTB server, reserved + micro-subnet", expect="/28"),
    dict(host="dal-iot-cam-01", site="DAL", vlan=60, mode="ZTB server", expect="/32"),
    dict(host="it-endpoint-stl-01", site="STL01", vlan=20, mode="ZTB server", expect="/32"),
    dict(host="stl-scada-01", site="STL01", vlan=30, mode="ZTB server", expect="/32"),
    dict(host="stl-guest-01", site="STL01", vlan=40, mode="ZTB server (Guest Zone)", expect="/32"),
    dict(host="l1-plc-01", site="STL01", vlan=60, mode="Static endpoint, micro-subnet /28", expect="/28"),
]

killswitch = dict(
    settle=45, max_minutes=5,
    sites={"STL01": dict(label="St. Louis plant", tests=["T01", "T07", "T08", "T13", "T16", "T19", "T21"]),
           "DAL": dict(label="Dallas plant", tests=["P01", "P05", "P06", "P08", "P10", "P13"])},
    decoy=dict(site="STL01", attacker_host="it-endpoint-stl-01", decoy_ip="10.10.60.100", port=445,
               tests=["T01", "T07", "T08", "T13", "T16", "T19", "T21"]),
    levels=dict(
        yellow="Block remote admin (SSH/RDP/SMB) into OT. Production keeps running.",
        orange="Yellow, plus isolate IT from OT completely.",
        red="Full plant lockdown: every flow through the ZTB drops. Peers inside a /28 cell keep talking (L2)."),
)

# ---------------------------------------------------------------- policy chain per test
RT_VLANS = {"STL01": {50, 70, 80}, "DAL": {80}}
ZPA_RULE = {"STL01": "STL-----DC1-App-FQDN", "DAL": "DAL------DC1-App-FQDN"}


def ip_site(x):
    x = str(x)
    if x in H:
        return H[x]["site"]
    if x.startswith("10.10."):
        return "STL01"
    if x.startswith("10.20."):
        return "DAL"
    if x.startswith("10.0."):
        return "DC1"
    return None


def chain_for(t):
    k, r, frm = t["kind"], t["rule"], t["from"]
    if frm == "outside" or k == "lease" or frm not in H:
        return []
    src = H[frm]
    site, vlan = src["site"], src["vlan"]
    guest = site == "STL01" and vlan == 40
    blocked = t["expect"] == "BLOCK"
    c = []
    if k == "dns":
        return [["DNS", r.replace("DNS ", "")]]
    if k == "zpa":
        if guest:
            return [["DNS", "Guest_Internal_DNS_Reject"], ["Security", "GUEST_ZPA-DROP"]]
        c = [["DNS", "Default ZPA DNS: answers a ZPA synthetic IP"],
             ["Security", "System-All-Networks (no site rule matches; ZPA decides)"],
             ["Forwarding", "Default-ZPA-PBR: to ZPA"]]
        z = r[4:] if r.startswith("ZPA ") else (r if blocked else ZPA_RULE.get(site, ""))
        c.append(["ZPA", z + ("" if not blocked or "No " in r else "")])
        return c
    if k in ("url", "https", "egress"):
        if guest:
            return [["DNS", "Guest_Public_DNS (WAN DNS)"], ["Security", "GUEST_Internet-ALLOW"],
                    ["Forwarding", "Guest-Direct-Internet: local breakout"]]
        c = [["DNS", "Default DNS (corporate resolver)"]]
        zia = r.startswith("ZIA ")
        sec = "System-All-Networks" if (zia or r.startswith("fwd")) else r
        c.append(["Security", sec])
        if blocked and not zia:
            return c
        c.append(["Forwarding", "Default ZIA Rule: ZIA over DTLS"])
        c.append(["ZIA", r[4:] if zia else "Default allow"])
        return c
    dsite = ip_site(t["to"])
    if not dsite or dsite == site:
        c.append(["Security", r])
        c.append(["Forwarding", "Local: the ZTB routes between its own VLANs"])
        if blocked:
            c.pop()
        return c
    c.append(["DNS", "None: reached by IP, no FQDN"])
    sec = r if not (r.startswith("fwd") or "RT" in r or "No RT" in r or "scoped" in r or "covers" in r) else "System-All-Networks (flow log)"
    c.append(["Security", sec])
    if blocked and sec == r:
        return c
    if site == "DC1":
        c.append(["Forwarding", "DC hub: BGP route back over the tunnel"])
    elif vlan in RT_VLANS.get(site, set()):
        name = "RT-to-DC" if dsite == "DC1" else ("RT-to-DAL" if dsite == "DAL" else "RT-to-STL")
        c.append(["Forwarding", name + ": routed tunnel over the internet to the RT hub"])
    else:
        c.append(["Forwarding", "No routed-tunnel rule for VLAN %s: never enters the tunnel" % vlan])
    return c



# ---------------------------------------------------------------- SFO Enhanced HA + PSE proofs
_ZIA_CHAIN = [["DNS", "Default DNS"], ["Security", "System-All-Networks"], ["Forwarding", "Default ZIA Rule: ZIA over DTLS"], ["ZIA", "Default allow"]]
_ZPA_CHAIN = [["DNS", "Default ZPA DNS: answers a ZPA synthetic IP"], ["Security", "System-All-Networks (no site rule matches; ZPA decides)"], ["Forwarding", "Default-ZPA-PBR: to ZPA"], ["ZPA", "SFO access to DC1 apps"]]
sfo_tests = [
    T("H01", "sfo-client-01", "", "", "lease", "/24", "SFO ClientVLAN 100 DHCP", "Client gets its lease from the active unit's DHCP (ClientVLAN 192.168.10.0/24)", group="Baseline", policy="DHCP"),
    T("H02", "sfo-client-01", "192.168.10.254", "", "ping", "ALLOW", "VRRP gateway", "Gateway answers: the VRRP virtual IP .254 lives on whichever unit is active", group="Baseline", policy="HA", chain_fixed=[["Security", "LAN gateway: VRRP virtual IP owned by the active unit"]]),
    T("H03", "sfo-client-01", "https://ip.zscaler.com/", "", "egress", "ZIA", "ZIA Default allow", "Internet goes through ZIA (DTLS tunnels on the WAN circuits)", group="Baseline", chain_fixed=_ZIA_CHAIN),
    T("H04", "sfo-client-01", "http://example.com/", "", "url", "ALLOW", "ZIA Default allow", "A web page loads through ZIA", group="Baseline", chain_fixed=_ZIA_CHAIN),
    T("H05", "sfo-client-01", "dc1-web.vbztbranch.us", "", "zpa", "ALLOW", "ZPA SFO to DC1 apps", "Private app in DC1 by name over ZPA (location to location)", group="Baseline", chain_fixed=_ZPA_CHAIN),
    T("H06", "sfo-client-02", "https://ip.zscaler.com/", "", "egress", "ZIA", "ZIA Default allow", "Second client: internet through ZIA", group="Baseline", chain_fixed=_ZIA_CHAIN),
]
scenarios.append(dict(id="sfoha", title="Enhanced HA: lose a circuit, keep the branch - SFO", site="SFO", ha=True,
    pitch="SFO runs two ZT 600s as an Enhanced HA pair. Each unit has its own internet circuit (ge6), they share the LAN, and a WAN transit link (ge5) joins them so either unit can use either circuit. Pull the active unit's circuit and it stays active for the LAN: its traffic crosses the WAN transit link and leaves on the other unit's circuit. Clients keep their gateway, their ZIA internet and their ZPA apps.",
    tests=sfo_tests))
for sc in scenarios:
    if sc["id"] == "zpa":
        sc["tests"] += [
            T("Z05", "it-endpoint-stl-01", "dc1-web.vbztbranch.us", "", "pse", "PUBLIC", "ZPA redirection: Preferred PSE unreachable from STL WAN, falls back to public ZPA", "St. Louis uses the public ZPA cloud: almost nothing crosses the DC1 PSE (bytes measured on the PSE)", group="Private Service Edge", wan="192.168.1.13", chain_fixed=_ZPA_CHAIN[:3] + [["ZPA", "Public ZPA cloud (PSE not reachable from STL)"]]),
            T("Z06", "dal-web01", "dc1-web.vbztbranch.us", "", "pse", "PSE", "ZPA redirection: ZTB-Branches-Prefer-DC1-PSE", "Dallas traffic rides the Private Service Edge in DC1 (bytes measured on the PSE)", group="Private Service Edge", wan="192.168.1.61", chain_fixed=_ZPA_CHAIN[:3] + [["ZPA", "Redirection: Preferred PSE DC1-Lab-PSE"]]),
        ]

# ---------------------------------------------------------------- NAC: trusted MAC authentication (STL OT cell)
_NAC = "NAC-UNTRUSTED-MAC-DROP"
nac_tests = [
    T("M01", "l1-hmi-01", "l1-plc-01", 502, "nac", "ALLOW", "PLANT-HMI1-PLC1 (MAC trusted, NAC rule skipped)", "Known HMI (MAC on the trusted list) still polls its PLC on Modbus 502", group="Trusted MAC", nac_rule=_NAC),
    T("M02", "ot-rogue-01", "l1-plc-01", 502, "nac", "NAC DROP", _NAC, "Unknown device on the same OT VLAN tries Modbus to the PLC: dropped because its MAC is not trusted", group="Untrusted MAC", nac_rule=_NAC),
    T("M03", "ot-rogue-01", "stl-scada-01", 4840, "nac", "NAC DROP", _NAC, "Unknown device tries OPC UA on the SCADA server: dropped", group="Untrusted MAC", nac_rule=_NAC),
    T("M04", "ot-rogue-01", "8.8.8.8", "", "nac", "NAC DROP", _NAC, "Unknown device tries the internet: dropped before any other rule", group="Untrusted MAC", nac_rule=_NAC),
]
scenarios.append(dict(id="nac", title="NAC: only trusted MACs on the plant floor - St. Louis", site="STL01",
    pitch="ZTB keeps a Trusted MAC list (Security > Trusted MAC Authentication, imported from the asset inventory CSV). One rule at the top of the St. Louis policy, NAC-UNTRUSTED-MAC-DROP, drops anything in the OT Zone whose MAC is NOT on that list. Plug in an unknown laptop and it gets an address but cannot talk to a PLC, SCADA or the internet; every known device carries on. Each drop is counted on the rule.",
    tests=nac_tests))

# ---------------------------------------------------------------- kill switch: which rule decides each flow at each level
KS_RULES = {
    "STL01": {"yellow": {"admin": "KS-YELLOW-BLOCK-REMOTE-ADMIN"},
              "orange": {"admin": "KS-ORANGE-BLOCK-REMOTE-ADMIN", "it": "KS-ORANGE-ISOLATE-IT-FROM-OT"},
              "red": {"all": "KS-RED-PLANT-LOCKDOWN"}},
    "DAL": {"yellow": {"admin": ["DAL-PLANT-KS-YELLOW-REMOTE-ADMIN", "DAL-KS-YELLOW-BLOCK-REMOTE-ADMIN"]},
            "orange": {"admin": "DAL-PLANT-KS-ORANGE-REMOTE-ADMIN", "it": "DAL-PLANT-KS-ORANGE-ISOLATE-IT"},
            "red": {"all": ["DAL-PLANT-KS-RED-LOCKDOWN", "DAL-KS-RED-LOCKDOWN"]}},
}
_byid = {t["id"]: t for sc in scenarios for t in sc["tests"]}
for _site, _v in killswitch["sites"].items():
    for _tid in _v["tests"]:
        _t = _byid[_tid]
        kr = {"green": [_t["rule"]]}
        for _lvl in ("yellow", "orange", "red"):
            exp = _t.get("ks", {}).get(_lvl, _t["expect"])
            R = KS_RULES[_site][_lvl]
            if exp == _t["expect"]:
                kr[_lvl] = [_t["rule"]]                       # unchanged at this level: the normal rule still decides
            elif "all" in R:
                kr[_lvl] = R["all"] if isinstance(R["all"], list) else [R["all"]]
            else:
                key = "admin" if str(_t.get("port")) in ("22", "3389", "445") else "it"
                v = R.get(key) or R.get("admin")
                kr[_lvl] = v if isinstance(v, list) else [v]
        _t["ks_rule"] = kr

import copy
_ALL = {t["id"]: t for sc in scenarios for t in sc["tests"]}
SURVIVE = [  # (new id, source test, expect during the cut, group, story)
    ("C01", "T01", "ALLOW", "Local east-west keeps working", "Line 1 HMI still writes to its PLC (Modbus 502) with no internet"),
    ("C02", "T03", "ALLOW", "Local east-west keeps working", "Line 2 HMI to its PLC, no internet"),
    ("C03", "T07", "ALLOW", "Local east-west keeps working", "PLC to PLC inside the /28 cell, no internet"),
    ("C04", "T16", "ALLOW", "Local east-west keeps working", "IT user still reads the historian (443), no internet"),
    ("C05", "T19", "ALLOW", "Local east-west keeps working", "IT user still prints to the plant printer (9100), no internet"),
    ("C06", "T02", "BLOCK", "Policy still enforced", "Line 1 HMI still cannot reach the Line 2 PLC: the appliance keeps enforcing with no cloud"),
    ("C07", "T18", "BLOCK", "Policy still enforced", "IT user still cannot touch a PLC"),
    ("C08", "T20", "BLOCK", "Policy still enforced", "IT user still cannot reach the camera"),
    ("C09", "R01", "ALLOW", "Private circuit to the DC", "Legacy VLAN 80 still reaches the DC app over the routed tunnel. In this lab the RT hub sits on the same LAN, so this stands in for a branch with an MPLS or private circuit; over a pure internet circuit this flow would stop too"),
    ("C10", "I13", "BLOCK", "Cloud paths stop (expected)", "Internet through ZIA stops while the circuit is down"),
    ("C11", "Z02", "BLOCK", "Cloud paths stop (expected)", "Private app through ZPA stops while the circuit is down"),
    ("C12", "G01", "BLOCK", "Cloud paths stop (expected)", "Guest direct internet stops while the circuit is down"),
]
for sc in scenarios:
    if sc["id"] == "survive":
        for nid, src, exp, grp, story in SURVIVE:
            t = copy.deepcopy(_ALL[src])
            t.update(id=nid, expect=exp, group=grp, story=story, cut=True, base=src)
            sc["tests"].append(t)
        sc["recover"] = ["I13", "Z02", "G01"]


def path_for(t):
    """Which way the flow leaves (or doesn't leave) the branch: Local, Routed tunnel, ZPA, ZIA, Direct, WAN."""
    k, frm = t["kind"], t["from"]
    if frm == "outside":
        return "ZPA" if k == "ba" else "WAN"
    if k in ("lease", "dns"):
        return "Local"
    fwd = " ".join(s[1] for s in t.get("chain", []) if s[0] == "Forwarding").lower()
    steps = [s[0] for s in t.get("chain", [])]
    if "ZPA" in steps or k in ("zpa", "pse"):
        return "ZPA"
    if "ZIA" in steps:
        return "ZIA"
    if "breakout" in fwd or t["expect"] == "DIRECT":
        return "Direct"
    if ("tunnel" in fwd and "never enters" not in fwd) or "hub" in fwd or k == "seenas":
        return "Routed tunnel"
    return "Local"


for sc in scenarios:
    for t in sc["tests"]:
        if "chain" not in t:
            t["chain"] = t.pop("chain_fixed", None) or chain_for(t)
        t["via"] = path_for(t)

# ---------------------------------------------------------------- MAC spoof (run only by POST /api/spoof: it swaps MACs first)
_SP = "Spoofed MAC: the attacker unplugs the Line 2 HMI and clones its MAC"
spoof_tests = [
    T("X01", "ot-rogue-01", "l2-plc-01", 502, "tcp", "ALLOW", "PLANT-HMI2-PLC2",
      "Blast radius: the clone gets only what the real HMI had - Modbus to its own Line 2 PLC", group=_SP, spoof=True),
    T("X02", "ot-rogue-01", "l1-plc-01", 502, "tcp", "BLOCK", "PLANT-OT-EW-DROP",
      "The clone cannot touch the Line 1 PLCs", group=_SP, spoof=True),
    T("X03", "ot-rogue-01", "stl-scada-01", 4840, "tcp", "BLOCK", "PLANT-OT-EW-DROP",
      "The clone cannot reach SCADA", group=_SP, spoof=True),
    T("X04", "ot-rogue-01", "8.8.8.8", "", "ping", "BLOCK", "PLANT-OT-NO-INET",
      "The clone cannot reach the internet (no C2 path out)", group=_SP, spoof=True),
]
for t in spoof_tests:
    t["chain"] = chain_for(t)
    t["via"] = path_for(t)

# ---------------------------------------------------------------- story mode: the four objectives (Zscaler OT deck, slide 19)
objectives = [
    dict(id="o1", n=1, title="Reduce lateral movement", short="Lateral movement",
         before="One infected laptop or rogue device reaches every PLC on a flat plant network.",
         after="Every device is its own /32 (or a /28 cell). Only need-based flows pass; unknown MACs are dropped; one click locks the plant down.",
         hero=["T01", "T02", "T18", "M02"], frameworks=["IEC 62443-3-3 SR 5.1 network segmentation", "NIST CSF 2.0 PR.IR-01"],
         metric="blocked", spoof=True, go="scen:stl"),
    dict(id="o2", n=2, title="Secure 3rd-party and server access", short="3rd-party access",
         before="Vendors share a VPN account into the plant; the VPN login page sits on the internet.",
         after="Vendors sign in through Zscaler and get a recorded session to Line 1 only. Nothing at the plant listens on the internet.",
         hero=["O09", "O04", "B06", "B07"], frameworks=["IEC 62443-3-3 SR 1.13 access via untrusted networks", "NIST CSF 2.0 PR.AA-05"],
         metric="ports", go="scen:dark"),
    dict(id="o3", n=3, title="Secure user traffic from factories", short="User traffic",
         before="Plant users and guests share the same flat network and the same internet breakout.",
         after="Users reach apps by name over ZPA and the internet through ZIA; shadow AI is blocked; guests get the internet and nothing else.",
         hero=["Z02", "I05", "I07", "G06"], frameworks=["NIST CSF 2.0 PR.AA-05", "NIST CSF 2.0 DE.CM-01"],
         metric="passed", go="scen:inet"),
    dict(id="o4", n=4, title="Secure OT traffic in and out of the factory", short="OT in/out",
         before="Cameras, printers and PLCs can talk to anything on the internet without anyone knowing.",
         after="Each device type reaches only its vendor cloud. PLCs have no internet at all. Sanctioned countries are blocked.",
         hero=["I03", "I04", "I09", "I10"], frameworks=["IEC 62443-3-3 SR 5.2 zone boundary protection", "NIST CSF 2.0 PR.IR-01"],
         metric="passed", go="scen:inet"),
]
# kill chain (deck slide 18): a stage is crossed out when all of its proof tests pass live
killchain = [
    dict(id="recon", label="Reconnaissance", zone="IT", how="Hide apps, broker connections: the plant WAN shows nothing", tests=["O04", "O05"]),
    dict(id="access", label="Initial access", zone="IT", how="No VPN to exploit; vendors via PRA; inline web security", tests=["O09", "I07"]),
    dict(id="c2", label="Establish C2 / persistence", zone="IT", how="Devices reach only their vendor cloud; no path out for PLCs", tests=["I04", "I09"]),
    dict(id="lateral", label="Lateral movement", zone="IT", how="Device segmentation: IT cannot reach OT, lines cannot reach each other", tests=["T18", "T02"]),
    dict(id="otrecon", label="OT reconnaissance", zone="OT", how="Unknown devices are dropped; same-VLAN peers stay isolated", tests=["M03", "T06"]),
    dict(id="impact", label="OT impact", zone="OT", how="No arbitrary writes to PLCs; a decoy touch trips the kill switch", tests=["M02", "T04"]),
]

cfg = dict(title="Zero Trust Branch - live lab demo", nodes=nodes, hosts=H, scenarios=scenarios,
           dhcp=dict(hosts=dhcp_hosts), killswitch=killswitch)
cfg["spoof"] = dict(tests=spoof_tests, hmi="l2-hmi-01", hmi_mac="BC:24:11:5A:3C:7A")
cfg["objectives"] = objectives
cfg["killchain"] = killchain
cfg["policies"] = json.load(open(os.path.join(HERE, "policies.json")))
json.dump(cfg, open(os.path.join(HERE, "scenarios.json"), "w"), indent=1)
print(sum(len(sc["tests"]) for sc in scenarios), "tests")

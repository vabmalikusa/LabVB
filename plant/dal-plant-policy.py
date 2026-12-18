#!/usr/bin/env python3
"""Build the ZTB import file for the Dallas plant (ZTB-US-DAL) rules.

Mirrors the STL01 PLANT-* design: kill-switch tiers first, tag-based allows,
then scoped drops. Device groups match asset tags, so a PLC keeps its policy
when it moves from a DHCP /32 into the /28 micro-subnet.
Output: dal-plant-import.json (use site Security Policy -> Import -> Import and Merge).
"""
import json

SITE_ID = "2a6d25c1-1afb-45e7-86b5-ab6ea3fcd4e1"
SITE_NAME = "ZTB-US-DAL-Dallas02"
SITE_DISPLAY = "ZTB-US-DAL"


def net(name, prefixes):
    return {"name": name, "display_name": name, "type": "network", "owner": "user",
            "autonomous": False, "is_recommended": False, "hidden": False,
            "members_count": len(prefixes),
            "member_attributes": {"ip_prefix": prefixes, "ip_prefix_local": prefixes},
            "membership_info": None, "members": prefixes, "member_groups": "",
            "parent_groups": "", "has_groups": "", "policy_count": 0, "permissions": "full"}


def tag(name, value):
    return {"name": name, "display_name": name, "type": "device", "owner": "user",
            "autonomous": True, "is_recommended": False, "hidden": False, "members_count": 1,
            "member_attributes": {"ip_prefix": [], "device_attribute": ["Tags"],
                                  "attribute_value": [value], "operator": [""]},
            "membership_info": None, "members": [value], "member_groups": "",
            "parent_groups": "", "has_groups": "", "policy_count": 0, "permissions": "full"}


def port(name, ports):
    return {"name": name, "display_name": name, "type": "l4port", "owner": "user",
            "autonomous": False, "is_recommended": False, "hidden": False,
            "members_count": len(ports), "member_attributes": {"port_group": ports},
            "membership_info": None, "members": ports, "member_groups": "",
            "parent_groups": "", "has_groups": "", "policy_count": 0, "permissions": "full"}


GROUPS = [
    net("NET-DAL-ALL", ["10.20.0.0/16"]),
    net("NET-DAL-OT", ["10.20.30.0/24", "10.20.50.0/24"]),
    net("NET-DAL-IT", ["10.20.20.0/24"]),
    net("NET-DAL-IOT", ["10.20.60.0/24"]),
    net("NET-DAL-DNS", ["10.0.100.100/32"]),
    tag("GRP-DAL-PLC-LINE1", "dal-plc-line1"),
    tag("GRP-DAL-HMI-LINE1", "dal-hmi-line1"),
    tag("GRP-DAL-SCADA", "dal-scada"),
    tag("GRP-DAL-ENGWS", "dal-engws"),
    tag("GRP-DAL-CAMERA", "dal-camera"),
    port("SVC-MODBUS", ["tcp:502"]),
    port("SVC-OPCUA", ["tcp:4840"]),
    port("SVC-REMOTE-ADMIN", ["tcp:22", "tcp:3389", "tcp:445"]),
    port("PORT-HTTPS", ["tcp:443"]),
    port("Port-ssh", ["tcp:22"]),
    port("PORT-DNS", ["tcp:53", "udp:53"]),
]

PRIV = "System-Private-Subnets-Group"

# name, src, dst, port, action, kill-switch level, negate dst, description
RULES = [
    ("DAL-PLANT-KS-YELLOW-REMOTE-ADMIN", "NET-DAL-ALL", "NET-DAL-OT", "SVC-REMOTE-ADMIN", "drop", "yellow", False,
     "KS yellow: no remote admin into the plant"),
    ("DAL-PLANT-KS-ORANGE-REMOTE-ADMIN", "NET-DAL-ALL", "NET-DAL-OT", "SVC-REMOTE-ADMIN", "drop", "orange", False,
     "KS orange: levels are not cumulative, so repeat the remote-admin block"),
    ("DAL-PLANT-KS-ORANGE-ISOLATE-IT", "NET-DAL-IT", "NET-DAL-OT", "", "drop", "orange", False,
     "KS orange: cut IT off from OT"),
    ("DAL-PLANT-KS-RED-LOCKDOWN", "NET-DAL-ALL", "NET-DAL-ALL", "", "drop", "red", False,
     "KS red: everything east-west through the ZTB stops"),
    ("DAL-PLANT-DNS", "NET-DAL-ALL", "NET-DAL-DNS", "PORT-DNS", "accept", "green", False,
     "Plant hosts resolve names via the DC1 DNS server"),
    ("DAL-PLANT-HMI1-PLC1", "GRP-DAL-HMI-LINE1", "GRP-DAL-PLC-LINE1", "SVC-MODBUS", "accept", "green", False,
     "Line 1 HMI reads its PLCs (Modbus)"),
    ("DAL-PLANT-SCADA-PLC", "GRP-DAL-SCADA", "GRP-DAL-PLC-LINE1", "SVC-MODBUS", "accept", "green", False,
     "SCADA (L3) polls PLCs"),
    ("DAL-PLANT-EWS-PLC-MODBUS", "GRP-DAL-ENGWS", "GRP-DAL-PLC-LINE1", "SVC-MODBUS", "accept", "green", False,
     "Engineering workstation reads PLCs"),
    ("DAL-PLANT-EWS-OT-SSH", "GRP-DAL-ENGWS", "NET-DAL-OT", "Port-ssh", "accept", "green", False,
     "Engineering workstation programs PLCs/HMI over SSH"),
    ("DAL-PLANT-IT-SCADA-OPCUA", "NET-DAL-IT", "GRP-DAL-SCADA", "SVC-OPCUA", "accept", "green", False,
     "The one IT to OT flow: dashboards read SCADA over OPC UA"),
    ("DAL-PLANT-CAM-CLOUD", "GRP-DAL-CAMERA", PRIV, "PORT-HTTPS", "accept", "green", True,
     "Camera reaches its vendor cloud only"),
    ("DAL-PLANT-OT-NO-INET", "NET-DAL-OT", PRIV, "", "drop", "green", True, "OT has no internet"),
    ("DAL-PLANT-IOT-NO-INET", "NET-DAL-IOT", PRIV, "", "drop", "green", True, "IoT has no other internet"),
    ("DAL-PLANT-OT-EW-DROP", "NET-DAL-OT", "NET-DAL-OT", "", "drop", "green", False, "OT east-west default drop"),
    ("DAL-PLANT-IT-TO-OT-DROP", "NET-DAL-IT", "NET-DAL-OT", "", "drop", "green", False, "IT cannot reach OT"),
    ("DAL-PLANT-OT-TO-IT-DROP", "NET-DAL-OT", "NET-DAL-IT", "", "drop", "green", False, "OT cannot reach IT"),
    ("DAL-PLANT-IT-TO-IOT-DROP", "NET-DAL-IT", "NET-DAL-IOT", "", "drop", "green", False, "IT cannot browse IoT"),
    ("DAL-PLANT-IOT-TO-PRIV-DROP", "NET-DAL-IOT", PRIV, "", "drop", "green", False, "IoT reaches nothing internal"),
]


def policy(i, r):
    name, src, dst, prt, act, rks, neg, desc = r
    rule = {"sequence_number": 1, "site_id": SITE_ID, "src_group_negate": False, "dst_group_negate": neg,
            "src_port_group_id": 0, "dst_port_group_negate": False, "action": act, "log": True,
            "src_zone_group_id": 0, "dst_zone_group_id": 0, "src_zone_negate": False, "dst_zone_negate": False,
            "dst_app_segment_id": None, "action_params": None, "module_rule_id": None,
            "src_group_name": src, "dst_group_name": dst, "dst_app_segment_name": "", "ts_group_name": "",
            "dst_port_group_name": prt, "src_zone_group_name": "", "dst_zone_group_name": "",
            "src_zone_type": "", "dst_zone_type": ""}
    return {"is_module": False, "name": name, "sequence_number": i, "action": act,
            "policy": {"name": name, "policy_description": desc, "type": "user", "rks": rks,
                       "is_shadow_policy": False, "disable_log_throttling": False, "disable_logging": False,
                       "template_id": None, "is_recommended": False, "site_name": SITE_NAME,
                       "site_display_name": SITE_DISPLAY, "is_module": False},
            "policy_rules": [rule]}


doc = {"policies": [policy(i + 1, r) for i, r in enumerate(RULES)], "groups": GROUPS}
with open("dal-plant-import.json", "w") as fh:
    json.dump(doc, fh, indent=1)
print(len(RULES), "rules,", len(GROUPS), "groups")

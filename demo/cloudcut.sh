#!/bin/bash
# cloudcut.sh on|off|status|probe  - simulate "St. Louis loses the internet" at the pve bridge.
# Drops every frame the STL01 appliance WAN (VM 100 net4 = tap100i4) sends to anything
# outside the home LAN 192.168.1.0/24, so ZIA, ZPA and the ZTB cloud control plane are unreachable.
# A systemd timer always removes the block after 180 s, even if nothing calls "off".
TAP=${CUT_TAP:-tap100i4}
R4="-i $TAP -p IPv4 --ip-dst ! 192.168.1.0/24 -j DROP"
R6="-i $TAP -p IPv6 -j DROP"
case "$1" in
  on)
    ebtables -L FORWARD | grep -q "$TAP" || { ebtables -I FORWARD $R4; ebtables -I FORWARD $R6; }
    systemctl stop ztbcut-restore.timer 2>/dev/null
    systemd-run --quiet --on-active=180 --unit=ztbcut-restore /bin/bash "$0" off
    echo "cut ON (auto-restore in 180 s)";;
  off)
    while ebtables -D FORWARD $R4 2>/dev/null; do :; done
    while ebtables -D FORWARD $R6 2>/dev/null; do :; done
    systemctl stop ztbcut-restore.timer 2>/dev/null
    echo "cut OFF";;
  status)
    ebtables -L FORWARD | grep -q "$TAP" && echo on || echo off;;
  probe)
    "$0" on; sleep ${2:-30}
    for t in T01 T03 T07 T16 T19 T02 T18 T20 R01 I13 Z02 G01; do
      curl -s -m 40 "http://127.0.0.1:8088/api/test?id=$t" | python3 -c 'import json,sys;r=json.load(sys.stdin);print(r.get("id"),r.get("expect"),"->",r.get("got"),"|",str(r.get("detail",""))[:70])'
    done
    "$0" off;;
esac

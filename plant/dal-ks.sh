#!/usr/bin/env bash
# dal-ks.sh - walk ZTB-US-DAL through the Ransomware Kill Switch levels and run plant flows at each.
# Run on pve. Uses /root/ks/kscall.sh (guard token read from CT 117, never printed) and
# /root/dalplant/labcheck.sh on dal-ztb-pve.  Ends on green.
#
# Expected (levels are not cumulative):
#   green  : all ALLOW
#   yellow : P08 (EWS SSH into OT) BLOCK            - DAL-PLANT-KS-YELLOW-REMOTE-ADMIN
#   orange : P08 + P13 (IT -> SCADA) BLOCK          - KS-ORANGE-REMOTE-ADMIN + ISOLATE-IT
#   red    : everything BLOCK except P05 (PLC<->PLC inside the /28 is L2, never reaches the ZTB)
set -u
SITE=${SITE:-DAL}
TESTS="P01 P05 P06 P08 P10 P13"
SETTLE=${SETTLE:-75}
for lvl in yellow orange red green; do
  echo "=== $(date +%T) set $SITE -> $lvl"
  /root/ks/kscall.sh reset "{\"site\":\"$SITE\",\"level\":\"$lvl\"}"
  sleep "$SETTLE"
  ssh -o BatchMode=yes root@192.168.1.45 "cd /root/dalplant && BASELINE=1 ./labcheck.sh $TESTS 2>&1 | grep -E '^P[0-9]'" < /dev/null \
    | awk -v l="$lvl" '{printf "%-7s %-4s %-16s -> %-16s %-5s got %s\n", l, $1, $2, $3, $4, $6}'
done
/root/ks/kscall.sh status | head -c 600; echo

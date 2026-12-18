#!/bin/bash
# Dallas role-based east-west demo tests (run on pve; executes on dal-ztb-pve 192.168.1.45)
T=(
"311 10.20.20.100 80 ALLOW iot->web telemetry (DAL-IOT-TO-WEB-TELEMETRY)"
"301 10.20.20.109 8080 ALLOW web->iot device API (DAL-WEB-POLL-IOT)"
"107 10.20.20.100 22 ALLOW jump->web ssh (DAL-JUMP-SSH)"
"107 10.20.20.108 22 ALLOW jump->iot ssh (DAL-JUMP-SSH)"
"311 10.20.20.110 8080 ALLOW iot trusted pair .108->.110 (Lab-Trusted)"
"314 10.20.20.111 8080 BLOCK iot->iot lateral (Lab-EW-Block)"
"301 10.20.20.102 22 BLOCK web->web ssh (DAL-DENY-ALL-EW)"
"301 10.20.20.102 80 BLOCK web->web http (DAL-DENY-ALL-EW)"
"311 10.20.20.100 22 BLOCK iot->web ssh (DAL-DENY-ALL-EW)"
"107 10.20.20.100 80 BLOCK jump->web http (DAL-DENY-ALL-EW)"
)
pass=0; n=0
for t in "${T[@]}"; do set -- $t; ct=$1; ip=$2; p=$3; exp=$4; shift 4
 r=$(ssh -o BatchMode=yes root@192.168.1.45 "pct exec $ct -- timeout 3 bash -c 'echo > /dev/tcp/$ip/$p' 2>/dev/null && echo ALLOW || echo BLOCK")
 n=$((n+1)); [ "$r" = "$exp" ] && { s=PASS; pass=$((pass+1)); } || s=FAIL
 printf "%-4s CT%-4s -> %-13s :%-5s exp %-5s got %-5s %s\n" $s $ct $ip $p $exp $r "$*"
done; echo "$(date +%H:%M) Dallas role tests: $pass/$n PASS"

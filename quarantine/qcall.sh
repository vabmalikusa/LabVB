#!/bin/bash
# usage: qcall.sh quarantine|release|enforce|monitor|status '{json}'  -> quarantine guard on 192.168.1.236:8091
# Token read from CT 117 on dc1, never printed (same token as the kill-switch guard).
TOK=$(ssh root@192.168.1.20 "pct exec 117 -- grep '^KS_TOKEN=' /opt/ztb-watch/.env" | cut -d= -f2-)
BODY="$2"; [ -z "$BODY" ] && BODY={}
if [ "$1" = status ]; then curl -s -m 30 -H "X-KS-Token: $TOK" http://192.168.1.236:8091/status
elif [ "$1" = rule ]; then curl -s -m 30 -G -H "X-KS-Token: $TOK" --data-urlencode "name=$2" http://192.168.1.236:8091/rule
else curl -s -m 60 -H "X-KS-Token: $TOK" -H 'Content-Type: application/json' -d "$BODY" http://192.168.1.236:8091/$1; fi; echo

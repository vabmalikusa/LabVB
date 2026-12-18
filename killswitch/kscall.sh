#!/bin/bash
# usage: kscall.sh trigger|reset|status '{json}'  (token read from CT 117, never printed)
TOK=$(ssh root@192.168.1.20 "pct exec 117 -- grep '^KS_TOKEN=' /opt/ztb-watch/.env" | cut -d= -f2-)
BODY="$2"; [ -z "$BODY" ] && BODY={}
if [ "$1" = status ]; then curl -s -H "X-KS-Token: $TOK" http://192.168.1.236:8090/status; else curl -s -w ' [HTTP %{http_code}, %{time_total}s]' -H "X-KS-Token: $TOK" -H 'Content-Type: application/json' -d "$BODY" http://192.168.1.236:8090/$1; fi; echo

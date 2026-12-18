#!/bin/bash
# Simulated EDR (CrowdStrike Falcon-style) detection -> quarantine guard.
# usage: edr-sim.sh <site> <ip> [hostname]
# Sends what a Falcon "Detection" webhook would carry, trimmed to what the guard needs.
SITE="$1"; IP="$2"; HOST="${3:-unknown}"
[ -z "$SITE" ] || [ -z "$IP" ] && { echo "usage: $0 <site> <ip> [hostname]"; exit 1; }
NOW=$(date -u +%FT%TZ)
BODY=$(cat <<JSON
{"site":"$SITE","ip":"$IP","host":"$HOST","source":"edr",
 "reason":"Simulated Falcon detection: ransomware behaviour (file encryption + shadow copy delete), severity High",
 "detection":{"vendor":"CrowdStrike (simulated)","product":"Falcon Insight","detect_id":"ldt:sim:$(date +%s)",
  "severity":"High","tactic":"Impact","technique":"T1486 Data Encrypted for Impact",
  "hostname":"$HOST","local_ip":"$IP","timestamp":"$NOW"}}
JSON
)
exec "$(dirname "$0")/qcall.sh" quarantine "$BODY"

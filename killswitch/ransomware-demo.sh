#!/bin/bash
# Simulated ransomware recon: IT endpoint (CT 102) sweeps SMB toward the OT decoy.
# Decoy -> ztb-ks-guard -> ZTB API -> STL01 kill switch RED, nobody touches the console.
SRC=${1:-102}; PORT=${2:-445}
level(){ /root/ks/kscall.sh status | python3 -c 'import json,sys;print(json.load(sys.stdin)["levels"]["STL01"])'; }
echo "STL01 before: $(level)"
T0=$(date +%s.%N)
pct exec $SRC -- nc -z -w3 10.10.60.100 $PORT && echo "$(date +%T) CT $SRC probe reached decoy tcp/$PORT" || echo "probe blocked"
for i in $(seq 40); do L=$(level); [ "$L" = red ] && break; sleep 0.3; done
python3 -c "import time;print('STL01 now: $L  (%.1f s after the probe)' % (time.time()-$T0))"
pct exec 440 -- journalctl -u ot-decoy --no-pager -n 2 -o cat | cut -c1-160

#!/bin/bash
# Run on dc1 (192.168.1.20). Installs the quarantine guard into ZTB Watch's CT 117 next to the kill-switch guard.
# Copies quarantine.py, clones the kill-switch guard's systemd unit (same user, env file, venv) and starts it on :8091.
set -e
CT=117; SRC=${1:-/root/quarantine.py}
pct push $CT "$SRC" /opt/ztb-watch/ztbwatch/quarantine.py
pct exec $CT -- bash -c '
set -e
U=$(grep -l "ztbwatch.killswitch" /etc/systemd/system/*.service | head -1)
[ -n "$U" ] || { echo "kill-switch unit not found"; exit 1; }
sed -e "s/ztbwatch.killswitch/ztbwatch.quarantine/g" -e "s/[Kk]ill-switch guard/quarantine guard/g" -e "s/Description=.*/Description=ZTB device quarantine guard/" "$U" > /etc/systemd/system/ztb-quarantine.service
systemctl daemon-reload
systemctl enable --now ztb-quarantine
sleep 2; systemctl is-active ztb-quarantine; curl -s http://127.0.0.1:8091/health; echo'

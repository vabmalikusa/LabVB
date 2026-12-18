#!/bin/bash
# Run INSIDE CT 117 (ztb-watch). Adds the kill-switch guard next to ZTB Watch.
set -euo pipefail
cd /opt/ztb-watch
install -m 644 /tmp/ks/killswitch.py ztbwatch/killswitch.py
cp -n config.yaml config.yaml.pre-killswitch
grep -q '^killswitch:' config.yaml || cat /tmp/ks/killswitch-config.yaml >> config.yaml
grep -q '^KS_TOKEN=' .env || echo "KS_TOKEN=$(python3 -c 'import secrets;print(secrets.token_hex(24))')" >> .env
chmod 600 .env
python3 -c "import yaml;yaml.safe_load(open('config.yaml'))" && echo "config.yaml parses"
install -m 644 /tmp/ks/ztb-ks-guard.service /etc/systemd/system/ztb-ks-guard.service
systemctl daemon-reload
systemctl enable --now ztb-ks-guard
sleep 3; systemctl --no-pager -l status ztb-ks-guard | sed -n '1,4p;/killswitch/p' | tail -5
curl -s localhost:8090/health; echo

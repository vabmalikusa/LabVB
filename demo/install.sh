#!/bin/bash
# Install / update the ZTB demo console on pve. Run from the unpacked folder.
set -e
mkdir -p /opt/ztb-demo
cp ztbdemo.py index.html scenarios.json /opt/ztb-demo/
cp ztb-demo.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now ztb-demo
systemctl restart ztb-demo
sleep 1; systemctl --no-pager -l status ztb-demo | head -5
echo "Open http://$(hostname -I | awk '{print $1}'):8088/"

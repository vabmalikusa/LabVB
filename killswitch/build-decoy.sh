#!/bin/bash
# Run on pve. Creates CT 440 ot-decoy-01 in STL OT VLAN 60 with a second NIC on vmbr0.
# Root password is random and never shown (console access: pct enter 440).
set -euo pipefail
CT=440; HOST=ot-decoy-01; MAC=BC:24:11:5A:4D:01
TEMPLATE=local:vztmpl/debian-12-standard_12.12-1_amd64.tar.zst
if ! pct status $CT >/dev/null 2>&1; then
  pct create $CT $TEMPLATE --hostname $HOST --memory 192 --swap 128 --cores 1 \
    --rootfs local-lvm:2 --unprivileged 1 --onboot 1 --password "$(openssl rand -base64 24)" \
    --tags "stl;decoy;plant;purdue-l2" --description "STL OT decoy: any touch trips the ransomware kill switch (ztb-ks-guard on CT 117)" \
    --net0 "name=eth0,bridge=stl_switch,tag=60,hwaddr=$MAC,ip=dhcp,firewall=0" \
    --net1 "name=eth1,bridge=vmbr0,ip=dhcp,firewall=0"
fi
pct status $CT | grep -q running || pct start $CT
for i in $(seq 45); do pct exec $CT -- ip -4 -o addr show eth1 | grep -q inet && break; sleep 2; done
# packages via the lab LAN (OT has no internet by design)
pct exec $CT -- sh -c 'for r in $(ip -4 route show default | grep -v "dev eth1" | awk "{print \$3}"); do ip route del default via $r; done; true'
pct exec $CT -- bash -c 'export DEBIAN_FRONTEND=noninteractive; command -v python3 >/dev/null || { apt-get update -qq && apt-get install -y -qq python3 curl >/dev/null; }'
pct push $CT /root/ks/ot-decoy.py /usr/local/bin/ot-decoy.py --perms 755
pct push $CT /root/ks/decoy-routes.sh /usr/local/sbin/decoy-routes.sh --perms 755
pct push $CT /root/ks/decoy-routes.service /etc/systemd/system/decoy-routes.service
pct push $CT /root/ks/ot-decoy.service /etc/systemd/system/ot-decoy.service
# token straight from CT 117's .env to the decoy, never printed
TOK=$(ssh root@192.168.1.20 "pct exec 117 -- grep '^KS_TOKEN=' /opt/ztb-watch/.env" | cut -d= -f2-)
umask 077; printf 'KS_GUARD_URL=http://192.168.1.236:8090/trigger\nKS_TOKEN=%s\nKS_SITE=STL01\nDECOY_PORTS=22,23,80,445,502,3389,44818\nDECOY_IGNORE=\nDECOY_REPEAT_SECONDS=30\n' "$TOK" > /root/ks/.decoy.env
pct push $CT /root/ks/.decoy.env /etc/ot-decoy.env --perms 600; shred -u /root/ks/.decoy.env; unset TOK
pct exec $CT -- systemctl daemon-reload
# the template's sshd holds tcp/22, which the decoy needs; manage the decoy with pct enter
pct exec $CT -- systemctl disable --now ssh.socket ssh.service 2>/dev/null || true
pct exec $CT -- systemctl enable --now decoy-routes ot-decoy
pct exec $CT -- systemctl restart decoy-routes
sleep 2
echo "decoy eth0: $(pct exec $CT -- ip -4 -o addr show eth0 | awk '{print $4}')  eth1: $(pct exec $CT -- ip -4 -o addr show eth1 | awk '{print $4}')"
pct exec $CT -- ip route | sed 's/^/  /'
pct exec $CT -- systemctl is-active ot-decoy

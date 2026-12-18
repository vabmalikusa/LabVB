#!/bin/bash
# build-sfo.sh - clients behind the SFO Enhanced HA pair (run on pve as root).
#
# SFO is two physical ZT 600s (sfo-gw-01 / sfo-gw-02). Their LAN ports (ge2, VLAN 100 = ClientVLAN
# 192.168.10.0/24, VRRP gateway .254) must share one L2 segment. Cable ge2 of BOTH units into any two of
# pve's spare ports nic0..nic3; this script puts all four in one VLAN-aware bridge, vmbrsfo.
# Then it creates two Debian containers on vmbrsfo, VLAN 100, DHCP:
#   CT 451 sfo-client-01, CT 452 sfo-client-02
# Packages are installed through a temporary second NIC on vmbr0 that is removed afterwards, so the
# clients' only path is through the SFO pair.
#
#   ./build-sfo.sh          build (idempotent)
#   ./build-sfo.sh status   show bridge ports, link state and client leases
set -euo pipefail
BR=vmbrsfo
PORTS="nic0 nic1 nic2 nic3"
TPL=/var/lib/vz/template/cache/debian-12-standard_12.12-1_amd64.tar.zst
STORE=$(pct config 102 | sed -n 's/^rootfs: \([^:]*\):.*/\1/p')

status() {
  echo "== $BR ports"; for p in $PORTS; do printf "%-6s %s\n" $p "$(cat /sys/class/net/$p/operstate 2>/dev/null)"; done
  for id in 451 452; do pct status $id >/dev/null 2>&1 || continue
    echo "== CT $id $(pct config $id | sed -n 's/^hostname: //p'): $(pct exec $id -- ip -4 -o addr show dev eth0 2>/dev/null | awk '{print $4}') gw $(pct exec $id -- ip route show default 2>/dev/null | awk '{print $3}')"; done
}
[ "${1:-}" = status ] && { status; exit 0; }

# 1. bridge (spare ports only; nothing else uses them)
if ! grep -q "^auto $BR" /etc/network/interfaces; then
  cp /etc/network/interfaces /etc/network/interfaces.pre-sfo
  cat >> /etc/network/interfaces <<EOF

auto $BR
iface $BR inet manual
	bridge-ports $PORTS
	bridge-stp off
	bridge-fd 0
	bridge-vlan-aware yes
	bridge-vids 2-4094
#SFO LAN: ge2 of sfo-gw-01 and sfo-gw-02 (Enhanced HA), ClientVLAN 100
EOF
  ifreload -a
fi

# 2. clients
mk() { local id=$1 name=$2 tags=$3
  if ! pct status $id >/dev/null 2>&1; then
    pct create $id $TPL --hostname $name --storage $STORE --rootfs $STORE:2 --memory 256 --cores 1 \
      --unprivileged 1 --features nesting=1 --onboot 1 --tags "$tags" \
      --net0 name=eth0,bridge=$BR,tag=100,ip=dhcp \
      --net1 name=eth1,bridge=vmbr0,ip=dhcp
    pct start $id; sleep 8
    pct exec $id -- bash -c 'for i in $(seq 60); do getent hosts deb.debian.org >/dev/null && break; sleep 1; done
      ip route del default dev eth0 2>/dev/null || true
      export DEBIAN_FRONTEND=noninteractive; apt-get -qq update && apt-get -qq install -y curl iputils-ping dnsutils traceroute >/dev/null'
    pct stop $id; pct set $id --delete net1; pct start $id
  fi
}
mk 451 sfo-client-01 "sfo;l4;client;vlan100;enhanced-ha"
mk 452 sfo-client-02 "sfo;l4;pos;vlan100;enhanced-ha"
sleep 6; status

#!/usr/bin/env bash
# dal-dhcpcheck.sh - prove ZTB-US-DAL mixed DHCP (8.3.0): per-VLAN server vs relay,
# /32 device granularity and the /28 micro-subnet. Run on dal-ztb-pve in /root/dalplant.
#
#   ./dal-dhcpcheck.sh           show what every plant host leased
#   RENEW=1 ./dal-dhcpcheck.sh   restart networking in each CT first (fresh DORA)
set -uo pipefail
cd "$(dirname "$(readlink -f "$0")")" || exit 1

# host  vlan  mode (per console)  expected-prefix   (PLC_PREFIX=28 once reserved in the micro-subnet)
EXP=(
"dal-web01      20 relay  32"
"dal-scada-01   30 server 32"
"dal-ews-01     30 server 32"
"dal-l1-hmi-01  50 server 32"
"dal-l1-plc-01  50 server ${PLC_PREFIX:-32}"
"dal-l1-plc-02  50 server ${PLC_PREFIX:-32}"
"dal-iot-cam-01 60 server 32"
)
declare -A CT
while IFS=, read -r ctid host _rest; do [ "$ctid" = ctid ] && continue; CT[$host]=$ctid; done < plant-inventory.csv

pass=0; n=0
printf '%-15s %-4s %-7s %-20s %-16s %-6s %s\n' HOST VLAN MODE LEASE DHCP-SERVER GW RESULT
for e in "${EXP[@]}"; do
  set -- $e; h=$1; vlan=$2; mode=$3; want=$4; ct=${CT[$h]}
  if [ -n "${RENEW:-}" ]; then pct exec "$ct" -- systemctl restart systemd-networkd >/dev/null 2>&1; sleep 6; fi
  addr=$(pct exec "$ct" -- ip -4 -o addr show eth0 | awk '{print $4; exit}')
  gw=$(pct exec "$ct" -- ip route show default | awk '{print $3; exit}')
  srv=$(pct exec "$ct" -- bash -c 'grep -h "^SERVER_ADDRESS=" /run/systemd/netif/leases/* 2>/dev/null | cut -d= -f2 | head -1')
  pfx=${addr#*/}
  # The ZTB rewrites the server identifier to its VLAN interface in BOTH modes, so the
  # client cannot tell relay from server. Proof of mode = console endpoint type
  # (dhcp = ZTB server, dhcprelay = relayed). Here we only check the address plan.
  okm=$([[ $srv == 10.20.$vlan.1 ]] && echo y)
  okp=$([[ $want == any || $pfx == "$want" ]] && echo y)
  n=$((n + 1))
  if [ -n "$okm" ] && [ -n "$okp" ]; then r=PASS; pass=$((pass + 1)); else r="FAIL (want $mode /$want)"; fi
  printf '%-15s %-4s %-7s %-20s %-16s %-6s %s\n' "$h" "$vlan" "$mode" "$addr" "${srv:-?}" "${gw:-?}" "$r"
done
echo "$(date +%H:%M) Dallas DHCP checks: $pass/$n PASS"

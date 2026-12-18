#!/usr/bin/env bash
# build-plant.sh - build the STL01 bottling-plant segmentation lab on Proxmox.
#
# Run on the Proxmox host, from the folder that holds this script, plantsim.py
# and plant-inventory.csv:
#
#   ./build-plant.sh                 build every container in the inventory
#   ./build-plant.sh 311 313         build only these container IDs
#   ./build-plant.sh --services      only (re)push plantsim and reinstall services
#
# Settings (environment variables):
#   TEMPLATE  default local:vztmpl/debian-12-standard_12.12-1_amd64.tar.zst
#   STORAGE   default local-lvm
#   BRIDGE    default stl_switch
#   PASSWORD  root password for new containers (asked once if unset)
#
# Each new container gets the MAC from the inventory, so the ZTB DHCP
# reservations you created beforehand hand it the planned IP. Containers that
# already exist are left alone apart from the plantsim push. Rows marked
# existing=yes (your IT endpoint) only get packages and plantsim services.

set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

INV=plant-inventory.csv
TEMPLATE=${TEMPLATE:-local:vztmpl/debian-12-standard_12.12-1_amd64.tar.zst}
STORAGE=${STORAGE:-local-lvm}
BRIDGE=${BRIDGE:-stl_switch}
PKGS="python3 netcat-openbsd curl openssh-server iputils-ping dnsutils iproute2"

SERVICES_ONLY=0
WANT=()
for arg in "$@"; do
  case "$arg" in
    --services) SERVICES_ONLY=1 ;;
    -h|--help) sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) WANT+=("$arg") ;;
  esac
done

for f in "$INV" plantsim.py; do [ -f "$f" ] || { echo "missing $f in $(pwd)" >&2; exit 1; }; done
command -v pct >/dev/null || { echo "pct not found: run this on the Proxmox host" >&2; exit 1; }

if [ $SERVICES_ONLY -eq 0 ] && [ -z "${PASSWORD:-}" ]; then
  read -rsp "Root password for new containers: " PASSWORD; echo
  [ -n "$PASSWORD" ] || { echo "password needed" >&2; exit 1; }
fi

want() {   # is this CTID selected?
  [ ${#WANT[@]} -eq 0 ] && return 0
  local w; for w in "${WANT[@]}"; do [ "$w" = "$1" ] && return 0; done; return 1
}

wait_ip() {   # wait up to 90 s for an IPv4 lease on eth0
  local ct=$1 ip
  for _ in $(seq 1 45); do
    ip=$(pct exec "$ct" -- ip -4 -o addr show eth0 2>/dev/null | awk '{print $4; exit}')
    [ -n "$ip" ] && { echo "$ip"; return 0; }
    sleep 2
  done
  return 1
}

ok=0; failed=()
while IFS=, read -r -u 3 ctid host vlan ip mac purdue role line tags existing _notes; do
  [ "$ctid" = ctid ] && continue
  [ -z "$ctid" ] && continue
  want "$ctid" || continue
  echo "=== $ctid $host  VLAN $vlan  $role  (planned $ip)"

  if [ $SERVICES_ONLY -eq 0 ] && [ "$existing" != yes ] && ! pct status "$ctid" >/dev/null 2>&1; then
    pct create "$ctid" "$TEMPLATE" --hostname "$host" --memory 256 --swap 256 --cores 1 \
      --rootfs "$STORAGE:2" --unprivileged 1 --onboot 1 --password "$PASSWORD" \
      --description "ZTB plant lab: $role $purdue ${line:+line $line} - $tags" \
      --net0 "name=eth0,bridge=$BRIDGE,tag=$vlan,hwaddr=$mac,ip=dhcp,firewall=0"
  fi
  if ! pct status "$ctid" >/dev/null 2>&1; then
    echo "  container $ctid does not exist - skipped"; failed+=("$ctid"); continue
  fi
  pct status "$ctid" | grep -q running || pct start "$ctid"

  if ! got=$(wait_ip "$ctid"); then
    echo "  no IPv4 lease after 90 s - check the VLAN $vlan DHCP settings"; failed+=("$ctid"); continue
  fi
  if [ "${got%/*}" != "$ip" ]; then
    # record the real lease in the inventory, so plantsim and labcheck use it
    awk -F, -v OFS=, -v c="$ctid" -v n="${got%/*}" '$1==c{$4=n} {print}' "$INV" > "$INV.tmp" && mv "$INV.tmp" "$INV"
    echo "  lease $got (recorded in $INV${ip:+, planned was $ip})"
  else
    echo "  lease $got (matches the plan)"
  fi

  if [ $SERVICES_ONLY -eq 0 ]; then
    echo "  installing packages (needs internet: build before the OT internet-drop rules)"
    if ! pct exec "$ctid" -- bash -c "export DEBIAN_FRONTEND=noninteractive; apt-get update -qq && apt-get install -y -qq $PKGS >/dev/null"; then
      echo "  package install failed"; failed+=("$ctid"); continue
    fi
    pct exec "$ctid" -- systemctl enable --now ssh >/dev/null 2>&1 || true
  fi

  pct exec "$ctid" -- mkdir -p /etc/plantsim
  pct push "$ctid" plantsim.py /usr/local/bin/plantsim.py --perms 755
  pct push "$ctid" "$INV" /etc/plantsim/inventory.csv --perms 644
  if pct exec "$ctid" -- /usr/local/bin/plantsim.py install --host "$host" | sed 's/^/  /'; then
    ok=$((ok + 1))
  else
    failed+=("$ctid")
  fi
done 3< "$INV"

echo
echo "Built or refreshed: $ok   Failed: ${#failed[@]} ${failed[*]:-}"
echo "Next: ./build-plant.sh --services  (pushes the final IPs to every device), then BASELINE=1 ./labcheck.sh"

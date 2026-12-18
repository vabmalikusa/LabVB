#!/usr/bin/env bash
# teardown-plant.sh - remove the plant lab containers (never the existing=yes rows).
#   ./teardown-plant.sh            asks before destroying
#   ./teardown-plant.sh --yes      no question
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
ids=()
while IFS=, read -r -u 3 ctid host _ _ _ _ _ _ _ existing _; do
  [ "$ctid" = ctid ] || [ -z "$ctid" ] || [ "$existing" = yes ] && continue
  pct status "$ctid" >/dev/null 2>&1 && ids+=("$ctid:$host")
done 3< plant-inventory.csv
[ ${#ids[@]} -gt 0 ] || { echo "nothing to remove"; exit 0; }
echo "Will destroy: ${ids[*]}"
if [ "${1:-}" != --yes ]; then read -rp "Type yes to continue: " a; [ "$a" = yes ] || exit 1; fi
for x in "${ids[@]}"; do
  ct=${x%%:*}
  pct stop "$ct" >/dev/null 2>&1 || true
  pct destroy "$ct" --purge && echo "destroyed $x"
done
echo "Also remove on STL01: the DHCP reservations, VLAN 60, the plant tags and groups, and rules 6-21."

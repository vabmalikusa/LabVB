#!/usr/bin/env bash
# labcheck.sh - run the plant lab's flow matrix from the Proxmox host.
#
#   ./labcheck.sh                 run every test in flows.csv
#   ./labcheck.sh T01 T07 T2      run only tests whose ID starts with these
#   BASELINE=1 ./labcheck.sh      "before" run: report what connects, no PASS/FAIL
#
# Every test runs inside the source container (pct exec), so the traffic really
# crosses STL01. Destination hostnames are looked up live in the destination
# container, so a changed IP (micro-subnet, reservation change) needs no edits.
# Every service a test targets is listening, so a BLOCK result means ZTB
# dropped the flow, not that nothing was there.
# Results are saved to results/labcheck-<time>.csv for your evidence pack.

set -uo pipefail
cd "$(dirname "$(readlink -f "$0")")" || exit 1
INV=plant-inventory.csv
FLOWS=flows.csv
mkdir -p results
OUT=results/labcheck-$(date +%Y%m%d-%H%M%S).csv
echo "id,from,to,port,kind,expect,got,result,rule" > "$OUT"

if [ -t 1 ]; then G=$'\e[32m'; R=$'\e[31m'; Y=$'\e[33m'; N=$'\e[0m'; else G=; R=; Y=; N=; fi

declare -A CT PLANNED LIVE
while IFS=, read -r ctid host _vlan ip _rest; do
  [ "$ctid" = ctid ] || [ -z "$ctid" ] && continue
  CT[$host]=$ctid; PLANNED[$host]=$ip
done < "$INV"

ip_of() {   # live IPv4 of an inventory host, else the planned one
  local h=$1 ip
  if [ -z "${LIVE[$h]:-}" ]; then
    ip=$(pct exec "${CT[$h]}" -- ip -4 -o addr show eth0 2>/dev/null | awk '{split($4,a,"/"); print a[1]; exit}')
    LIVE[$h]=${ip:-${PLANNED[$h]}}
  fi
  echo "${LIVE[$h]}"
}

selected() {
  [ $# -eq 1 ] && return 0
  local id=$1 p; shift
  for p in "$@"; do [[ $id == "$p"* ]] && return 0; done; return 1
}

pass=0; fail=0; total=0
printf '%-4s %-19s %-26s %-6s %-7s %-10s %s\n' ID FROM TO PORT EXPECT GOT RESULT
while IFS=, read -r -u 3 id from to port kind expect rule what; do
  [ "$id" = id ] || [ -z "$id" ] && continue
  selected "$id" "$@" || continue
  src=${CT[$from]:-}
  if [ -z "$src" ]; then echo "$id: unknown source $from"; continue; fi

  case "$kind" in
    tcp)
      dst=$to; [ -n "${CT[$to]:-}" ] && dst=$(ip_of "$to")
      if pct exec "$src" -- timeout 8 nc -z -w 4 "$dst" "$port" >/dev/null 2>&1; then got=ALLOW; else got=BLOCK; fi ;;
    icmp)
      dst=$to; [ -n "${CT[$to]:-}" ] && dst=$(ip_of "$to")
      if pct exec "$src" -- ping -c 2 -W 2 "$dst" >/dev/null 2>&1; then got=ALLOW; else got=BLOCK; fi ;;
    https)
      code=$(pct exec "$src" -- curl -s -m 8 -o /dev/null -w '%{http_code}' "$to" 2>/dev/null)
      if [ -n "$code" ] && [ "$code" != 000 ]; then got=ALLOW; else got=BLOCK; fi ;;
    *) echo "$id: unknown kind $kind"; continue ;;
  esac

  total=$((total + 1))
  if [ -n "${BASELINE:-}" ]; then
    result=BASELINE; color=$Y
  elif [ "$got" = "$expect" ]; then
    result=PASS; color=$G; pass=$((pass + 1))
  else
    result=FAIL; color=$R; fail=$((fail + 1))
  fi
  printf '%-4s %-19s %-26s %-6s %-7s %-10s %s%s%s  %s\n' "$id" "$from" "${to:0:26}" "$port" "$expect" "$got" "$color" "$result" "$N" "${what:0:60}"
  echo "$id,$from,$to,$port,$kind,$expect,$got,$result,$rule" >> "$OUT"
done 3< "$FLOWS"

echo
if [ -n "${BASELINE:-}" ]; then
  echo "Baseline of $total flows saved to $OUT"
else
  echo "PASS $pass  FAIL $fail  of $total   (saved to $OUT)"
  [ $fail -eq 0 ] || echo "For a FAIL, check the rule in the last column and its hit count on STL01 > Security Policy."
fi

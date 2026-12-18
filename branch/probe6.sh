#!/bin/bash
# ZPA app checks from STL IT laptop (CT 102) and discovery of Dallas client CTs
x() { echo "$2" | lxc-attach -n $1 -- bash -s 2>&1; }
S='for h in print hr finance dc1-web; do a=$(getent hosts $h.vbztbranch.us | awk "{print \$1}"); echo "$h -> ${a:-NXDOMAIN}"; done
for u in http://hr.vbztbranch.us/ http://finance.vbztbranch.us/; do c=$(curl -s -m6 -o /tmp/b -w "%{http_code}" $u); echo "$u code=$c body=$(head -c 80 /tmp/b | tr "\n" " ")"; done
c=$(curl -s -m6 -o /tmp/b -w "%{http_code}" http://print.vbztbranch.us:631/); echo "print:631 code=$c body=$(head -c 80 /tmp/b | tr "\n" " ")"'
echo "=== STL CT102"; x 102 "$S"
echo "=== DAL CT list"
ssh -o BatchMode=yes -o ConnectTimeout=5 root@192.168.1.45 'pct list; for c in $(pct list | awk "NR>1{print \$1}"); do echo "$c $(pct config $c | grep -E "^(hostname|net0)" | tr "\n" " ")"; done' 2>&1 | head -30
echo END

#!/bin/bash
# ZPA + ZIA + DLP checks from STL IT laptop (CT 102). Output is one line per check.
S='
r() { printf "%-34s %s\n" "$1" "$2"; }
for h in print hr finance dc1-web; do r "dns $h" "$(getent hosts $h.vbztbranch.us | awk "{print \$1}" | head -1)"; done
for u in http://hr.vbztbranch.us/ http://finance.vbztbranch.us/ http://print.vbztbranch.us:631/; do
  c=$(curl -s -m8 -o /tmp/b -w "%{http_code}" $u); r "zpa $u" "code=$c $(head -c 70 /tmp/b 2>/dev/null | tr "\n" " ")"; rm -f /tmp/b; done
c=$(curl -s -m8 -o /tmp/b -w "%{http_code}" http://example.com/); r "zia control example.com" "code=$c"
for g in http://www.888casino.com/ http://www.pokerstars.com/; do
  c=$(curl -s -m8 -o /tmp/b -w "%{http_code}" $g); z=$(grep -ci "zscaler\|blocked\|gambling" /tmp/b 2>/dev/null); r "zia gambling $g" "code=$c blockpage_hits=${z:-0}"; rm -f /tmp/b; done
D="cards=4111111111111111,5500000000000004,340000000000009,6011000000000004,4012888888888881"
c=$(curl -s -m10 -o /tmp/b -w "%{http_code}" -X POST --data "$D" http://httpbin.org/post); z=$(grep -ci "zscaler\|blocked\|DLP" /tmp/b 2>/dev/null); r "dlp post test cards" "code=$c blockpage_hits=${z:-0} $(head -c 60 /tmp/b | tr "\n" " ")"; rm -f /tmp/b
c=$(curl -s -m10 -o /tmp/b -w "%{http_code}" -X POST --data "hello=world" http://httpbin.org/post); r "dlp control post" "code=$c"; rm -f /tmp/b
'
echo "$S" | lxc-attach -n 102 -- bash -s 2>&1
echo END

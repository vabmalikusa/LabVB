#!/bin/bash
# DLP retest: synthetic Luhn-valid card CSV (not real cards) POSTed over plain HTTP from STL CT102
pct push 102 /root/branch/dlp-sample.csv /tmp/dlp-sample.csv
S='for m in raw file; do
 if [ $m = raw ]; then c=$(curl -s -m12 -o /tmp/b -w "%{http_code}" -X POST -H "Content-Type: text/csv" --data-binary @/tmp/dlp-sample.csv http://httpbin.org/post);
 else c=$(curl -s -m12 -o /tmp/b -w "%{http_code}" -F "upload=@/tmp/dlp-sample.csv;type=text/csv" http://httpbin.org/post); fi
 z=$(grep -ci "zscaler\|blocked\|policy" /tmp/b); echo "dlp $m code=$c blockpage_hits=$z $(head -c 90 /tmp/b | tr "\n" " ")"; rm -f /tmp/b; done'
echo "$S" | lxc-attach -n 102 -- bash -s 2>&1
echo END

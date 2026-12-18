#!/bin/bash
t() { local n=$1 c=$2 node=$3 s=$4; if [ "$node" = dc ]; then r=$(echo "$s" | ssh -o BatchMode=yes root@192.168.1.20 "lxc-attach -n $c -- bash -s" 2>&1); else r=$(echo "$s" | lxc-attach -n $c -- bash -s 2>&1); fi; echo "[$n] $(echo "$r" | tr '\n' ' ' | cut -c1-260)"; }
P='python3 -c "import urllib.request,sys;print(urllib.request.urlopen(sys.argv[1],timeout=5).read().decode()[:200])"'
date
t phone-ip 433 pve "ip -4 -o a show eth0 | awk '{print \$4}'; ip r | head -2"
t cam-nvr 431 pve "timeout 6 bash -c 'echo > /dev/tcp/10.0.110.70/554' && echo OPEN || echo CLOSED"
t phone-cm 433 pve "timeout 6 bash -c 'echo > /dev/tcp/10.0.120.20/5060' && echo OPEN || echo CLOSED"
t print-prn 230 dc "timeout 6 bash -c 'echo > /dev/tcp/10.10.50.102/9100' && echo OPEN || echo CLOSED"
t nvr-seen 231 dc "$P http://127.0.0.1:8080/"
t cm-seen 232 dc "$P http://127.0.0.1:8080/"
t apps-print 233 dc "timeout 5 bash -c 'echo > /dev/tcp/10.0.110.60/631' && echo OPEN || echo CLOSED"
t apps-callmgr 233 dc "timeout 5 bash -c 'echo > /dev/tcp/10.0.120.20/8080' && echo OPEN || echo CLOSED"
t rt80-nvr 101 pve "timeout 5 bash -c 'echo > /dev/tcp/10.0.110.70/554' && echo OPEN || echo CLOSED"
t rt80-cm 101 pve "timeout 5 bash -c 'echo > /dev/tcp/10.0.120.20/5060' && echo OPEN || echo CLOSED"
t cm-phone-route 232 dc "ip r get 10.10.70.100; ping -c1 -W2 10.10.80.100 | tail -1"
echo END

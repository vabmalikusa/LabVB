#!/bin/bash
d() { echo "== $1"; echo "$3" | ssh -o BatchMode=yes root@192.168.1.20 "lxc-attach -n $2 -- bash -s" 2>&1 | tail -4; }
d prn-ping 230 "ping -c2 -W2 10.10.50.102 | tail -2"
d prn-tcp9100 230 "timeout 5 bash -c 'echo > /dev/tcp/10.10.50.102/9100' && echo OPEN || echo CLOSED"
d prn-cam80 230 "timeout 5 bash -c 'echo > /dev/tcp/10.10.50.101/80' && echo OPEN || echo CLOSED"
d prn-rt80-22 230 "timeout 5 bash -c 'echo > /dev/tcp/10.10.80.100/22' && echo OPEN || echo CLOSED"
d nvr-cam80 231 "timeout 5 bash -c 'echo > /dev/tcp/10.10.50.101/80' && echo OPEN || echo CLOSED"
d rt-rt80-22 222 "timeout 5 bash -c 'echo > /dev/tcp/10.10.80.100/22' && echo OPEN || echo CLOSED"
echo "== printer listen"; lxc-attach -n 432 -- bash -c "ss -ltn | grep 9100; journalctl -u plantsim-jetdirect -n 3 --no-pager -o cat"
echo END

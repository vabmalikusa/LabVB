#!/bin/bash
x() { echo "== $1"; echo "$3" | lxc-attach -n $2 -- bash -s 2>&1 | tail -6; }
x phone-log 433 "journalctl -u ztblab-phone --no-pager -n 4 -o cat"
x cam-log 431 "journalctl -u ztblab-campush --no-pager -n 3 -o cat"
x phone-nvr 433 "timeout 5 bash -c 'echo > /dev/tcp/10.0.110.70/554' && echo OPEN || echo CLOSED"
x phone-ping-cm 433 "ping -c2 -W2 10.0.120.20 | tail -2"
x cam-ping-nvr 431 "ping -c2 -W2 10.0.110.70 | tail -2"
x cam-ping-rt 431 "ping -c2 -W2 10.0.110.50 | tail -2"
x it-ping-nvr 102 "ping -c2 -W2 10.0.110.70 | tail -2"
x rt80-ping-prn 101 "ping -c2 -W2 10.10.50.102 | tail -2"
echo END

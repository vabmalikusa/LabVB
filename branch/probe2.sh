#!/bin/bash
d() { echo "== $1"; ssh -o BatchMode=yes root@192.168.1.20 "lxc-attach -n $2 -- bash -c \"$3\"" 2>&1 | head -20; }
d print-routes 230 "ip -4 r; ping -c1 -W2 10.0.110.1 | tail -2; ping -c1 -W2 10.0.100.100 | tail -2; ping -c1 -W2 10.0.110.50 | tail -1"
d rt-routes 222 "ip -4 r; ping -c1 -W2 10.0.100.100 | tail -2; ping -c1 -W2 10.0.110.60 | tail -1; ping -c1 -W2 10.10.80.100 | tail -1"
d apps-routes 233 "ip -4 r; ping -c1 -W2 10.0.100.1 | tail -1; ping -c1 -W2 10.0.110.50 | tail -1; ping -c1 -W2 10.0.120.10 | tail -1"
echo "== bridges"; ssh root@192.168.1.20 "bridge vlan show | grep -E 'veth|tap|dc1core' | head -40; for v in 200 201 220 221 203; do echo vm\$v; qm config \$v | grep -E '^net'; done"
echo "== stl-rt host"; lxc-attach -n 101 -- bash -c "ip -4 -o a show eth0; ping -c1 -W2 10.0.110.50 | tail -1"

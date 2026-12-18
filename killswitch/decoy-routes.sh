#!/bin/sh
# eth0 = OT VLAN 60 behind the ZTB (where attackers come from)
# eth1 = lab LAN, only used to report to the guard
for i in $(seq 30); do GW=$(ip -4 route show default dev eth0 | awk '{print $3; exit}'); [ -n "$GW" ] && break; sleep 2; done
GW=${GW:-10.10.60.1}
ip route replace 10.0.0.0/8 via "$GW" dev eth0 onlink
ip route replace 192.168.1.236/32 dev eth1

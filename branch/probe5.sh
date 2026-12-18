#!/bin/bash
p() { local n=$1 node=$2 ct=$3 dst=$4 port=$5 exp=$6; local s="timeout 5 bash -c 'echo > /dev/tcp/$dst/$port' 2>/dev/null && echo ALLOW || echo BLOCK"; if [ $node = dc ]; then r=$(echo "$s" | ssh -o BatchMode=yes root@192.168.1.20 "lxc-attach -n $ct -- bash -s"); else r=$(echo "$s" | lxc-attach -n $ct -- bash -s); fi; [ "$r" = "$exp" ] && ok=PASS || ok=FAIL; echo "$ok $n got=$r want=$exp"; }
p cam-to-nvr-554        pve 431 10.0.110.70 554  ALLOW
p phone-to-cm-5060      pve 433 10.0.110.80 5060 ALLOW
p printsrv-to-prn-9100  dc  230 10.10.50.102 9100 ALLOW
p appc-net-to-ipp-631   dc  233 10.0.110.60 631  ALLOW
p phone-to-nvr-554      pve 433 10.0.110.70 554  BLOCK
p phone-to-printsrv-631 pve 433 10.0.110.60 631  BLOCK
p cam-to-cm-5060        pve 431 10.0.110.80 5060 BLOCK
p printsrv-to-cam-22    dc  230 10.10.50.101 22  BLOCK
p printsrv-to-rt80-22   dc  230 10.10.80.100 22  BLOCK
p nvr-to-prn-9100       dc  231 10.10.50.102 9100 BLOCK
p it-to-nvr-554         pve 102 10.0.110.70 554  BLOCK
echo END

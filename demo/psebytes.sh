#!/bin/bash
# psebytes.sh <peer-ip>: bytes the DC1 Private Service Edge (192.168.1.200) has exchanged with <peer-ip> on its 443 sockets
[[ "$1" =~ ^[0-9.]+$ ]] || { echo "usage: $0 <ip>"; exit 2; }
ssh -o BatchMode=yes -o ConnectTimeout=5 rocky@192.168.1.200 "sudo ss -tniH state established '( sport = :443 )' dst $1" \
 | grep -oE 'bytes_(received|acked):[0-9]+' | awk -F: '{s+=$2} END{print s+0}'

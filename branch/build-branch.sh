#!/bin/bash
# Build the branch-services simulation. Run on pve (192.168.1.30) as root from the folder holding branchsvc.py.
set -u
DC=root@192.168.1.20
TPL=ubuntu-24.04-standard_24.04-2_amd64.tar.zst
store() { $1 "pvesm status -content rootdir | awk 'NR>1 && \$3==\"active\"{print \$1}' | grep -m1 -E 'local-lvm|local-zfs|^local$' || echo local"; }
onDC() { ssh -o BatchMode=yes $DC "$1"; }
onPVE() { bash -c "$1"; }

unit() { # role arg -> systemd unit text
cat <<EOF
[Unit]
Description=ZTB lab $1
After=network-online.target
[Service]
ExecStart=/usr/bin/python3 /opt/branchsvc.py $1 $2
Restart=always
RestartSec=3
[Install]
WantedBy=multi-user.target
EOF
}

mk() { # where id name bridge vlan ipcfg role arg
  local where=$1 id=$2 name=$3 br=$4 tag=$5 ip=$6 role=$7 arg=${8:-}
  local run=onPVE; [ "$where" = dc ] && run=onDC
  local st; st=$(store $run)
  local tagopt=""; [ -n "$tag" ] && tagopt=",tag=$tag"
  if ! $run "pct status $id" >/dev/null 2>&1; then
    $run "pct create $id local:vztmpl/$TPL --hostname $name --cores 1 --memory 256 --swap 0 --rootfs $st:4 \
      --net0 name=eth0,bridge=$br,firewall=0,$ip$tagopt --nameserver 10.0.100.100 --searchdomain vbztbranch.us \
      --unprivileged 1 --features nesting=1 --onboot 1 --tags ztb-lab,branch-sim --start 1" || { echo "create $id failed"; return; }
    sleep 6
  fi
  push $where $id $role "$arg"
}

push() { # where id role arg : install simulator + unit
  local where=$1 id=$2 role=$3 arg=$4 svc="ztblab-$3"
  local B64U; B64U=$(unit "$role" "$arg" | base64 -w0)
  local B64P; B64P=$(base64 -w0 branchsvc.py)
  local inner="echo $B64P | base64 -d > /opt/branchsvc.py && echo $B64U | base64 -d > /etc/systemd/system/$svc.service && systemctl daemon-reload && systemctl enable --now $svc && systemctl restart $svc && sleep 1 && systemctl is-active $svc"
  if [ "$where" = dc ]; then
    echo "$inner" | ssh -o BatchMode=yes $DC "lxc-attach -n $id -- bash -s"
  else
    echo "$inner" | lxc-attach -n $id -- bash -s
  fi
  echo "== $where $id $role done"
}

# ---- DC1 services
mk dc 230 dc1-print    dc1coresw1 110 "ip=10.0.110.60/24,gw=10.0.110.1"  printsrv
mk dc 231 dc1-nvr      dc1coresw1 110 "ip=10.0.110.70/24,gw=10.0.110.1"  nvr
mk dc 232 dc1-callmgr  dc1coresw1 110 "ip=10.0.110.80/24,gw=10.0.110.1"  callmgr   # moved from VLAN 120: core had no route to 10.10.70.0/24
mk dc 233 dc1-apps     dc1coresw1 ""  "ip=10.0.100.110/24,gw=10.0.100.1" apps
# ---- STL branch devices
mk pve 433 stl-phone-01 stl_switch 70 "ip=dhcp" phone 10.0.110.80
push pve 431 campush 10.0.110.70
echo ALLDONE

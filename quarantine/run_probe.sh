#!/bin/sh
cd /opt/ztb-watch || exit 1
P=python3; [ -x .venv/bin/python ] && P=.venv/bin/python; [ -x venv/bin/python ] && P=venv/bin/python
$P probe_logs.py

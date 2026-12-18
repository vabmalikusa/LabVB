"""Read-only: one rule by name, as the console reads it."""
import json, sys
from ztbwatch import config
from ztbwatch.api import ZtbClient
cfg, _ = config.load("/opt/ztb-watch/config.yaml")
c = ZtbClient(cfg["ztb"])
for name in ("PLANT-IT-PRINTER",):
    for p in ({}, {"site_id": "4f430130-91fb-42cc-a0d5-a10a43fb36cd"}):
        try:
            r = c.get("/api/v2/group-policies/name/" + name, p)
            print("==", name, p); print(json.dumps(r, default=str)[:3800]); break
        except Exception as e:
            print("==", name, p, "ERR", str(e)[:300])

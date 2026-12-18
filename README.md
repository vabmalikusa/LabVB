# ZTB lab: live Zero Trust Branch demo and security automation

A home lab that runs Zscaler Zero Trust Branch (ZTB) appliances in front of simulated plant, branch and data center networks on Proxmox. The code here drives the lab and the security responses around it. Every result in the demo comes from real traffic between containers.

## What is in this repo

| Folder | What it does | Runs on |
|---|---|---|
| `demo/` | Demo console (`ztbdemo.py`, a Python standard-library HTTP server plus `index.html`). It runs fixed tests between containers (`pct exec`), reads ZTB rule counters and drives the response services below. | Proxmox host `pve`, port 8088 |
| `killswitch/` | Kill-switch guard (`killswitch.py`). It moves a site between green, yellow, orange and red policy tiers through the ZTB API. `ot-decoy.py` is an OT decoy that calls the guard when touched. | Container 117 (guard, :8090) and container 440 (decoy) |
| `quarantine/` | Quarantine guard (`quarantine.py`). It takes an EDR-style alert, finds the device in ZTB by IP and quarantines only that device. It also flips a logged allow rule to drop and back ("monitor, then enforce"). `edr-sim.sh` sends a simulated EDR detection. | Container 117 (:8091) |
| `plant/` | Builds the St. Louis and Dallas plant containers (PLCs, HMIs, SCADA, cameras) and their traffic simulator (`plantsim.py`). Also holds the policy imports and the check scripts. | Proxmox hosts |
| `branch/`, `sfo/` | Branch services and the SFO Enhanced HA client build. | Proxmox hosts |
| `nac/` | Trusted MAC list used by the NAC rule. | ZTB import |
| `tools/mkpatch.py` | Builds self-checking patches (md5 before and after) used to deploy changes to `pve`. | Workstation |

## Trust boundaries (for security review)

- The demo console listens on the lab LAN without authentication. It is published remotely only through ZPA Browser Access, which requires sign-in. Buttons map to fixed actions in `scenarios.json`: the page can name a test id, a site and level from an allow-list, or a host from the inventory. User input should never reach a shell.
- The console runs commands on Proxmox nodes over SSH (`node_cmd`) and inside containers (`lxc-attach`). Any path from HTTP input to these calls is high impact.
- The kill-switch and quarantine guards accept `POST` requests with a shared token (`X-KS-Token` or `Authorization: Bearer`), compared with `hmac.compare_digest`. The token lives in `/opt/ztb-watch/.env` on container 117, and the helper scripts read it at run time without printing it.
- The guards call the ZTB API with an OAuth client credential held in ZTB Watch's `.env` (not in this repo).
- Safety rules by design: the kill switch latches until a person releases it; quarantine has no automatic release; rule flips refuse system, kill-switch, EDR, NAC and quarantine rules.

## Not in this repo

Credentials and `.env` files, the ZTB Watch monitor itself, AWS Terraform, run logs and lab backups.

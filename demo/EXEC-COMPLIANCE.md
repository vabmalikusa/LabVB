# Executive · Compliance · Value & TCO tabs (demo console), 2026-12-17

Three new tabs in the demo console (http://192.168.1.30:8088). All numbers are live lab data except the TCO inputs, which are editable example values.
The tabs' code is in `demo/exec_views.js`, which is injected into index.html before the "views" section.

## Data sources
| Source | Used for |
|---|---|
| `GET /api/evidence` (new in ztbdemo.py) | Reads `demo-log.jsonl`. For each test: runs, passes, last run, last pass. Also the last 60 security actions (kill switch, decoy, quarantine, release, rule-mode, internet cut, HA drill). Cached until the log grows. |
| `/api/rules` (ZTB API via ZTB Watch) | Allow/deny rule counts, flows logged, drop/deny hits |
| `/api/ops` (ZTB Watch analytics) | Site health, 7-day availability, fleet availability. ZTB Watch site names: ZTB-US-STL-StLouis01, ZTB-US-DAL, ZTB-DC-01, SFO |
| `/api/ks`, `/api/qstate`, `/api/enfstate` | Kill-switch levels, quarantined devices plus the guard's timed events, enforced rules |

Logging additions: `quarantine` and `rule-mode` demo-log events now carry `ms`.
The quarantine guard (CT 117) now reloads its last events and held devices from `data/quarantine.jsonl` at startup (`_load_history`), so timings survive a restart.

## Executive
- **Posture ring:** % of defined proofs (live tests) that passed the last time they ran, using this session's result first, then the last pass in the log.
- **KPI tiles:** proofs passing, sites protected (up/degraded, fleet availability), devices segmented, open WAN ports (O04), attack paths stopped, flows logged, fastest containment, active responses.
- **Sites table:** health, availability, devices, allow/deny rules, flows logged, kill-switch level, quarantines and enforced rules, proofs.
- **Lateral-movement risk:** a flat network allows n×(n−1) device-to-device paths; with ZTB only the named allow rules permit traffic, and the site ends in deny-all.
- **Security-actions timeline**, plus a "Verify posture now" button that runs 14 non-disruptive tests.

First run: 96% posture (145/151; SFO HA tests H01–H06 fail until SFO's LAN is cabled). 37 devices, 0 open WAN ports, 72 attack paths stopped, ~3.9M flows logged, fastest containment 1.1 s (EDR to isolated device).

## Compliance
Frameworks and their controls:
- **IEC 62443-3-3:** SR 5.1, 5.2, 5.2 RE(1) deny-all/permit-by-exception, 5.2 RE(2) island mode, 1.2, 2.1, 1.13, 2.8, 6.2.
- **NIST CSF 2.0:** PR.AA-05, PR.IR-01, PR.IR-03, PR.PS-04, DE.CM-01, RS.MI-01. NIST SP 800-82r3 points to the same outcomes.
- **NIST SP 800-171 / CMMC Level 2:** 3.13.1, 3.13.5, 3.13.6, 3.1.3, 3.1.12, 3.1.20, 3.3.1, 3.14.6.
- **HIPAA Security Rule:** 164.312(a)(1), (b), (e)(1); 164.308(a)(1)(ii)(D), (a)(6), (a)(7); and the proposed segmentation requirement. The NPRM was published January 2025; HHS now projects final action for July 2027.
- **CISA BOD 23-02 / dark branch:** binding on federal civilian agencies, recommended by CISA for every sector. The preferred fix is a zero-trust enforcement point separate from the managed device.

How it works:
- Each control maps to live tests, logged events (EDR quarantine, decoy lockdown) and/or configured capabilities (PROOFS).
- Status is Verified, Partial, Not run yet or Configured, with the last-verified time.
- **Collect evidence now** runs every non-disruptive test for the selected framework. Drill tests (internet cut, HA) are flagged ⚑ and run from their own tabs.
- **Export evidence report** opens a printable page: per control, the requirement, the implementation, and each test's flow, expected result, verdict, last verified time and pass/run count.
- The mapping is a solutions-engineering view, not an audit opinion.

First run: IEC 9/9, CSF 5/6 (PR.IR-03 Partial because of H02), 800-171 8/8, HIPAA 7/7, BOD 4/4.

## Value & TCO
**Measured in the lab** (from the logs):
- One device isolated: 1.1 s
- Whole site locked by the decoy: 4 s
- Monitor → enforce policy change: 0.8 s
- Plant running with the internet down: 8/8 flows
- 0 agents and 0 devices re-addressed
- 0 open WAN ports
- 5/5 same-VLAN lateral paths blocked

**3-year TCO model:** editable inputs saved in browser localStorage; "Reset to example values"; print/PDF.
- Lines: firewalls, NAC, vendor VPN, WAN circuits, ZTB subscription, change effort, one-time costs.
- Outputs: payback, and downtime risk avoided per year.
- Defaults are labelled as example values, not Zscaler pricing. Default 50 sites: $7.04M today vs $2.66M with ZTB over 3 years.

## POV results report (Executive tab)

The Executive header has a "POV results report" row: Customer name, Prepared by, POV start date (saved in browser localStorage `ztb-pov`), plus **Open report (print / save as PDF)**. The button opens a printable page titled "<Customer> - Zero Trust Branch POV results <date>". It has nine sections:

1. Cover: customer, prepared by, date, evidence window.
2. Executive summary: criteria met, posture %, devices segmented, attack paths stopped, quarantine/decoy/policy-change times, open WAN ports.
3. Success criteria: each outcome marked Met / Partly met / Not met / Configured, with its test chips.
4. Compliance coverage: IEC 62443, NIST CSF 2.0, 800-171, HIPAA, CISA BOD 23-02.
5. Business case from the Value & TCO model's current inputs.
6. Security actions taken during the evaluation.
7. Recommended next steps.
8. Sign-off table.
9. Appendix: every test, by scenario, with its last result.

Browsers block the pop-up if the button is clicked from script, so click it by hand. Use the browser's Print → Save as PDF to hand it to a customer.

## Rule learning (Dallas)

ZTB recommendation scope is enabled on ZTB-US-DAL for IT-VLAN20 (10.20.20.0/24), DAL-L3-VLAN30 (10.20.30.0/24) and DAL-OT-CELL27-VLAN50 (10.20.50.0/24). Recommended Rules fill in after several hours of traffic. The next step is to accept a recommendation in monitor (accept + log), then use the monitor → enforce card on the Policies tab.

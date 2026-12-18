# Monitor first, then enforce (log-driven blocking), verified 2026-12-17

Every ZTB site rule logs every flow it decides (logging on, throttling off). The workflow:
1. **Monitor**: the rule is an Accept and logs everything. Its live hit counter, plus the raw entries in ZTB console → Data Explorer → Flow Logs (filter on the rule name), show what really uses it.
2. **Decide**: if the logged traffic shows a flow that should not exist, enforce.
3. **Enforce**: the *same rule* becomes a Drop through the ZTB API. Logging stays on, so every blocked attempt still shows in the flow logs and the counter now counts drops.
4. **Back to monitor**: one click turns it back into a logged Accept.

## Where
- Demo console → **Policies** tab → "Monitor first, then enforce". It lists every STL01/DAL site rule that carries a scripted ALLOW flow, with its mode and logged hits. Each rule has an **Enforce (block)** or a **Back to monitor** button.
- The job runs the rule's flows plus 5 other flows at the site, flips the rule, waits 25 s, runs them again, and shows the before/after.
- CLI from pve: `/root/ks/qcall.sh rule <NAME>`, `/root/ks/qcall.sh enforce '{"name":"<NAME>"}'`, `/root/ks/qcall.sh monitor '{"name":"<NAME>"}'`.

## How (the console's own calls, found by watching its editor)
```
GET  /api/v2/group-policies/name/<NAME>   → {policy, policy_rules[{src_group_id, dst_group_id, dst_port_group_id, action, ...}], rks}
PUT  /api/v2/group-policies/bulk          [ { flat object: sequence_number, name, src_group_id_set, dst_group_id_set,
                                              dst_port_group_id, action, site_id, type, rks, policy_description,
                                              disable_log_throttling, disable_logging, *_zone_*, dst_app_segment_id_set, policy_id } ]
```
- This lives in the quarantine guard (CT 117, :8091): `POST /enforce`, `POST /monitor`, `GET /rule?name=`. It uses the same token as the kill switch.
- **Refused:** System, kill-switch, NAC and quarantine rules, and template/global rules.
- `PUT /group-policies/name/<NAME>` with the read format fails (HTTP 400 "invalid policy_action" / "source_groups can't be empty"). The bulk PUT is the one that works.
- A change is live straight away; no separate commit is needed.

## Verified run: PLANT-IT-PRINTER (STL01, NET-IT-VLAN20 → GRP-PRINTER, SVC-JETDIRECT)
| Step | Result |
|---|---|
| Enforce (API 1.8 s) | T19 it-endpoint → label printer 9100: ALLOW → **BLOCK** (1/1). Other STL01 flows T01 T07 T08 T13 T16: 5/5 unchanged |
| While enforced | the rule counted 5 drops (logged) |
| Back to monitor (API 1.8 s) | T19 BLOCK → ALLOW, 5/5 others unchanged; rule shows MONITOR · Accept, logged |

## Findings
- **ZTB resets a rule's hit counter to 0 when the rule is edited.** After enforcing, the counter counts drops only.
- **Per-flow logs:** the Flow Logs page (Data Explorer) can't be reached with the API key. The site settings have no syslog target, so ZTB Watch's syslog receiver (UDP 514, CT 117) gets nothing (received 0). Inside the lab, the evidence is the per-rule logged counter plus the Flow Logs page. Streaming per-flow logs to a SIEM is a separate item, done through the tenant's log-streaming options.
- ZTB has no native "log-only" rule action (Accept / Reject / Drop / Skip). `is_shadow_policy` is an internal flag for application policies, not a monitor mode. That's why monitor = a logged Accept.
- Leaving a rule enforced makes its scripted test (and any Outcome proof that uses it) show BLOCK. Put it back to monitor after a demo.

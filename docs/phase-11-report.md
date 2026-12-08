# Phase 11 report: further ideas (2026-12-08)

Owner approval: "All phases including 11's additional ideas approved", then "Start Phase 11". Ideas come from `phase-11-roadmap.md`. They run in the roadmap's suggested order, 11.1 → 11.8 → 11.2, then the other items that need no owner media. Items that need owner media (11.4–11.7, 11.10, 11.11) wait for that media.

## 11.1 V.90 / V.34 speed per plan (the roadmap's T3-04..06) — passed
| Test | Result |
|---|---|
| T11-1a unlimited = v90 | passed: 45.0 kbit/s down (target 46.3 goodput = 48 000 × 1448/1500), 29.9 up (30.1); retransmits 2/233 and 2/50 segments |
| T11-1b hobbyist = v34 | passed: 31.5 down, 32.2 up (target 32.4 each); retransmits 2/241 and 1/50 |
| T11-1c lab unshaped | passed: 7.9 Mbit/s (the scripted pty path) |
| T11-1d no leaked ifb | passed: 20 calls, a NAS-side `kill -9` (CDR rc -9) and an auth failure leave 0 ifb devices and 0 ppp qdiscs; exactly 1 ifb during a call |

Runner: `labctl test t11` (`tests/t11_speed.sh`, in the VM). Scripted client t4c3 is moved to each plan with `ispctl plan` and put back on `lab` at the end. Upload is measured by having the NAS fetch from a `busybox httpd` in the client's namespace, so the firewall needs no change. Decision: D17.

Findings:
- **Queue size matters more than rate.** With a 400 ms or 3 s tbf queue (2–9 packets), TCP slow start overshot and resent 18–28 of 50 upload segments. A 10 s queue, like real modem and NAS buffering, cut that to 1–2.
- **The NAS play's looped `notify` fired every handler** in `nas_files` (it restarted GNS3 and the isp2 netns for a peer-file edit). This is the Phase 9 finding. Fixed: the copy task registers its results, and one follow-up task notifies only the handlers of the files that changed. A second run changed=0 with no handlers.
- Win98 subscriber `dialtest` is on `unlimited`, so its calls are now v90-shaped.

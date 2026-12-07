# Phase 4 report: more subscribers (2026-12-06)

Ran from `p3b-final` under `phase-4-approval.md` (owner: "Approve all"). Evidence: `tests/evidence/INDEX.md` (T4-20261207, T4-N-20261207).

| Test | Result |
|---|---|
| T4-N isolation after the install window and the deploy | **passed**: VM egress blocked; every direct dial from both guests sandbox-denied; 0 packets on en0 |
| T4-01 4 lines at once | passed: 10.64.1.10–13, each pings 10.64.0.1 |
| T4-02 5th call | passed: "all lines busy", no 5th pppd |
| T4-03 lease release | passed for `kill -9`, client EOF and wrong password; socat restart not tested |
| T4-04 20 cycles | passed: no leaked locks, processes or interfaces |
| T4-05 two Win98 guests | passed: dialtest2 at .10 and dialtest at .11 online together, both in the nginx log |
| T4-06 host cost, 2 guests | not tested (not sampled during the session) |
| T3-03 33600 per machine (carried over) | passed: 3559 B/s vs 3360 B/s profile (+5.9 %) |

## What changed
- **NAS pppd 2.5.5** built from the signed upstream tarball. Debian's binary is diverted, and the two 2.5.2 CVEs are closed (D10).
- **Hunt group.**
  - socat runs with `max-children=5` and EXECs `/usr/local/sbin/retro-lease`.
  - retro-lease takes the first free `flock` lease from 10.64.1.10 to .13 before it execs pppd.
  - The kernel frees the lease when pppd exits, however it exits.
  - Deploy backup: `20261207T011338Z`. Inverse: `deploy-nas.sh rollback 20261207T011338Z`.
- **Second subscriber.**
  - Machine `win98-dialup-2`, an APFS clone of `win98-dialup`, with its own phonebook and the modem at 33600 baud.
  - Runs on `86Box-local` like `win98-dialup-p3`.
  - Synthetic user `dialtest2`.

## Findings
- **Two pppd processes per session.** The second is pppd's `notty` charshunt child, not a duplicate.
- **86Box paces at about 9 bits per byte**, not 10 (8N1). Payload ran +5.9 % over the DTE rate at 33600 and +7 % at 115200. Both are inside T3-03's ±10 %.
- **Machine 2 ran 86Box 6.0 for the first part of the session.** That covered the T4-05 overlap. The owner then moved it to 86Box-local, which ran the T1-N dials and the 33600 test.
- **Smaller than the design said.**
  - T4-01 pings 10.64.0.1, not 10.65.0.53. Win98 reached the WWW server across R1 in T4-05, which covers that path.
  - Socat restart isn't in T4-03.

## State
- Free disk: 135 GiB, above the 100 GiB floor.
- `~/RetroLab` measures 25 GiB by `du`, which counts APFS clones in full. That is above the 20 GiB budget, which applied through Phase 2.
- Leftovers, waiting for owner decisions:
  - `dup-V.90.pdf` in the ITU downloads.
  - Prune candidates `win98-clean` and `p2-installed`.
  - The Homebrew build packages (list in `~/RetroLab/src/86box-build-logs/brew-added.txt`).
- Checkpoint `p4-final`, with all machines stopped, plus a signed tag, taken after this report.

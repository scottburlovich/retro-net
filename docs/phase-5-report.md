# Phase 5 report: RADIUS AAA, accounting, service plans (2026-12-07)

Ran from `p8-final` under `phase-5-approval.md` (owner: "All phases including 11's additional ideas approved"). Evidence: `tests/evidence/INDEX.md` (T5-*).

| Test | Result |
|---|---|
| T5-N isolation | **passed**: VM egress blocked after the window; paced T1-N after window, deploy, topology change and reboot |
| T5-01 accept | passed: radtest CHAP/PAP; Win98 CHAP call via RADIUS gets 10.64.1.10 |
| T5-02 reject | passed: Access-Reject for a wrong password and an unknown user; Win98 error 691; lease freed |
| T5-03 accounting | passed: Start, interim, Stop; octets equal pppd's own counts |
| T5-04 stale sessions | passed: `kill -9`, then a real NAS reboot; Accounting-On closed the row (NAS-Reboot) |
| T5-05 Simultaneous-Use | passed |
| T5-06 RADIUS down | passed: refused cleanly, lease freed, recovers |
| T5-07 backend unreachable | passed: blocked from subscribers, drop counter rises, service LAN still reachable |
| T5-08 Session-Timeout | passed: 60 s, cause Session-Timeout |
| T5-09 `ispctl sessions` | passed |
| T5-R regression | passed: T4-01..04, T2-01, T6-01 |

## What changed
- **Backend LAN** `10.65.1.0/24` on R1 `eth2` via SW2:
  - `retro-aaa` (.12): FreeRADIUS 3.2 with the PostgreSQL module;
  - `retro-db` (.54): PostgreSQL 17.
- Images are built on the pinned trixie digest. The NAS drops `ppp*` → `10.65.1.0/24`. `pg_hba` admits only `retro-aaa`.
- **NAS:**
  - The peer file loads `radius.so` with `/etc/ppp/radius/radiusclient.conf`, and `chap-secrets` is empty.
  - The dictionary comes from the checked pppd tarball.
  - `retro-acct-on` sends Accounting-On at boot, before the lines start.
  - New admin CLI `ispctl`: `users`, `sessions`, `usage`, `add`, `passwd`, `plan`, `disable`, `enable`, `del`. Passwords come from stdin only.
- **Plans** (`isp/gns3/isp1/aaa/plans.sql`, re-applied on every AAA start):
  - `hobbyist`: 20 h/month, 2 h sessions.
  - `unlimited`: 20 min idle.
  - `lab`: the scripted clients, 60 s interim.
  - `t60`: test plan.
  - `Simultaneous-Use 1` on customer plans.
- **Secrets:** `tools/radius-seed.py` makes synthetic `radius.env` and `t4.pass` and renders the seed users and NAS `servers` file, all in `local/secrets/`.
- The T4 scripted clients dial as `t4c1`–`t4c6` (plan `lab`). Without the password file they fall back to `dialtest`, for older checkpoints.
- GNS3 console range is now 5000–5019 (10 Docker nodes). Forwards and nftables still allow only 5000–5009.

## Findings
- **pppd 2.5.5 `radius.so` requires keys its docs don't stress:** `mapfile`, `seqfile`, `nologin`, `login_tries` and `login_timeout`. A missing one fails every call with "Can't read config file".
- **NAS-IP-Address comes from the NAS hostname** (127.0.1.1 on Debian). FreeRADIUS rewrites it to the packet source, so accounting and Accounting-On match 10.64.255.1.
- **FreeRADIUS doesn't reply to accounting whose section ends in `noop`.** That covers an Accounting-On with no open rows. The site maps `noop` to `ok`.
- **sqlcounter's `${modules.sql.dialect}` doesn't resolve** with our sql module on 3.2.7. `start.sh` pins `postgresql`.
- **configparser keeps inline comments** in `gns3_server.conf`. A `5019  # …` value stopped gns3server.
- **A failed Ansible task skips notified handlers.** The boot-time oneshot is now only enabled, never started by the play.
- **Automated T1-N had no dial dwell** (CHOICE.COM missing; found by the owner). Fixed, with a duration guard (see the Phase 8 report and INDEX).
- **Topology rebuilds reset the DB volume.** Seeds and plans re-apply; accounting history doesn't survive `topology down`. shortcut: export radacct before a rebuild if history matters (Phase 10 NOC).

## Not done
- The `speed-profile` attribute via `radattr.so` is left for Phase 11's optional V.90 shaping.

## State
- Checkpoint `p5-final` (tag `p5-final`).
- Free disk: about 124 GiB.

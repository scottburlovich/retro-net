# Phase 4 approval list: more subscribers (approved and executed, 2026-12-06; see phase-4-report.md)

Starting point: checkpoint `p3b-final`. Goal (plan Track S): several subscribers on the same number at once, each with its own address. No leaked leases after crashes or auth failures. pppd moves off 2.5.2 (D10 says to revisit before more guests). Nothing runs until approved; every step has an inverse.

## Design
- **One number, a hunt group of 4 lines.**
  - All 86Box machines keep dialling `5550142` → `127.0.0.1:5401`. The sandbox profile is unchanged.
  - socat changes from `max-children=1` to `max-children=5`. The 5th child is the "busy" path: the wrapper finds no free address and exits, so the call drops and the modem shows NO CARRIER.
  - With `max-children=4`, a 5th call would instead hang in socat's listen backlog after CONNECT.
- **Lease before pppd** (review finding 2).
  - socat runs `/usr/local/sbin/retro-lease` instead of pppd. It takes the first free `flock -n /run/retro-isp/lease/10.64.1.N` (N = 10..13), then `exec pppd call retro-line 10.64.0.1:10.64.1.N ipparam isp1-lineK logfile …/ppp-lineK.log` with the lock fd inherited.
  - The kernel drops the lock when pppd exits for any reason: EOF, auth failure, `kill -9`, socat crash.
  - The peer file loses its fixed address line; the wrapper supplies it.
- **A second synthetic user** `dialtest2` in `local/secrets/chap-secrets`, plus `chap-secrets.example` and `services-users`. Same user logged in twice is also allowed.
- **No firewall change.** Forwarding already covers `10.64.1.0/24`. `iif lo accept` already lets in-VM test clients reach `10.0.2.15:5401`.

## 1. pppd 2.5.2 → current (D10 revisit; install window, Isolate off, 86Box off)
- Step 1 is to check for a Debian security update: `sudo apt update && apt list --upgradable 2>/dev/null | grep '^ppp/'`.
- If there's none, build ppp from the upstream release tarball (ppp-project on GitHub, newest 2.5.x) into `/usr/local`:
  - Verify the tag/tarball signature or published checksum.
  - Needs `build-essential libssl-dev libpcap-dev libpam0g-dev` as a build-only set, recorded for removal.
  - Debian's ppp stays installed but is diverted: `/usr/sbin/pppd` → the local build. The peer files are unchanged.
- Close the window: Isolate on, E4/T1-N07 checks, E6 diff.
- Inverse: `dpkg-divert --remove`, `make uninstall` or delete `/usr/local/sbin/pppd`, `apt purge` the build set. Or restore `p3b-final`.
- **D10 is updated** with the version and the CVE status.

## 2. Repo work (no host/VM change)
- `isp/ppp/retro-lease` (+ a self-test: lock, exec, release on kill).
- `retro-line1.service`: `max-children=5`, EXEC the wrapper.
- `deploy-nas.sh` FILES entry.
- `tests/t4_lines.sh`, which runs in the VM: up to 5 scripted PPP clients, each `socat TCP:10.0.2.15:5401 PTY,link=/run/t4/cN` plus `ip netns exec t4cN pppd /run/t4/cN user dialtest…`, in their own network namespaces so their routes never touch the NAS.
  - Exercises concurrency, the 5th-call outcome, `kill -9`, wrong password and EOF.
  - No Win98 needed.
- Inverse: git revert.

## 3. Deploy to the NAS
- `deploy-nas.sh apply`. It restarts retro-line1, and gns3server restarts the topology once.
- Inverse: `deploy-nas.sh rollback <ts>`.

## 4. Second subscriber machine (host files only)
- `cp -c -R ~/RetroLab/machines/win98-dialup ~/RetroLab/machines/win98-dialup-2` (APFS clone, about 0 bytes).
- DUN user `dialtest2`, set by you in the guest.
- Runs via the launcher like the first; both machines can run at once.
- Inverse: move the clone to `checkpoints/displaced/`.
- Win95 (DUN 1.3) and Win2000 are optional, only if you want to install them from your own media.

## 5. Tests (T4 catalogue)
| ID | Test | Pass |
|---|---|---|
| T4-N | Full T1-N/T2-N after the install window and after deploy | passed (mandatory) |
| T4-01 | 4 scripted clients at once | 4 sessions, unique 10.64.1.10-13, each pings 10.65.0.53 |
| T4-02 | 5th call while 4 are up | wrapper logs "all lines busy" and exits; call drops (NO CARRIER); no 5th pppd |
| T4-03 | `kill -9` a session's pppd, wrong password, client EOF, socat restart | lease file unlocked within 5 s each time; next call gets the freed address; no stale `ppp*` |
| T4-04 | 20 connect/disconnect cycles across 4 lines | no leaked locks, processes or interfaces |
| T4-05 | Two Win98 guests (win98-dialup-p3 + win98-dialup-2) online together | both browse www.retronet.test; distinct addresses in nginx log |
| T4-06 | E7 host cost with 2 guests | CPU/RAM recorded |
| T3-03 (carried over) | win98-dialup-2 at baud 33600 | `CONNECT 33600`, ping-timed throughput within ±10 % |

## Checkpoint
`p4-final` (all machines stopped) + signed tag.

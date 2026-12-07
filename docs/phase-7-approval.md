# Phase 7 approval list: telephone company and BBS (draft, 2026-12-06)

Starting point: the latest gate checkpoint. **Goal:** several fictional numbers that route to different places:
- a BBS reached without PPP;
- a busy number that really reports BUSY;
- a "bad line" number;
- a call-detail record (CDR) for every call.

Brief Branch A first (phonebook + port mapping). A Go exchange (Branch B) only if a test shows Branch A can't do it.

## Number plan (brief §6.2)
| Number | Destination | Host port → VM |
|---|---|---|
| 5550142 | ISP1 hunt group (today) | 5401 |
| 5550143 | ISP1 through a noisy line (same pool) | 5403 |
| 5550150 | ISP2 (Phase 9) | 5411 |
| 5550171 | RetroNet BBS | 5471 |
| 5550199 | Busy test | 5499 |

- The T1-N "other port" target stays `127.0.0.1:5402`, which is never allowed.
- The sandbox profile changes from "5401 only" to exactly this list, and the full T1-N re-runs.

## Findings that shape the design
- **86Box never sends BUSY today.** A refused or failed TCP connect plays the busy tone but reports `NO CARRIER`. A connect error reports `NO ANSWER`. The `BUSY` result string exists, but nothing sends it (`net_modem-results.txt`, `net_modem.c` lines 2061, 2631–2636, 4396–4414).
- **The slirp port forward accepts the TCP connection on the host before the VM answers.** So 86Box always sees "connected", and refusing the call inside the VM can't reach the modem as a refusal. Phase 4's busy path is the same: CONNECT, then the call drops.
- **Fix: a small addition to our local 86Box patch (Phase 3b style).** If the far end closes the socket before CONNECT (during ringback or the handshake), report `BUSY` and keep the busy tone. Win98 DUN then shows error 676, "The line is busy". Experiment E7-1 records what 7.0 reports today first.
- The busy number and a full hunt group then both become "accept and close at once": socat `EXEC:/bin/true` for 5550199, and `retro-lease` exiting as it does now.

## Pieces
1. **BBS (E7-2 picks one):**
   - **(a) Synchronet**, the 1990s BBS package, built from source from the official repository (gitlab.synchro.net) for arm64 [VERIFY that it builds on arm64 and offers a raw (non-telnet) TCP listener]. Preferred for authenticity.
   - **(b) Mystic BBS**, an official freeware arm64 binary (needs an approved binary download).
   - **(c) A small custom Python BBS**: ANSI menus, message boards in SQLite, a file area over ZMODEM with Debian `lrzsz`.
   - It runs as a container on a new ISP1 segment, or straight on the NAS (it needs no PPP).
   - The guest client is HyperTerminal: ANSI, ZMODEM, number `5550171`.
2. **Noisy line:** `retro-noise`, about 60 lines of Python. It's a byte relay between the 5403 listener and `retro-lease` that flips bits at a set error rate (default 1e-5) with a fixed seed. PPP's checksum drops the damaged frames, which shows up as slow pages and retransmits, as on a real bad line.
3. **CDRs:** each listener logs one line per call (number, start, end, outcome, line, user), written by `retro-lease` and the BBS/busy wrappers to `/var/log/retro-isp/cdr.log`. Phase 10 bills from these.
4. **Optional (separate approval because of isolation): incoming calls and modem-to-modem.**
   - These need the 86Box dial-in listener (today the launcher refuses a non-zero `listen_port`) and a sandbox rule for one more loopback port.
   - Only if wanted, with a full T1-N re-run.
5. **Optional: caller ID and DTMF events.** The 86Box source sends caller ID (`modem_cid_send`). Evaluate before building anything.

## Approval items (each with its inverse)
1. **Local 86Box patch** (close before CONNECT → `BUSY`), regenerated into `tools/modem-sound/` or a new `tools/modem-busy/`, and a rebuild of the local app. Inverse: the previous app from the checkpoint.
2. **Sandbox profile**: allow ports 5401, 5403, 5411, 5471, 5499. **Launcher**: same list. Inverse: `git revert`. T1-N re-runs.
3. **VM forwards** in `make-utm.py` (VM restart) and **NAS nftables** input from `10.0.2.2` for the same ports. Inverse: the previous config.
4. **BBS install**: a Synchronet source build in an install window (build dependencies recorded and purged), or the option chosen in E7-2. Inverse: purge, or the checkpoint.
5. **Phonebooks**: rendered for each subscriber (Phase 8 templates). Inverse: the previous file.

## Tests
| ID | Test | Pass |
|---|---|---|
| T7-N | T1-N after the sandbox change (plus `127.0.0.1:5402`, `:5404`, `:5500` denied) | passed (mandatory) |
| T7-01 | Each number routes correctly | 5550142 → PPP; 5550171 → BBS menu in HyperTerminal; 5550150 → ISP2 (after Phase 9) |
| T7-02 | `ATDT5550199` | Modem `BUSY` plus busy tone; DUN error 676 |
| T7-03 | 5th call to 5550142 with 4 lines up | `BUSY` (was NO CARRIER in T4-02) |
| T7-04 | BBS session without PPP | Log in, read and post a message, ZMODEM download, hang up; no pppd started |
| T7-05 | Noisy line | PPP comes up; HTTP works more slowly; pppd/kernel error counters non-zero; same seed gives the same result |
| T7-06 | CDRs | One record per call with the right outcome (connected, busy, auth fail) and duration within ±2 s |
| T7-07 | Failure cleanup | Killing the BBS or noise relay mid-call leaves no orphan processes or leases |

## Checkpoint
`p7-final` + signed tag.

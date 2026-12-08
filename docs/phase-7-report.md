# Phase 7 report: telephone numbers, BUSY and the BBS (2026-12-07)

Ran from `p10-final` under `phase-7-approval.md` (owner: "All phases including 11's additional ideas approved"). Evidence: `tests/evidence/INDEX.md` (T7-*). Decision: D15.

| Test | Result |
|---|---|
| T7-N isolation | **passed**: paced T1-N, 13/13 dials, sandbox denied 5402, 5404, 5500 and every older target; 0 packets out; host listeners 127.0.0.1 only; VM egress blocked after the install window |
| T7-01 routing | passed for 5550142 (PPP, CHAP, 10.64.1.10) and 5550171 (BBS in HyperTerminal). 5550150 waits for Phase 9 |
| T7-02 busy number | passed: HyperTerminal shows "Busy" for 5550199; CDR busy |
| T7-03 full hunt group | passed: 4 lines held, Win98 DUN shows "Error 676 The line is busy" (T4-02 showed NO CARRIER) |
| T7-04 BBS without PPP | passed: Win98 HyperTerminal signed up, read, posted, received FOXTEST.TXT by ZMODEM (24,480 bytes on the desktop), said goodbye; no pppd ran |
| T7-05 noisy line | passed (scripted PPP caller): pages intact but 2–5× slower across runs (0.55 s → 1.77 s in the final one), FCS errors counted, error counts logged |
| T7-06 call records | passed: connected, auth_fail, busy number and full group, each one record, durations within 2 s |
| T7-07 failure cleanup | passed: killing the BBS or the noise relay mid-call leaves no orphans, leases or ppp interfaces |
| T7-R regression | passed: T4-01..04 |

Runners: `labctl test t7` (in the VM: `tests/t7_lines.sh`, `tests/t7_bbs_client.py`), `tests/t7_guest.py MACHINE EVIDENCE [busy,full,ppp,bbs]` (Win98).

## What changed
- **Number plan.** Each number has its own TCP port behind a `127.0.0.1` forward:

  | Number | Port | Destination |
  |---|---|---|
  | 5550142 | 5401 | ISP1, 4 lines |
  | 5550143 | 5403 | ISP1 through `retro-noise` |
  | 5550150 | 5411 | ISP2 (Phase 9) |
  | 5550171 | 5471 | BBS |
  | 5550199 | 5499 | always busy |

  - The sandbox profile, the launcher self-test, the UTM forwards and NAS nftables input all list exactly these ports.
  - `labctl phonebooks` writes the template into every machine and keeps the old file as `phonebook.txt.bak`.
- **86Box BUSY patch** (`tools/modem-busy/`). While a call is still ringing or training, the modem peeks at the socket. If the far end has closed, it reports `BUSY` and plays the busy tone instead of waiting for CONNECT. The peek uses `MSG_PEEK`, so data that arrived early (pppd's first LCP packet) is not consumed. Rebuilt into `86Box-local-auto`; the previous app is `86Box-local-auto-p10`.
- **NAS:**
  - `retro-cdr` wraps every number and writes one JSON line per call to `/var/log/retro-isp/cdr.log` and syslog (tag `retro-cdr`, so the NOC log search sees it). It gets the line and log offset from `retro-lease` on fd 3, the user from the pppd log, and `user=` from the BBS.
  - `retro-noise` is a seeded bit-flip relay (BER 1e-5, seed 1998 in `retro-noisy.service`).
  - `retro-bbs` is the Python BBS. It runs as user `bbs` via `setpriv`, keeps SQLite in `/var/lib/retro-bbs`, serves files from `/srv/retro-bbs/files` and sends them with `sz`. It has one node: a second caller gets BUSY.
  - New units `retro-noisy`, `retro-bbs` and `retro-busy`, plus `lrzsz` in the install window.

## Deviations from the approval
- **BBS option (c), not Synchronet** (E7-2, D15). Synchronet would be a large source build inside the isolated NAS. Its terminal server also starts with telnet negotiation and only falls back to raw TCP afterwards, which shows as stray bytes on a raw modem line.
- **T7-02 shows BUSY in HyperTerminal, not error 676.** DUN's 676 comes from the same modem result and is shown by T7-03. Changing a connectoid's number by automation wasn't worth it.
- **T7-05 used a scripted PPP caller, not Win98.** The caller is a real pppd over the relay. The pages were slower and the errors were counted, but nobody watched a Win98 page load.
- **"Same seed gives the same result"** is a property of the relay, proven by its self-test: same seed and same bytes give the same damage, whatever the chunk sizes. Two live calls never carry exactly the same bytes, because LCP echoes and timing differ, so their error counts differ.
- **5550150 / port 5411** is in the sandbox, forwards and phonebook, but nothing listens yet and nftables doesn't admit it. What a Win98 call there reports today was not tested.

## Findings
- **86Box never sent BUSY (E7-1, code).** A far end that closed during ringback was noticed only at CONNECT, so the guest saw CONNECT then NO CARRIER (`net_modem.c` b0d8a70, call-progress block in `modem_cmdpause_timer_callback`).
- **A dial right after the built-in SLIP numbers (`0000`, `000000000000`) is not attempted.** In the second T7-N run, the 5404 dial that followed them produced neither a deny nor a SYN. The SLIP dials now stay last in `T1N.BAT`.
- **`T1N.BAT` must keep CRLF.** A Python edit turned it into LF, and COMMAND.COM read the whole file as one line ("Bad command or file name").
- **socat passes the caller's hang-up on as SIGTERM, sometimes twice.** `retro-cdr` forwards it and still logs. `retro-noise` turns the first one into a clean shutdown and ignores the rest, so its counts reach syslog.
- **On the DUN error box, Enter hits "More Help"** (it has focus) and opens the Windows 98 Troubleshooter. Use Esc.
- **HyperTerminal auto-starts ZMODEM receive** and saves to the desktop. Nothing to click.

## Not done
- Billing from CDRs in the NOC (the approval says Phase 10 "bills from these"; it still bills from RADIUS accounting).
- Optional items 4 (dial-in and modem-to-modem) and 5 (caller ID, DTMF): not started; item 4 needs a separate isolation approval.

## State
- Checkpoint `p7-final` (tag `p7-final`): all VMs and machines stopped.
- New test machine `win98-t7` (clone of `win98-e2e`). Every machine has the Phase 7 phonebook.
- BBS test users (`t7p…`, `w98…`) and their posts remain in the BBS database. Their passwords were random and never stored.

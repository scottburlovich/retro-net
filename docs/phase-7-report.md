# Phase 7 report: telephone numbers, BUSY and the BBS (2026-12-07)

Ran from `p10-final` under `phase-7-approval.md` (owner: "All phases including 11's additional ideas approved"). Evidence: `tests/evidence/INDEX.md` (T7-*). Decision: D15.

| Test | Result |
|---|---|
| T7-N isolation | **passed**: paced T1-N, 13/13 dials, sandbox denied 5402, 5404, 5500 and every older target; 0 packets out; host listeners 127.0.0.1 only; VM egress blocked after the install window |
| T7-01 routing | passed for 5550142 (PPP, CHAP, 10.64.1.10) and 5550171 (BBS in HyperTerminal). 5550150 waits for Phase 9 |
| T7-02 busy number | passed: HyperTerminal shows "Busy" for 5550199; CDR busy |
| T7-03 full hunt group | passed: 4 lines held, Win98 DUN shows "Error 676 The line is busy" (T4-02 showed NO CARRIER) |
| T7-04 BBS without PPP | passed on both BBSes. Python BBS: Win98 HyperTerminal signed up, read, posted, received FOXTEST.TXT by ZMODEM (24,480 bytes on the desktop), said goodbye; no pppd ran. Synchronet: see *Synchronet* below |
| T7-05 noisy line | passed (scripted PPP caller): pages intact but 2–5× slower across runs (0.55 s → 1.77 s in the final one), FCS errors counted, error counts logged |
| T7-06 call records | passed: connected, auth_fail, busy number and full group, each one record, durations within 2 s |
| T7-07 failure cleanup | passed: killing the BBS line (Python BBS, then the Synchronet shim) or the noise relay mid-call leaves no orphans, leases or ppp interfaces; Synchronet's node 1 returns to waiting |
| T7-R regression | passed: T4-01..04 (again after the Synchronet change) |

Runners: `labctl test t7` (in the VM: `tests/t7_lines.sh`, `tests/t7_bbs_client.py`), `tests/t7_guest.py MACHINE EVIDENCE [busy,full,ppp,bbs]` (Win98; the BBS step reads node 1's screen with `tests/sbbs_spy.py`).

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
  - The BBS is Synchronet 3.21e behind the telnet shim `retro-sbbs-line` (see *Synchronet*). The first build's Python BBS `retro-bbs` stays installed as the inverse. It ran as user `bbs`, kept SQLite in `/var/lib/retro-bbs`, sent `/srv/retro-bbs/files` with `sz`, and had one node.
  - New units `retro-noisy`, `retro-bbs` and `retro-busy`, plus `lrzsz` in the install window.

## Deviations from the approval
- **The BBS was first option (c), a Python BBS**, because Synchronet is a large source build and its terminal server speaks telnet. After the first sign-off the owner chose Synchronet. It is now the BBS, behind a telnet shim (D15 amended).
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

## Synchronet (same day, owner: "Use Synchronet first")
- **Build.** An install window cloned tag `sbbs321e` (d2a6dcb2) into `/sbbs` and built it as user `sbbs` on arm64. The build deps were purged and the window closed (egress blocked again). The only build errors were the documented, ignored autoconf-2.13 `Error 127`. The tree is 643 MB.
- **Config.** `sbbs-setup` from the NAS play: every server on 127.0.0.1, only Telnet 2323 (1 node). New-user questions are alias, real name and location. Sysop `NightOwl` (level 90). The RetroNet files are in Main → Text Files. A second NAS play run reports changed=0.
- **The line.** `retro-sbbs-line` runs as `sbbs` under `retro-cdr`. It is the telnet client, so the caller sees only Synchronet's screens. It waits for the caller's Enter, so the ANSI and backspace detection run after the modems have trained. It reports `user=` from `ctrl/node.dab` and `data/user/name.dat`.
- **Tests, all passed:** T7-N re-run after the install window; T7-04 scripted and in Win98 HyperTerminal (sign-up, welcome mail, post, ZMODEM download, logoff, CDR with the alias, no pppd); T7-07 (line killed mid-call, node 1 freed); T7-05, T7-06 and T4-01..04 again. See the T7-SBBS rows in `tests/evidence/INDEX.md`.
- **How the Win98 test types.** It waits until node 1's screen shows each prompt before typing. It reads the screen from Synchronet's spy socket, read-only (`tests/sbbs_spy.py`). The scripted caller and the Win98 test share one prompt table (`signup_replies` in `tests/t7_bbs_client.py`). The scripted caller answers the ANSI probe like HyperTerminal, so both take the ANSI path.
- **Findings:**
  - Synchronet capitalises aliases (`t7s…` → `T7s…`).
  - A duplicate real name gets restriction O, so tests use unique ones.
  - Downloads ask "Hang up after transfer?". Answering ZMODEM traffic took the default Yes and logged the caller off: answer N first.
  - `ctrl/alias.cfg` maps "Sysop" to user 1, and `text/name.can` bans names containing it, hence `NightOwl`.
  - Sub-board 1 of Local (Sysop Notices) is read-only: posts go to General.
  - The stock config lists DOVE-Net message groups. They stay empty here, because nothing networks out.
  - ANSI callers get extra screens: the mouse-reporting question, the stock Avatar Chooser (a new-user event, turned off by `sbbs-setup`), the list mail reader and FSEditor (Ctrl-Z saves). Keys typed blind with fixed waits got out of step at 33.6k.
  - HyperTerminal skips a ZMODEM file it already has, and Synchronet logs "File skipped by receiver". The Win98 test deletes the old copy first.
  - The spy socket takes one reader. An idle reader outlives its ssh session, so the test kills stale ones.
- **retro-db would not start after a GNS3 restart (pre-existing, found here).** postgres runs in the background of `start.sh`, so `docker stop` never signalled it, and it left `postmaster.pid`. In the new PID namespace that PID belonged to another process, so postgres refused to start. FreeRADIUS waited, and every PPP login failed. Fix in `isp/services/db/start.sh`: remove a stale pid file at start, and pass SIGTERM to postgres. Applied without deleting the project: the script was copied into the stopped container, `retro-db:1` rebuilt offline from cache (the old image is tagged `retro-db:1-pre-pidfix`), and the node restarted through the GNS3 API. A later stop and start shut down cleanly.
- **A NAS play that changes any file restarts gns3server (pre-existing).** The deploy-files task is one loop with a templated `notify`. When the Synchronet line unit changed, "restart gns3" ran too, although neither GNS3 file had changed. It is harmless now that retro-db restarts cleanly, but it drops calls in progress. Not changed.

## Not done
- Billing from CDRs in the NOC (the approval says Phase 10 "bills from these"; it still bills from RADIUS accounting).
- Optional items 4 (dial-in and modem-to-modem) and 5 (caller ID, DTMF): not started; item 4 needs a separate isolation approval.

## State
- Checkpoint `p7-final` (tag `p7-final`): all VMs and machines stopped.
- New test machine `win98-t7` (clone of `win98-e2e`). Every machine has the Phase 7 phonebook.
- BBS test users (`t7p…`, `t7s…`, `w98…`, and the `probe…` accounts from mapping the sign-up flow) and their posts remain in the Python BBS database and in Synchronet. Test passwords were random and never stored; the `probe…` accounts used a throwaway password typed on the command line.

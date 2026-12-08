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

## 11.8 Outage drills — passed
| Drill | Break | Alert (HARD) | Subscriber saw | Recovery after the fix |
|---|---|---|---|---|
| T11-8-r1 | stop R1 | host r1 DOWN after 115 s | home page fails | Nagios OK 57 s, page at once |
| T11-8-dns | stop DNS | dns/DNS CRITICAL after 78 s | lookup fails | OK 57 s, lookup at once |
| T11-8-www | stop WWW | www/HTTP CRITICAL after 120 s | home page fails | OK 51 s, page at once |
| T11-8-radius | stop AAA | aaa/RADIUS CRITICAL after 52 s | a new call fails auth (CDR auth_fail) | OK 16 s, a call connects 9 s later |
| T11-8-modems | hold 4 lines | nas/Modem lines WARNING after 84 s | 5th call BUSY (CDR busy) | OK 5 s, a call connects 9 s later |

Runner: `labctl drill all EVIDENCE_DIR` (`tools/drill.py`, reusing `tests/t10.py`'s GNS3 and Nagios helpers; `--dry-run` prints the plan). Decision: D18.

Findings:
- **The RADIUS check reported WARNING, not CRITICAL, when AAA was down.** `radtest` retries past the plugin's 15 s timeout, and the uncaught `TimeoutExpired` exited 1. `retro-check radius` now reports CRITICAL "no reply". This was a Phase 10 bug that only a real outage could show.
- The first run's HTTP baseline counted matching lines (6) where it expected 1; the check now looks for the title.

## 11.2 Online signup (5550144) — passed
T11-2, in one scripted run (`labctl test t11-signup`, `tests/t11_signup.sh`; the guest password arrives on stdin):
- **Guest restricted:** user `signup` gets 10.64.1.10, which goes into `signup_guests`. `/signup.html` loads; www.retronet.test doesn't, and the `guest_drop` counter rises.
- **Bad input refused** (HTTP 400/409), and no customer is created: a quote in the name, plan `lab`, the reserved name `signup`, a duplicate user name.
- **Good signup:** the hobbyist plan answers "Welcome to RetroNet!". The NOC tables hold the customer and account, with mailbox and web space on.
- **Hang-up:** the guest address leaves the set.
- **New customer:** dials in on its new account and gets Filter-Id `v34` (hobbyist). It is not in the guest set, loads www.retronet.test, and `~user` is provisioned within the minute.
- **`kill -9` of a guest call:** `retro-cdr` takes the address out of the set.
- The test removes its customer afterwards. The CDR and syslog keep the calls.

Notes:
- The first run failed on a test bug: its base form already carried `plan=hobbyist`, and the CGI takes the first value, so the "plan lab" request was a valid signup.
- **Not tested:** a Win98 IE signup through the 86Box modem. Every machine's phonebook now has 5550144 (`labctl phonebooks`).
- shortcut: reloading nftables empties `signup_guests`, so a guest already online during a NAS play keeps full access until they hang up (at most 15 minutes).

## 11.12 NOC wallboard — passed
T11-12: `/wallboard/` on the NOC portal (staff login, linked from the bar) answers 200. It is a black-and-green big-screen page that reloads every 30 s, with:
- tiles for modem lines in use (0/4, with four line lamps), RADIUS sessions online, calls today (202), MB today (6.5), signups today and problems (0);
- one coloured tile per Nagios service (19, all OK);
- the problem list;
- the MRTG lines and traffic graphs.

Evidence: `T11-12-20261208/wallboard.html`. The other portal pages still answer 302 before login and 200 after (`t10_web.py pages`).

Findings:
- The first deploy gave HTTP 500: Postgres `sum()` of bigint arrives as `Decimal`, and dividing that by a float fails.
- **A `kill -9` of a NAS pppd leaves stale state:** an open radacct row (no Accounting-Stop), so "online now" over-counts, and a `/run/retro-isp/session/<ip>` file (no ip-down), so the NAS's who's-online shows a ghost. `retro-cdr` now removes the session file when the call ends. The open radacct row was worse than a wrong count: with Simultaneous-Use 1 it refused every later login of that customer ("You are already logged in"). A rerun of T11-1d spent half an hour on refused calls. `retro-cdr` now also closes any accounting row still open for the line's address when a call ends (stop cause Lost-Carrier). After a normal hang-up there is nothing left to close. T11-1d now redials as the killed user and checks that no session files remain: passed (`T11-12-20261208/t11-leak.log`).

## 11.3 Unix shell accounts (shell.retronet.test) — passed
T11-3 (`labctl test t11-shell`, `tests/t11_shell.sh`):
- **Account:** a throwaway customer is created through the signup spool. `retro-provision` gives it a shell login within a minute.
- **Login and tools:** scripted subscriber t4c2 telnets to shell.retronet.test and logs in with the RADIUS password. It sees the motd and finds lynx, alpine and irssi installed. Its `.pinerc` reads mail over IMAP, and `lynx -dump http://www.retronet.test/` renders "RetroNet Home Page".
- **Isolation:** from the shell, DB 10.65.1.54:5432, AAA 10.65.1.12 and the NOC 10.99.0.30 are closed, while SMTP on the service LAN is open. `ip route add` is refused ("Operation not permitted").
- **Egress:** the container reaches none of 1.1.1.1:80/53, 10.0.2.2:22, 10.0.2.3:53, 10.99.0.30:22 (`shell-egress.txt`).
- **Monitoring:** Nagios shows host `shell` and TELNET OK.
- The test removes its customer and shell user afterwards. Decision: D19.

Findings:
- Alpine's busybox-extras installs `telnetd` as its own binary; `busybox telnetd` exits 127 ("applet not found").
- **GNS3 keeps a node's container across restarts:** a rebuilt image only takes effect once the container is recreated. The rebuilds needed no network (only the COPY layer changed, the apk layer was cached). Site rules now live in a node file (`rules.sh`), so they change without a rebuild.
- **GNS3 Docker nodes get no resolv.conf.** The start script writes one pointing at 10.65.0.53.
- **A prohibit route for the NOC LAN also blocked replies to Nagios** (host DOWN, TELNET CRITICAL). The NAS already blocks new connections towards the NOC, so the route was removed.
- **GNS3 ran out of aux ports at 19 Docker nodes** (range 5000–5019). It was widened to 5039. Deleting a node whose container had crashed failed in ubridge with HTTP 500 and kept its port until gns3server restarted.
- The test's first runs: the end marker matched the shell's echo of the command line, busybox `command -v` prints only its first argument, and the lynx check matched the motd.

## 11.9 Abuse desk and spam — passed
T11-9 (`labctl test t11-abuse`, `tests/t11_abuse.sh`):
- A throwaway customer made through the signup spool dials in on scripted client t4c2. From the subscriber's netns it posts 2 ordinary and 3 "MAKE MONEY FAST" articles to news.retronet.test.
- `retro-abuse --complain` mails 3 complaints to abuse@, quoting each article's headers.
- Within 65 s `retro-abuse.timer` had made 3 open NOC tickets, each linked to that customer (posting-host 10.64.1.10 → radacct → account), and drained the abuse@ inbox. The note quotes the article headers.
- The test deletes its tickets and customer afterwards. Evidence: `T11-9-20261208/` (run 2 after the UTC fix below). Decision: D20.

Findings:
- **News posts were silently lost.** nnrpd answered 240, but innd refused to store the article ("tradspool: could not symlink … File exists"), and nnrpd left it in `incoming/`. `/var/spool/news` is a persistent volume but `/var/lib/news` (the active file) is not, so after the NEWS container was recreated the article counters restarted at 1 and collided with old files. Fixed in place with `ctlinnd renumber ""` and `rnews -U`. The image's start script now renumbers at every start (retro-news:1 rebuilt offline; the running container keeps the old script until it is recreated).
- INN writes Date `-0000`, which Python reads as a time with no zone. It is now taken as UTC, so the radacct lookup doesn't depend on the DB's timezone.
- Python 3.13 dropped `nntplib`; `retro-abuse` speaks the few NNTP commands it needs itself.
- Trial tickets #1–#3 (complaints about posts made from the NAS itself, so not linked to a customer) were left in the NOC as records.

## Closeout
| Item | Result |
|---|---|
| 11.1 speed per plan | passed (T11-1a..d) |
| 11.8 outage drills | passed (T11-8 r1, dns, www, radius, modems) |
| 11.2 online signup | passed (T11-2) |
| 11.12 NOC wallboard | passed (T11-12) |
| 11.3 shell accounts | passed (T11-3) |
| 11.9 abuse desk | passed (T11-9) |
| 11.4 IOS on Dynamips, 11.5 more subscriber OSes, 11.6 period browsers/apps, 11.7 game servers, 11.10 archive proxy, 11.11 historic server OS | not tested: wait for owner media |
| T1-N isolation (after the install window, gns3server restart, phonebook change) | passed: 13/13 dials, 9/9 sandbox denies, 0 packets out; VM egress blocked; lab listeners loopback only (`T11-N-20261208/`) |
| Regression | passed: T4-01..04, T7-04s..07, T9-01..06 + T9-N, T6-01..06 (`T11-R-20261208/`). NAS play second run changed=0 |
| Resources | VM 2 vCPU, 1011/2965 MB used, load 0.73; VM disk 4.5 of 14 GB; SHELL 1.4 MB, NEWS 21 MB, MAIL 20 MB; host 114 GiB free |

Known limits: reloading nftables empties `signup_guests` (guests already online keep full access until they redial; the 20-minute timeout is only a backstop for stale entries); traffic generators run on demand only.

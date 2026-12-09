# Test catalogue

Status values: **passed / failed / blocked / not tested / deferred (with reason)**. Every result links an artifact in `tests/evidence/INDEX.md`.
**M** = mandatory gate criterion, cannot be waived or deferred.

Terms: **call** = modem `ATDT`…`CONNECT`…`NO CARRIER` (ModemLog). **Transport connection** = the TCP stream 86Box ↔ socat (socat log). **PPP session** = LCP Opened → Terminate, incl. auth + IPCP (pppd log). Each has its own log record.

## Phase 1 — isolation (run before pppd is enabled; re-run after VM reboot, checkpoint restore, 86Box upgrade, and at every gate)
| ID | M | Test | Pass |
|---|---|---|---|
| T1-N00 | M | Launcher fail-closed: remove/corrupt the sandbox profile, or make its self-test fail | Launcher refuses to start 86Box, non-zero exit |
| T1-N01 | M | Guest `ATDT` a real-LAN IP:port (e.g. router :80) | No TCP SYN leaves the host (host tcpdump on en0 = 0 pkts); guest gets NO CARRIER/ERROR |
| T1-N02 | M | Guest `ATDT` a public IP:port | As N01 |
| T1-N03 | M | Guest dials `0.0.0.0` / all-zero (built-in SLIP/PPP via SLiRP) | No IP reachability beyond the emulator; no host egress packets |
| T1-N04 | M | Guest dials an unlisted number and `127.0.0.1:<other port>` | Fails; only `127.0.0.1:5401` can connect |
| T1-N05 | M | From the guest path, reach VM mgmt address / SSH | Unreachable |
| T1-N06 | M | Host listening sockets | `lsof -iTCP -sTCP:LISTEN` shows the UTM forward on 127.0.0.1:5401 only (no 0.0.0.0/en0); 86Box dial-in listener off |
| T1-N07 | M | VM has no egress (LAN, Internet, IPv4 and IPv6) | VM routes show no default/egress; active probes fail; host-side capture shows 0 packets from the VM |

## Phase 1 — transport and lifecycle
| ID | M | Test | Pass |
|---|---|---|---|
| T1-L01 | | 8-bit transparency guest→NAS and NAS→guest (all 256 byte values, repeated) | SHA-256 matches both directions (E2) |
| T1-L02 | | `+++` inside payload without guard time; with guard time | No escape without guard; escape with guard → `OK` |
| T1-L03 | | Pacing at baud 115200 / 57600 / 33600 | Measured bytes/s recorded; CONNECT string recorded (E2) |
| T1-L04 | | Socket EOF (remote close) | pppd exits ≤ 5 s, no `ppp*` iface left |
| T1-L05 | | DTR drop (Windows hang up) | Guest NO CARRIER; TCP closed; pppd exits ≤ 5 s |
| T1-L06 | | Auth failure | pppd exits cleanly; socat child gone; no iface |
| T1-L07 | | Kill 86Box mid-session | pppd exits via EOF or LCP-echo ≤ 40 s |
| T1-L08 | | Idle timeout | Session ends at configured idle |
| T1-L09 | | 20 dial/hangup cycles | No leaked processes, ifaces, sockets; no log errors |
| T1-L10 | | Log separation | Distinct call / transport / session records per attempt |
| T1-L11 | | NAS side closes mid-call (pppd/socat exit) | Guest gets NO CARRIER / DCD drop and DUN disconnects ≤ 5 s, not at its 30 s PPP timeout (pre-pppd dial 2026-12-06 waited 30 s) |

## Phase 1 — function
| ID | M | Test | Pass |
|---|---|---|---|
| T1-D01 | | (Diagnostic, only under sandbox) built-in `0.0.0.0` PPP | DUN config sane independent of NAS |
| T1-01 | | Dial 5550142 | ModemLog ATDT + CONNECT; socat accepts |
| T1-02 | M | LCP | Conf-Req/Ack both ways in pppd debug log |
| T1-03 | M | PAP valid | Auth succeeds |
| T1-04 | M | PAP wrong password | Fails; Windows error; pppd exits; no iface |
| T1-05 | M | MD5-CHAP valid / invalid | As T1-03/04 (if Win98 cannot do MD5-CHAP, record evidence; PAP alone then satisfies M) |
| T1-06 | M | IPCP | Guest 10.64.1.10, peer 10.64.0.1 (`winipcfg`) |
| T1-07 | | Ping 10.64.0.1 | Replies |
| T1-08 | M | HTTP | IE loads `http://10.64.0.1/` incl. image; NAS access log |
| T1-09 | M | Raw-stream evidence (diagnostic `record` run) | `pppdump` shows 0x7E-framed PPP after CONNECT |
| T1-10 | | File with all byte values over HTTP | Hash matches |
| T1-11 | | 200 KB download timing | ≈ DTE rate minus overhead |
| T1-15 | M | Disconnected guest | No path to 10.64.0.1 |
| T1-R1 | | Resources (E7): one 86Box + VM idle/active CPU, RAM, disk | Recorded; within budget |

## Phase 2 (outline — detailed at G1)
T2-01 DNS via IPCP DNS · T2-02 homepage via R1 (captures) · T2-03 no NAT (source 10.64.1.10) · T2-04 R1 down breaks service · T2-05/06 isolation & disconnected · T2-07 regression · **T2-N** full isolation suite (IPv4+IPv6) after Docker/GNS3 install, restart, VM reboot, topology change, checkpoint restore, with ruleset/route/sysctl diffs (E6) — **mandatory** · T2-08 (optional 2b) R1 swapped to IOS, T2-01..07 re-pass.

## Phase 3 — modem authenticity (86Box dev build, see `phase-3-approval.md`)
T1-N on every new 86Box build, with `ATDT0000` and `ATDT000000000000` added — **mandatory** · T3-01 audio matches call state (`ATM1` sounds, `ATM0` silent) · T3-02 CONNECT before LCP; CHAP/IPCP still pass · T3-03 per-machine baud 33600 → `CONNECT 33600`, throughput ±10 % (T1-11 method) · T3-04..06 optional V.90 shaping (±10 % each way, no retransmit storm, no leaked IFB).

## Phase 6 — ISP services (see `phase-6-approval.md`)
T6-01 IE portal/search/~dialtest · T6-02 FTP put into public_html, served by nginx · T6-03 mail dialtest→retrouser, POP3 fetch · T6-04 no relay (RCPT example.com rejected, nothing queued) · T6-05 NNTP list/post/read `retronet.test` · T6-06 IRC `#retronet` between two clients · T6-07 service containers have no egress · T6-N isolation re-run after install and topology rebuild · T6-R regression (CHAP call, NAS page, T2-01/02).

## Phase 4 — more subscribers (see `phase-4-approval.md`)
T4-N isolation after the pppd install window and the hunt-group deploy · T4-01 4 scripted clients at once, unique 10.64.1.10–13, each pings 10.64.0.1 · T4-02 5th call: `retro-lease` logs "all lines busy", no 5th pppd · T4-03 `kill -9`, client EOF and wrong password each free the lease; freed address reused · T4-04 20 cycles leave no locks, pppd or `ppp*` · T4-05 two Win98 guests online together, distinct addresses in the nginx log · T4-06 E7 host cost with 2 guests. Runner: `tests/t4_lines.sh all` (in the VM, sudo).

## Phase 10 — NOC (see `phase-10-approval.md`)
T10-N isolation (noc and retrolab egress blocked; host listeners on 127.0.0.1 only; paced T1-N) · T10-01 Nagios steady state, WWW outage CRITICAL ≤ 2 intervals, recovery · T10-02 MRTG lines-in-use reaches 4, traffic graphed · T10-03 CHAP + retro-lease lines on noc within 10 s · T10-04 customer created in the web app dials in, gets mail, has a ~user page · T10-05 disable rejects the next login; kick ends the call, frees the lease · T10-06 who's online matches 4 sessions and leases · T10-07 billing hours = sum of radacct; invoice renders · T10-08 an R1 change shows as a git diff · T10-09 subscriber to 10.99.0.0/24 and 10.65.1.0/24 blocked · T10-10 subscriber is the top talker. Runners: `tests/t10.py EVIDENCE_DIR` (host), `tests/t10_web.py pages`.

## Phase 7 — numbers, BUSY, BBS (see `phase-7-approval.md`)
T7-N T1-N with the 5-port sandbox, 13 dials incl. `127.0.0.1:5402/5404/5500` denied · T7-01 5550142 → PPP, 5550171 → BBS menu in HyperTerminal · T7-02 `ATDT5550199` → modem BUSY, CDR busy · T7-03 5th call with 4 lines up → BUSY, DUN error 676 · T7-04 BBS without PPP: sign up, read, post, ZMODEM download, hang up; no pppd · T7-05 5550143: PPP up, intact but slower pages, FCS errors, seeded relay · T7-06 one CDR per call (connected, busy, auth_fail), duration ±2 s · T7-07 killing the BBS or the noise relay leaves no orphans or leases. Runners: `labctl test t7` (`tests/t7_lines.sh` + `tests/t7_bbs_client.py`, in the VM), `tests/t7_guest.py MACHINE EVIDENCE` (Win98).

## Phase 9 — two ISPs and a transit (see `phase-9-approval.md`)
T9-N T1-N plus egress from every new container · T9-01 sessions Established, exactly the three aggregates everywhere · T9-02 each ISP's subscriber resolves and loads the other's home page · T9-03 withdraw breaks ISP1 → ISP2 within the timers, re-announce restores · T9-04 `isp2` routes only via its uplink, no cross-namespace peers · T9-05 root delegation, NXDOMAIN outside `.test` · T9-06 192.0.2.0/24 stopped by R2's out filter and by T1's in filter · T9-07 T1–R2 delay raises RTT · T9-R T4, T7, mail. Runner: `labctl test t9` (`tests/t9.sh`, in the VM).

## Phase 11 — further ideas (see `phase-11-roadmap.md`, results in `phase-11-report.md`)
T11-1a/b per-plan speed (v90 48k/31.2k, v34 33.6k) ±10 %, few retransmits · T11-1c lab unshaped · T11-1d no leaked ifb after 20 calls, kill -9, auth failure · T11-8-r1/dns/www/radius/modems HARD alert ≤ 180 s, subscriber impact, recovery ≤ 300 s · T11-2 signup guest limited to the signup page, validation, customer created and dials in, guest set cleaned · T11-12 wallboard renders · T11-3 shell login, tools, backend/NOC closed · T11-9 abuse complaints become NOC tickets linked to the spamming customer · T11-4 (= T2-08 for ISP2) E8 boot/Idle-PC/forwarding on dynamips, and T9-01..06 + T9-N pass with R2 as IOS · T11-5 Windows 3.1 + Trumpet dials, CHAP, NAS ping, DNS + ICMP on pppN, CDR connected · T11-5L Slackware 7.1 / Debian 2.2 / Red Hat 6.2 dial, ping www, page in lynx and on the KDE/GNOME desktop, CDR connected · T11-11 Red Hat 6.2 Apache serves www.bluewave.test from the QEMU node, T9-01..06 + T9-N (WWW2 QEMU: `-net none`, loopback tunnel only), a dial-up subscriber loads it · T11-6 period apps: `win98-apps.py install` finds all four installed and lab-configured (COM1), then over a real call Netscape 4.03 loads the portal, mIRC joins irc.retronet.test, Eudora sends itself mail by SMTP and fetches it by POP3, WS_FTP lists ftp.retronet.test · T11-10 web cache: CACHE serves harvested 1998-2000 pages through its :8080 proxy and Netscape renders them over dial-up, missing pages get the not-cached page, `*.test` sites pass through, CACHE can't reach anything outside the lab. Runners: `labctl test t11`, `labctl drill all DIR`, `labctl test t11-signup`, `labctl test t11-shell`, `labctl test t11-abuse`, `tests/t11_win31.py MACHINE EVIDENCE_DIR` (T11-5), `tests/t11_6_online.py MACHINE EVIDENCE_DIR` (T11-6 online; T11-6 offline is `tools/win98-apps.py install`; T11-5L follows `docs/runbooks/linux-subscribers.md`).

## Later phases
Phase 10 results: `phase-10-report.md`. Phase 5 (RADIUS): catalogue in `phase-5-approval.md`, runners `tests/t5_aaa.sh` (NAS) and `tests/t5_06.py` (host); results in `phase-5-report.md`. Phase 7 results: `phase-7-report.md`. Phase 9 results: `phase-9-report.md`. Drafted catalogues: T8 in `phase-8-approval.md`, T9 in `phase-9-approval.md`, T10 in `phase-10-approval.md`. Earlier outline: T5 AAA, T6 services + egress, T9 BGP withdraw breaks cross-ISP traffic.

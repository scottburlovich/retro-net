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

## 11.4 IOS on Dynamips (Phase 2b / E8, Phase 9 branch) — passed, with the JIT off
This was wrongly listed as waiting for media in the first closeout: the owner's image was already in `retro-net-media` (`Cisco 2600.zip`, recorded in research.md).

E8 (`T11-4-20261208/`):
- **Build:** dynamips v0.2.26 (pinned tag) built in an install window, first with the new arm64 JIT. Window closed: egress blocked again.
- **JIT:** segfault (exit 139) a second after the simulation starts (`e8-jit-segfault.txt`). With `-j` the image boots (`e8-nojit.txt`: IOS 12.4(15)T14, Cisco 2621XM, 117 MB RSS). GNS3 runs dynamips in hypervisor mode, where the JIT is always on, so the lab build is `DYNAMIPS_ARCH=nojit` (second window, `build-nojit.log`).
- **Idle-PC:** without one, an idle router takes 100 % of a core. dynamips' console hot-PC list (`e8-idlepc-proposals.txt`) gave the candidates; 0x8028043c and 0x80280a88 both bring it to 16–17 % (`e8-idlepc-trials.txt`); top shows about 10 % in GNS3.
- **Forwarding:** at least 16 Mbit/s through R2 (10 MiB WWW2 → ISP2 NAS) and 16–72 ms ping (`e8-forwarding.txt`). That is far above 56k lines; the interpreter's jitter is visible but harmless.

R2 swap and tests:
- `labctl topology up` retired the FRR R2 (stopped, unlinked, renamed `R2-retired`) and added the IOS R2 on the same three links, with the 40 ms backbone filter (`topology-up.log`). BGP to T1 came up at once (`r2-first-look.txt`).
- T9 with IOS R2 (`t9-ios-r2.txt`, `t906-ios-rerun.txt`, clean full run `t9-ios-r2-final.txt`; regressions `t4-`, `t7-`, `t6-regression.txt`, NAS play changed=0): T9-01..05 and T9-N passed first time. T9-06 failed once because IOS waits 30 s between eBGP updates; with 40 s waits it passed. T9-N for R2: no default route, pings to 1.1.1.1 and the QEMU host fail.

Findings:
- dynamips 0.2.26's arm64 PPC32 JIT crashes on this image (Discrepancy 17 in research.md). Not reported upstream yet.
- dynamips builds its instruction lookup tables (about a minute) on first start; the console isn't up until then.
- The dynamips build packages were purged afterwards, and `libpcap-dev`, which the role had kept since Phase 2, went with them. Runtime libraries are still there; the role's package list puts `libpcap-dev` back at the next install window.
- The Ansible install-window role now builds the same nojit dynamips from the pinned tag.

## 11.5 More subscriber OSes (D22)
Owner media and approval: the owner's Windows 3.1 / MS-DOS 6.22 / Trumpet Winsock 3.0 floppy archives, plus Debian 2.2r0 and Slackware 7.1 downloaded with approval. Red Hat 6.2 from the owner's 3-CD set.

Windows 3.1 + Trumpet Winsock 3.0 (`tools/win31-build.py`, `tests/t11_win31.py`):
- The build needs no human input, about 188 s from an empty disk: BIOS, DOS Setup (3 disks), Windows Express Setup (6 disks), then Trumpet from a folder floppy. TRUMPWSK.INI is read back over COM1 to check it (`T11-5-20261208/build/`). Two earlier attempts failed: the floppy was ejected too early, and on a fresh first run Trumpet's Registration dialog took keystrokes. Both are kept as `build-fail1/2`. The screenshots from fail2 showed password characters and were moved to `local/secrets/redacted-evidence/`.
- T11-5 (`T11-5-20261208/run/`): Trumpet dials 5550142 with MD5-CHAP and gets 10.64.1.10. The NAS pings the guest 5/5 at about 99 ms. TRUMPING sends a DNS query and 4 echo requests, seen on the NAS's pppN. Bye hangs up. CDR: 74 s, connected.

Linux desktops (`tools/linux-build.py`, `docs/runbooks/linux-subscribers.md`; `T11-5L-20261208/`):
- Slackware 7.1 + KDE 1.1.2: `dialup` gets 10.64.1.10; ping www 4/4 at about 20 ms; lynx shows the home page. KDE's kfm renders www.retronet.test as user dial (`slack/kfm-www.png`). CDR 77.5 s, connected.
- Debian 2.2 + GNOME 1.0 / Enlightenment: CD1 doesn't boot on this BIOS (2.88 MB emulation, Discrepancy 18), so the install boots the CD's 1.44 MB rescue/root images. Base comes from CD1, GNOME/X/Dialup tasks from CD1+CD2. `dpkg --audit` is clean after base-config's retry. User dial dials (pppd setuid, group dip): 10.64.1.10; ping 4/4 at 22.4 ms average; lynx shows the home page. The GNOME desktop shows the page in a gnome-terminal (`deb/gnome-www.png`). CDR 228 s, connected.
- Red Hat 6.2 + KDE 1.1.2 (owner 3-CD set; Red Hat's archive is unreachable and two earlier owner ISOs were unusable, Discrepancy 19): booted CD1's `images/boot.img`, text install, KDE Workstation class. User dial dials: 10.64.1.10; ping 4/4 at 27.4 ms average; lynx shows the home page. KDE's kfm renders the page (`rh/kfm-www.png`). X must start from a console login (PAM console ownership). CDR 292.6 s, connected.

Findings: Trumpet's demo lock and its mouse-only licence dialog (Discrepancy 20); COMM.DRV tops out at 19200; Slackware's installed system can't read the virtual floppy, so setup files go on a virtual CD; the Debian console blanks after 10 minutes; leaving a held guest unpaced for longer than LCP echo allows drops the call (redial needed).

## 11.6 Period apps (D24) — passed
- **Media:** the owner's Netscape Communicator 4.03 CD, Eudora Pro 2.1.2 floppies, WS_FTP LE and mIRC 5.91 archives (`media-sha256.txt`). The owner accepted the licences, so the automation accepts them.
- **Build:** `tools/win98-apps.py stage` makes a 19 MiB CD and `install` does the rest offline on a clone of `win98-e2e` in about 10 minutes. COM1 reports all four apps, Netscape's lab home page and mail/news servers, and the WS_FTP RetroNet profile (`build/com1.txt`, `build/*.png`).
- **Online** (`online/`, `tests/t11_6_online.py`, guest unheld at normal speed): one 3.3-minute call (10.64.1.10, no LCP echo timeouts). Netscape 4.03 loads the RetroNet portal (WWW log: `Mozilla/4.03 [en] (Win95; I)`). mIRC joins #retronet on irc.retronet.test as retro98. Eudora sends itself mail over SMTP and fetches it by POP3 (dovecot: `retr=1`). WS_FTP logs in to ftp.retronet.test and lists `public_html` (`servers.txt`).
- **Three fixes on the way:**
  - unbound returned the `ftp.retronet.test` CNAME without the A record and Win98 doesn't follow it, so the name is now an A record (Discrepancy 22).
  - Netscape's SETUP.EXE returns before InstallShield finishes, so the batch waits for the Start-menu folder setup creates last.
  - COMMAND.COM cuts batch lines at 127 characters (Discrepancy 23).
- **Held guests and dial-up:** my first hand test ran the guest held and paused it between steps, so pppd dropped the call on LCP echo. Stepping it tightly also ran its clock at over 200 %. Online tests now always launch unheld.
- **Third-party login in the mIRC archive:** the archive came from someone's installed copy, and its MIRC.INI held their nick, address and IRC services login. Staging writes lab sections in their place, so none of it reaches the guest, the evidence or git.

## 11.7 Game servers — not tested (owner: "Skip 11.7 for now"; the media folder has texture WADs but no Quake pak0.pak)

## 11.10 RetroNet Web Cache (D25) — passed
- **Harvest** (`harvest.log`, host only, once): 271 Wayback `id_` requests over about 60 minutes (one at a time, at least 6 s apart; Wayback's own response time set the pace, about 4 a minute). That gave 202 captures from 10 of the 12 listed sites, 860 KB of WARC. Amazon's nearest capture to 1999-06-15 is from 2013, and whitehouse.gov returned nothing, so both are left out. Many images were never archived ("miss" lines).
- **Replay:** `archive.py tree` writes 249 files, and the new ISP1 node CACHE (pinned nginx, 10.65.0.8, SW1 port 7) serves them through a proxy on :8080. Every site answers with its period title (`replay.txt`). Missing pages get the "Not in the RetroNet Web Cache" page, and `*.test` sites pass through. The index at http://cache.retronet.test/ lists the 10 sites with capture dates (1999-04-27 to 2000-08-15).
- **Over dial-up** (`online/`, `online-cnn/`, `online-full/`, `tests/t11_10_online.py`, guest unheld): win98-apps runs `D:\PROXY.BAT` (proxy prefs), dials, and Netscape 4.03 shows Yahoo (May 1999), Slashdot (April 1999), CNN (August 2000), the cache index Space Jam (`jam.htm`), the cache index and the lab portals of both ISPs. www.google.com gets the not-cached page.
- **Netscape quirk:** CNN's never-archived `main.js`, and Space Jam's ad script and the malformed request its ad markup produced, came back as nginx's error pages, and Netscape 4 showed each in place of the page. Only page-like misses get the not-cached page now; anything else comes back empty (Discrepancy 24). Captures split between `www.x` and `x` are found under either name. Space Jam (April 1999) then renders (`online-final/`). One Slashdot ad layer still shows the not-cached box inline.
- **Containment** (`cache-egress.txt`): CACHE has no route out, outside names are NXDOMAIN, and a proxy request for a non-lab host gets the 404 page. T1-N re-run passed (`T11-10N-20261209/`).
- New builds get the proxy from `POST.BAT` (it calls `PROXY.BAT`); this machine got it from the test.

## 11.11 Historic server OS (brief Branch D, D23) — passed
- **Server:** Red Hat 6.2 "Server System" installed from the owner's CD1 in a modem-less 86Box machine (no NIC), then `setup.sh` from a virtual CD (`isp/gns3/isp2/www-rh62/`). The disk was converted to qcow2 and runs as the GNS3 QEMU node `WWW2` (10.67.0.80) on ISP2's SW3. The Docker nginx WWW2 is kept, stopped and unlinked, as `WWW2-retired`.
- **QEMU in the VM:** one install window (`window-open.log`, `window-setup.log`, `window-close.log`: VM egress blocked again). TCG only; `-cpu pentium`, 64 MB. Standalone boot test first (snapshot, no NIC): login prompt within 4 minutes (`qemu-standalone-boot.png`).
- **Three problems on the way:** GNS3 attached the disk with no device until `hda_disk_interface: ide` (the BIOS fell through to iPXE); ne2k-pci and then pcnet32 dropped the unpadded short frames QEMU delivers, so ARP never completed (Discrepancy 21). The fix is the RTL8139 NIC. `setup.sh` now replaces the alias, the master was re-run and reconverted, and the old base and overlay were moved aside. QEMU's fallback VNC on 127.0.0.1:5900 was turned off with `-display none`. My early HTTP wait loops also used `curl`, which the VM doesn't have, so they always ran to their timeout; later checks use bash `/dev/tcp`.
- **Result:** from a fresh overlay, the first HTTP reply comes 51 s after the node starts (`http-clean-base.txt`). `Server: Apache/1.3.12 (Unix) (Red Hat/Linux) PHP/3.0.15 mod_perl/1.21`, title "BlueWave Internet". Ping from DNS2 10/10 at 0.7 ms.
- **T9** (`t9.txt`): T9-01..06 passed, with T9-02 loading the page from the Red Hat server. T9-N passed: WWW2's QEMU has `-net none`, a single loopback UDP netdev and no non-loopback sockets.
- **End to end** (`e2e/`): the Red Hat 6.2 KDE subscriber dialed RetroNet (10.64.1.10), pinged www.bluewave.test 3/3 at 160 ms average (modem, plus the 40 ms backbone delay), and lynx shows the BlueWave page and the Apache header. CDR 42.4 s, connected.
- **Resources:** QEMU idle 5.5 % of one core, 169 MB RSS; base image 425 MB, overlay 14 MB; VM disk 5.7 of 14 GB (`resources.txt`).
- The installer's default services are kept as a 2000 server would have had them (inetd with telnet/ftp/finger, sendmail, linuxconf). Inside the lab only, root password synthetic.

## Closeout
| Item | Result |
|---|---|
| 11.1 speed per plan | passed (T11-1a..d) |
| 11.8 outage drills | passed (T11-8 r1, dns, www, radius, modems) |
| 11.2 online signup | passed (T11-2) |
| 11.12 NOC wallboard | passed (T11-12) |
| 11.3 shell accounts | passed (T11-3) |
| 11.9 abuse desk | passed (T11-9) |
| 11.4 IOS on Dynamips | passed: E8, T9 with IOS R2 (JIT off, see 11.4) |
| 11.5 more subscriber OSes | passed: Windows 3.1 + Trumpet (T11-5), Slackware 7.1 KDE, Debian 2.2 GNOME and Red Hat 6.2 KDE (T11-5L) |
| 11.11 historic server OS | passed: Red Hat 6.2 Apache is ISP2's www on QEMU; T9-01..06 + T9-N, end to end from the Red Hat subscriber (`T11-11-20261208/`) |
| 11.6 period apps | passed: four apps built unattended, all work over dial-up (`T11-6-20261209/`) |
| 11.7 game servers | not tested: owner skipped (no Quake data) |
| 11.10 web cache | passed: 10 period sites harvested once from Wayback, replayed offline by CACHE, browsed in Netscape 4.03 over dial-up (`T11-10-20261209/`) |
| T1-N isolation (after 11.6/11.10: ftp A record, CACHE node) | passed: 13/13 dials, 9/9 sandbox denies, 0 packets out; VM egress blocked (`T11-10N-20261209/`) |
| T1-N isolation (after the install window, gns3server restart, phonebook change) | passed: 13/13 dials, 9/9 sandbox denies, 0 packets out; VM egress blocked; lab listeners loopback only (`T11-N-20261208/`) |
| T1-N isolation (after 11.5: three new subscriber machines) | passed: 13/13 dials, 9/9 sandbox denies, 0 packets out; VM egress blocked (`T11-5N-20261208/`) |
| T1-N isolation (after Red Hat 6.2) | passed: 13/13 dials, 9/9 sandbox denies, 0 packets out (`T11-5N2-20261208/`) |
| T1-N isolation (after 11.11: install window, gns3server config, QEMU node) | passed: 13/13 dials, 9/9 sandbox denies, 0 packets out; VM egress blocked (`T11-11N-20261208/`) |
| Regression | passed: T4-01..04, T7-04s..07, T9-01..06 + T9-N, T6-01..06 (`T11-R-20261208/`). NAS play second run changed=0 |
| Resources | VM 2 vCPU, 1011/2965 MB used, load 0.73; VM disk 4.5 of 14 GB; SHELL 1.4 MB, NEWS 21 MB, MAIL 20 MB; host 114 GiB free |

Known limits: reloading nftables empties `signup_guests` (guests already online keep full access until they redial; the 20-minute timeout is only a backstop for stale entries); traffic generators run on demand only.

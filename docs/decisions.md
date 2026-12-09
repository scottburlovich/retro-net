# Decisions (short ADRs)

Format: decision · why (evidence in `research.md`) · consequence/rollback. All approved by owner at G0 on 2026-12-04.

## D1 — NAS in one arm64 Debian 13 VM `retrolab` (UTM, QEMU backend + HVF) · Accepted (G0, 2026-12-04)
- Why: pppd needs Linux, the host is Apple Silicon, owner chose UTM. Emulated VLAN + port forwarding exist only in the QEMU backend.
- Start at 2 vCPU / 1.5 GB / 16 GB qcow2. Resize from measurements.
- Phase 2 adds gns3server + Docker to the same VM. If that turns out too tangled, split into a second VM.
- Bundle at `~/RetroLab/vms/retrolab.utm`, built by `infrastructure/host/make-retrolab-utm.py` (UTM 4.5.3 scripting can't add a display or port forwards; the container blocks file access).
- Rollback: restore an APFS-clone checkpoint (D8).

## D2 — Transport = host `127.0.0.1:5401` → UTM hostfwd → VM socat → `pppd notty` · Accepted (G0, 2026-12-04)
- VM NIC: **Emulated VLAN with "Isolate Guest from Host" on** (= QEMU `restrict=on`, no guest egress). Port forward host address **typed as `127.0.0.1`**: a blank field binds 0.0.0.0.
- socat (candidate, validated in E3): `socat -dd -lf /var/log/retro-isp/socat-line1.log TCP-LISTEN:5401,bind=10.0.2.15,fork,max-children=1,backlog=1 EXEC:"/usr/sbin/pppd call retro-line"`, run as root by a systemd service.
- pppd: `notty` (implies `local`, `nodetach`, no lock). `nopersist` kept as documentation. `noctty` does not exist.
- socat stays unless a test shows a need for systemd socket activation.
- Rejected: socat `pty,rawer`. Debian's `modem`/`lock`/`crtscts` defaults would then apply, and hangup becomes fragile.

## D3 — Host isolation of 86Box: fail-closed `sandbox-exec` launcher · Accepted (G0, 2026-12-04) (pending E1)
- Profile: `(allow default)(deny network*)(allow network-outbound (remote ip "localhost:5401"))`, plus the unix sockets the app needs (found in E1). No `network-bind`/`network-inbound`, so the dial-in listener is blocked as well. No DNS.
- 2026-12-06 (T1-N04 run 1): the unix-socket allow let hostname dials resolve via mDNSResponder, sending the queried name out to the LAN resolver. The profile now denies `/private/var/run/mDNSResponder` and `/var/run/mDNSResponder`, and the launcher self-test refuses to start if `gethostbyname` succeeds under the profile.
- The launcher refuses to start 86Box if `sandbox-exec` is missing, the profile is missing or its checksum doesn't match, or its self-test fails. The self-test runs the profile with `nc`: connecting to `127.0.0.1:5402` and `1.1.1.1:80` must fail.
- 86Box config: dial-in listen port 0, Telnet off, no NIC.
- Limitation: `localhost:5401` is the only reachable endpoint, so nothing but the UTM forward may listen there. Test T1-N06 checks this.
- Fallbacks in order: pf anchor with destination + port; LuLu per-app rules; 86Box inside a restricted arm64 Linux VM. Never filter on port alone.

## D4 — 86Box pin v6.0 (universal macOS build); nightly only for Phase 1b/3 · Accepted (G0, 2026-12-04)
- Why: v6.0 is the latest release. Sounds and PPP server are master-only.
- The installed 4.0 is moved aside, not deleted. Phase 1b uses a separate nightly app copy and an APFS-cloned machine.

## D5 — pppd options baseline (candidate, validated in E3/E5) · Accepted (G0, 2026-12-04)
`/etc/ppp/peers/retro-line`:
```text
notty
nopersist
require-chap         # default since 2026-12-06; PAP was used first (T1-04)
refuse-eap
name retronas
10.64.0.1:10.64.1.10
noipv6
nodefaultroute
noproxyarp
noccp                # Win98 MPPC/STAC unsupported
asyncmap 0
lcp-echo-interval 10
lcp-echo-failure 3
idle 1800
maxconnect 14400
debug
logfile /var/log/retro-isp/ppp-line1.log
ipparam isp1-line1
# record /var/log/retro-isp/line1.rec   ← diagnostic runs only
```
- Never `noauth`. Credentials: synthetic `dialtest` user with a generated password in `local/secrets/`. Only `*.example` files are committed.

## D6 — GNS3 server 2.2.62 (pipx) on arm64 Linux; GUI 2.2.62 macOS (Apple Silicon) · Accepted (G0, 2026-12-04) (Phase 2)
- `[Server] host = <mgmt addr>`, `allow_remote_console = False`.
- UDP tunnel ports always bind 0.0.0.0, so firewall them on non-mgmt interfaces.
- Restricted Docker daemon config (`iptables/ip6tables/ip-forward:false`, `bridge:none`, `ipv6:false`): **validated in E6 (2026-12-06)**. GNS3 Docker nodes work via ubridge TAPs, with no firewall/bridge/forwarding changes. Requires a static busybox (`busybox-static`).

## D7 — Routers: FRR 10.7.1 container (arm64) for R1; IOS optional Phase 2b · Accepted (G0, 2026-12-04)
- 2b uses one owner IOS image on dynamips ≥0.2.26 (arm64 JIT), built from source with approval.
- Never blocks G2. No x86 appliances.
- Image choice: GNS3-recommended IOS images (e.g. c2600 12.4(15)T14) are preferred over strict period-correct 12.0–12.2 releases (owner, 2026-12-04).

## D8 — Checkpoints = APFS clones; storage limits · Accepted (G0, 2026-12-04)
- Checkpoint (all machines stopped): `cp -c -R` of the `.utm` bundle and the 86Box machine dir into `~/RetroLab/checkpoints/<name>/`, plus a git tag.
- Restore: move the live copy to `…/displaced/<timestamp>`, then clone the checkpoint back. Nothing is deleted without owner approval.
- Limits: lab ≤ 20 GiB through Phase 2 (CoW growth measured with `du` at each gate). The guard refuses image or checkpoint creation below 100 GiB free (currently 141 GiB). Retention: last 3 + gate checkpoints.

## D9 — Address / number plan · Accepted (G0, 2026-12-04)
- Brief §6 unchanged, **except transport**: no 10.98.0.0/24. Transport = host loopback → VM slirp NIC 10.0.2.15.
- Management (Phase 2 GNS3 API/console) = additional hostfwd on `127.0.0.1` (e.g. 3080 and a console range), bound to loopback only.
- Phonebook key `5550142` (no hyphens). DUN dials exactly `5550142` with "Use area code and Dialing Properties" unticked.

## D10 — pppd version: accept Debian 13 ppp 2.5.2 for Phase 1 · Accepted (G0, 2026-12-04): keep 2.5.2
- Facts: 2.5.2 has open remote CVEs (CVE-2026-75883, -85495); the fixes are in ≥2.5.4.
- Recommendation: accept for Phase 1. The only peer able to reach pppd is our own Win98 guest, through a loopback-only forward from a sandboxed process.
- Revisit before Phase 4 (more guests) by building 2.5.5 from source in the VM, or by a Debian security update if one lands.
- Alternative: build 2.5.5 now (adds an approval-gated build step to Phase 1).
- **Revisited (Phase 4, 2026-12-06): pppd 2.5.5 from source.** Debian had no ppp update. Upstream `ppp-2.5.5.tar.gz` from download.samba.org, SHA-256 `0ebbcfef…79aa5`, good signature by Paul Mackerras (primary DE8E01561D8276A4DBFAEFCC040F1D49EC9DBB8C). Built in the VM into `/usr/local` (`--sysconfdir=/etc`); Debian's `/usr/sbin/pppd` diverted to `/usr/sbin/pppd.debian`, symlink to the local build. Both CVEs above are fixed (≥2.5.4). Build-only `libssl-dev pkg-config` purged. Evidence `T4-20261207/ppp-2.5.5-install.log`. Inverse: `rm /usr/sbin/pppd && dpkg-divert --local --rename --remove /usr/sbin/pppd`, then delete the `/usr/local` files listed in the install log.

## D11 — VM install window · Accepted (G0, 2026-12-04)
- During OS install and `apt`, the VM NIC has Isolate **off** (slirp NAT egress).
- Afterwards Isolate is switched **on** and E4/T1-N07 prove there is no egress before anything else happens.
- Any later package install reopens the window explicitly and re-runs the isolation suite.

## D12 — Provisioning: Ansible + `labctl`; no Terraform/Packer · Proposed (2026-12-06, `phase-8-approval.md`)
- ansible-core 2.21.6 and its collections are already on the host. `--check --diff` serves as the dry-run.
- No Terraform UTM provider was found, and GNS3 is built through its own API. Packer would need a host QEMU install (`tests/evidence/DRAFT-P5-11-20261207/tooling-packages.txt`).
- Win98 installs unattended via `MSBATCH.INF`, driven by the 86Box automation Unix socket on a local `AUTOMATION=ON` build. Never TCP, never `--automation-allow-remote`.

## D13 — NOC stack: period tools in current versions + a Django app · Accepted (owner, 2026-12-07; built in Phase 10)
- Nagios, MRTG, SmokePing, net-snmp, rsyslog, nfdump/softflowd, RANCID: Debian 13 arm64 packages.
- Customers, billing and tickets: Django 4.2 LTS (Debian) on the Phase 5 PostgreSQL.
- Runs in a separate isolated `noc` VM, reached only on `127.0.0.1:8098`. Amended from 8080: Docker Desktop holds 8080 on this host, and QEMU won't start with a taken forward port.
- MRTG samples every 5 minutes: shorter intervals need rrdtool, which isn't installed.
- One staff login: nginx `auth_request` asks Django before serving Nagios, MRTG, SmokePing or gitweb.

## D14 — Management network 10.99.0.0/24 over a QEMU loopback socket link; NAS is the policy point · Accepted (owner, 2026-12-07; built in Phase 10)
- No host-only or bridged interfaces.
- Subscribers can never reach `10.99.0.0/24` or the backend LAN `10.65.1.0/24`. The NAS forward chain enforces this, and T5-07/T10-09 test it.
- Amended: the link is a connectionless UDP socket netdev (`udp=127.0.0.1:5601,localaddr=127.0.0.1:5600` and the mirror), not `listen=`/`connect=` TCP. Either VM can start or restart first. Host listeners: UDP 5600/5601 on 127.0.0.1 only.

## D15 — Telephone numbers: phonebook ports + a local 86Box BUSY patch; Synchronet BBS · Accepted (owner approval `phase-7-approval.md`, built in Phase 7, 2026-12-07; BBS amended the same day)
- Branch A (phonebook + port per number) was enough; no exchange process. Each number is a socat listener on the NAS behind its own `127.0.0.1` hostfwd; the sandbox and launcher allow exactly 5401, 5403, 5411, 5471, 5499.
- E7-1 (code, `86Box b0d8a70 src/network/net_modem.c`): a far end that closes during ringback was only noticed after CONNECT, so callers saw CONNECT then NO CARRIER. Local patch `tools/modem-busy/busy.patch`: while the call is in progress, a peeked EOF (`MSG_PEEK`, nothing consumed) ends it with `BUSY` and the busy tone. Built into `86Box-local-auto`; the previous app is kept as `86Box-local-auto-p10`.
- E7-2 (amended): the BBS is **Synchronet 3.21e** (tag `sbbs321e`, commit d2a6dcb2), the approval's preferred option. The owner chose it over the first build's Python BBS (`isp/bbs/retro-bbs`, kept installed as the inverse).
  - Source-built in `/sbbs` as user `sbbs` during an install window (`install-sbbs.mk`, `NO_X NO_GTK NOCAP`). The build-only packages are purged afterwards; the runtime libraries are marked manual.
  - Every Synchronet server binds 127.0.0.1. Only the terminal server runs: Telnet on 2323, one node. Mail, FTP, Web and Services are off. The unit allows only localhost addresses.
  - Its terminal server negotiates telnet first (wiki.synchro.net `server:terminal`), so the modem line doesn't connect to it directly. `retro-sbbs-line` (as `sbbs`, under `retro-cdr`) is the telnet client between them: BINARY, SGA, terminal type ANSI, 80x24, 33600. No telnet byte reaches the caller. It waits for the caller's first Enter, holds a single-node lock (a second caller gets BUSY) and reports the node's user to the CDR.
  - `sbbs-setup` (idempotent, from the NAS play) sets the system name, sysop and new-user questions (alias, real name, location). The first account is `NightOwl`, level 90, so no caller becomes sysop. Names containing "sysop" are banned by `text/name.can`. It also adds the RetroNet files to the TEXT directory.
  - Inverse: put back `retro-bbs.service`'s Python EXEC (it is in the unit's comment), disable `sbbs`, and restore checkpoint `p7-final` to remove `/sbbs`.
- Busy outcomes (busy number, full hunt group, occupied BBS node) all hang up before CONNECT. Call records come from one wrapper, `retro-cdr`, on every number.


## D16 — Multi-ISP: one GNS3 project, per-ISP NAS namespace, Unbound root, local CHAP for ISP2 · Accepted (owner approval `phase-9-approval.md`, built in Phase 9, 2026-12-07)
- **One shared GNS3 project.** `build-isp1.py` adds T1, ROOT, R2, SW3, DNS2, WWW2 and Cloud-NAS2 to the existing project instead of separate `build-isp2.py`/`build-transit.py` projects. Its `up` became a reconcile: it adds missing nodes and links, resizes adapters and rewrites only changed node files. It never deletes, so the RADIUS/NOC database survives. Inverse: delete the new nodes in GNS3, or restore `p7-sbbs`.
- **No install window.** Every new node reuses an image already pinned: `retro-r1:1` (FRR 10.7.1) for T1 and R2, `retro-dns:1` (Unbound 1.26.2) for ROOT and DNS2, `retro-www:1` for WWW2, the FRR digest for SW3. The `.test` root is Unbound with an `auth-zone "."`, not NSD. It gives proper referrals and recurses for nobody (`do-not-query-address: 0.0.0.0/0`). Memory stayed at 3072 MB.
- **Per-ISP NAS namespace.** ISP2's lines run `retro-lease isp2` inside netns `isp2` (`nas0` 10.66.0.1, pool 10.66.1.10–11, uplink veth `isp2-up` → `br-isp2-up` → R2) with its own nftables table. ISP1 stays in the root namespace. No route leaks between them except through the routers.
- **ISP2 accounts are local CHAP** (`/etc/ppp/chap-secrets`, server `bluewave`, from `tools/isp2-seed.py`), not a second `retro-aaa`. ISP1's pppd uses the RADIUS plugin and ignores the file. ISP2 has no MAIL node.
- **eBGP policy:** every session has explicit in and out prefix-lists that allow only the lab aggregates. FRR enforces RFC 8212 (`bgp ebgp-requires-policy`), so a peer with no out policy is sent nothing; T9-06 swaps in a temporary permit-all list instead of removing the filter.
- **Link filter:** T1–R2 has a GNS3 delay filter of 40 ms (`FILTERS` in `build-isp1.py`, applied by the reconcile). ubridge delays each direction, so the RTT rises by about 80 ms.

## D17 — Phase 11.1 speed profiles: RADIUS Filter-Id + tc at ip-up · Accepted (owner: "All phases including 11's additional ideas approved"; built 2026-12-08)
- The plan's RADIUS reply sets `Filter-Id` (a standard attribute already in pppd's dictionary): `unlimited` = `v90`, `hobbyist` = `v34`; `lab` and `t60` stay unshaped. pppd's `radattr.so` writes the reply to `/var/run/radattr.pppN`.
- `retro-shape` (ip-up.d/ip-down.d) puts tbf on pppN egress (down) and, through an ifb named per line (`ifb-l<K>`), on pppN ingress (up). v90 = 48 000/31 200 bit/s, v34 = 33 600 both ways. ISP2 (local CHAP, no plans) is never shaped.
- Throughput simulation, not modulation: 86Box still paces the serial port at the machine's baud and reports that rate in CONNECT.
- The queue is 10 s of line rate. V.42 flow control never dropped data, so dial-up queued instead (the familiar lag). A 2–9 packet queue lost a third of an upload to slow-start overshoot.
- Cleanup: ip-down deletes the ifb. After `kill -9` (no ip-down), `retro-cdr` deletes `ifb-l<line>` when the call ends, and the next call on that line replaces a stale one.
- Inverse: remove `plugin radattr.so`, the two hooks and the Filter-Id rows; retro-cdr's delete is then a no-op.

## D18 — Phase 11.8 drills and 11.2 online signup · Accepted (owner: "All phases including 11's additional ideas approved"; built 2026-12-08)
- **Drills** (`labctl drill NAME|all EVIDENCE`, `tools/drill.py`): r1, dns, www, radius (stop the GNS3 node) and modems (scripted clients hold all 4 lines). Pass = a HARD Nagios alert within 180 s, the outage felt by a scripted subscriber (page, lookup, auth failure or BUSY), then Nagios OK and the subscriber served within 300 s of the fix. A noisy-line drill is not included: Nagios doesn't watch line quality, and T7-05 already covers the noisy number.
- **Online signup** (number 5550144): the phonebook maps it to the existing hunt group (5401), so there's no new port, forward or sandbox change. The CDR records it as 5550142.
  - The guest is user `signup` (synthetic password in `local/secrets/signup.env`, made by `tools/radius-seed.py`), plan `signup`: Filter-Id `signup`, 15-minute session, 5-minute idle.
  - `retro-shape` puts the guest's address in nft set `signup_guests`. The forward chain drops it, so the guest reaches only the NAS's own page on 10.64.0.1:80. The set entry is deleted at ip-down and by `retro-cdr` at the end of the call, and has a 20-minute timeout as a backstop.
  - The form is `/signup.html` with `cgi-bin/signup`, run as www-data (busybox httpd now drops to www-data). It validates the fields and drops a request into `/var/spool/retro-signup`. It never touches the database.
  - `retro-signup` (root, a systemd path unit) checks the request again and, in one transaction, creates the NOC customer, the account (mailbox + web space), the RADIUS password and plan, and a provisioning job. It allows at most 10 signups an hour.
  - Inverse: remove the `signup` rows from plans.sql and the seed, disable `retro-signup.path`, and drop the set and its rule.

## D19 — Phase 11.3 shell.retronet.test · Accepted (owner: "All phases including 11's additional ideas approved"; built 2026-12-08)
- New GNS3 node SHELL (`retro-shell:1`, built in an install window on the pinned Alpine digest: busybox-extras telnetd, lynx, alpine, irssi) at 10.65.0.23 on SW1 eth6. Plaintext telnet, lab only.
- Accounts: `retro-provision` gives every active web-space account the same login on the shell box (password = the RADIUS password; a `.pinerc` reading mail over IMAP). Accounts are reconciled every minute, so they come back after a container restart.
- Isolation: the node file `/etc/retro/rules.sh` adds `prohibit 10.65.1.0/24` (backend AAA/DB); shell users aren't root and can't change routes. The NOC LAN is closed by the NAS forward chain (only replies go towards 10.99.0.30). A prohibit route for it also broke Nagios's checks of the host.
- Nagios: host `shell` + service TELNET; the NAS lets the NOC reach tcp/23 on the service LAN.
- The GNS3 console/aux range grew from 5000–5019 to 5000–5039: every Docker node takes an aux port, and the 19th node found none. Consoles are off and only 5000–5009 are forwarded, so nothing new is reachable from the host.
- Inverse: delete the SHELL node in GNS3; remove the provisioning block, the Nagios host and the nftables port.

## D20 — Phase 11.9 abuse desk · Accepted (owner: "All phases including 11's additional ideas approved"; built 2026-12-08)
- Mail to `abuse@retronet.test` already ended in root's Maildir in the MAIL container (alias abuse → postmaster → root). `retro-abuse` (NAS, root, timer every minute) reads `new/`, makes one open NOC ticket with a note per message, then moves the message to `cur/`. No image change and no new listener.
- Linking: a posting-host IP in the complaint (INN's `Injection-Info`, only 10.64/10.65 addresses) and its Date are looked up in radacct; the account that held that address then gives the ticket's customer.
- Generators, all synthetic and on demand (no timer, so the news spool doesn't grow forever): `--spam N` (run inside a subscriber's netns), `--chatter N` (ordinary Usenet traffic), `--complain` (a made-up BlueWave reader mails abuse@ once per spam article).
- Inverse: disable `retro-abuse.timer` and remove the script; tickets stay as records.

## D21 — Phase 11.4 IOS on Dynamips: R2 becomes a Cisco 2621XM · Accepted (owner: "All phases including 11's additional ideas approved"; D7 build approval; built 2026-12-08)
- dynamips v0.2.26 is built from the pinned tag in an install window. Its new arm64 PPC32 JIT crashes on the owner's c2600 image, and GNS3's hypervisor mode can't switch the JIT off, so the build is `DYNAMIPS_ARCH=nojit` (interpreter). With Idle-PC 0x8028043c (found from dynamips' own hot-PC list, then checked) an idle router uses 10–17 % of one core instead of 100 %; it forwards about 16 Mbit/s, far above the dial-up lines behind it.
- ISP2's R2 is now that IOS router: same addresses, links, prefix-lists and eBGP to T1, in IOS syntax (`isp2/r2/ios-startup.cfg`), so T9 now tests FRR ↔ IOS eBGP as Phase 9's branch planned. The console is telnet on 5030 at the GNS3 host address inside the VM (not forwarded to the Mac); vty access is off. The tests drive it with `tests/ios_con.py`.
- IOS keeps its default 30 s eBGP advertisement interval, so a re-announcement takes about 31 s (FRR: about 1 s); T9-06 waits 40 s.
- The FRR R2 node is kept stopped and unlinked as `R2-retired`; `build-isp1.py` retires a node whose type changes instead of deleting it.
- Inverse: restore R2's FRR spec and links in `build-isp1.py` (git history), delete the dynamips R2 and rename `R2-retired` to R2, then `labctl topology up`; remove `/usr/local/bin/dynamips*` and the image.

## D22 — Phase 11.5 more subscriber OSes: Windows 3.1 + Trumpet, Slackware 7.1 KDE, Debian 2.2 GNOME, Red Hat 6.2 KDE · Accepted (owner: "the proper 3-CD set is there now" (Red Hat 6.2); "Windows 3.1 media already exists in the media folder, floppy images. Use that. Download a period correct red hat, slackware and debian - desktop not server with KDE (or similar)."; "use [Trumpet Winsock 3.0] instead of the trial version"; built 2026-12-08)
- Media: Windows 3.1, MS-DOS 6.22 and Trumpet Winsock 3.0 are the owner's floppy archives. Debian 2.2r0 CD1/CD2 (cdimage.debian.org archive) and the Slackware 7.1 tree (slackware.com mirrors) were downloaded with owner approval and checked against their MD5 lists. Nothing else was fetched (no abandonware sites).
- Windows 3.1 (`tools/win31-build.py`, no human input, about 3 min): 16 MB, modem at 19200 (COM.DRV's ceiling). Trumpet dials with its own LOGIN.CMD and authenticates with MD5-CHAP. Its INI stores the PPP account in an unpublished encoding, so the encoded pair was captured once from Trumpet's dialog into `local/secrets/win31-trumpet.env`. Trumpet's licence dialog is always cancelled, never accepted. Its demo notice ("demonstration has expired", guest clock 2026) is dismissed and does not stop the stack.
- Linux (`tools/linux-build.py` + `docs/runbooks/linux-subscribers.md`): same hardware as Win98 plus SB16. pppd `call retronet` with the dialtest account, setuid pppd, and a `dial` user. Debian potato has no KDE (licence dispute of the era), so it runs GNOME 1.0 + Enlightenment, as the owner's "(or similar)" allows.
- Red Hat 6.2 comes from the owner's i386 3-CD set (CD1 install, CD2 sources, CD3 docs), after Red Hat's own archive proved unreachable and the first owner ISOs were the Alpha build and a truncated copy. It installs as "KDE Workstation" (KDE 1.1.2). Its X server checks PAM console ownership, so the desktop starts from a console login as dial.
- Isolation unchanged: the new machines use the same template shape (modem only, listen 0) and the fail-closed launcher; T1-N re-run.
- Inverse: move `~/RetroLab/machines/{win31-dialup,slack71-dialup,deb22-dialup,rh62-dialup}` and their `~/RetroLab/build/*-setup` folders aside; nothing changed on the NAS or ISP side.

## D23 — Phase 11.11 historic server OS: Red Hat 6.2 is ISP2's www.bluewave.test on a GNS3 QEMU node · Accepted (owner: "All phases including 11's additional ideas approved", "Start 11.11"; built 2026-12-08)
- Media: the owner's Red Hat 6.2 i386 CD1 (as D22). Installed as "Server System" (Apache 1.3.12, PHP 3.0.15, mod_perl 1.21) in a modem-less 86Box machine (`machines/templates/linux-server.cfg.tmpl`, `~/RetroLab/machines/rh62-www`); `isp/gns3/isp2/www-rh62/setup.sh` sets 10.67.0.80/24 via 10.67.0.1, DNS 10.67.0.53, the BlueWave page, ServerName and the NIC alias.
- The 86Box VHD is converted with `qemu-img convert -f vpc -O qcow2` into `/var/lib/gns3/images/QEMU/rh62-www.qcow2` (CHS 4161/16/63 gives exactly the 86Box size; LILO is in linear mode). The node is a linked clone, so the base image stays as converted.
- Node `WWW2` (`isp/gns3/build-isp1.py`): qemu-system-i386 (TCG; GNS3 `[Qemu]` hardware acceleration off), `-cpu pentium`, 64 MB, IDE disk, one **RTL8139** NIC on SW3, no console, `-display none`. The reconcile retired the Docker nginx WWW2 as `WWW2-retired` (stopped, unlinked, kept).
- NIC choice: QEMU's UDP socket netdev passes frames shorter than 60 bytes unpadded, and Linux 2.2.14's ne2k-pci ("bogus packet size") and pcnet32 ("Runt packet") drivers drop them, so ARP never completes. The 2.2 rtl8139 driver accepts them (research.md Discrepancy 21).
- Packages: `qemu-system-x86`, `qemu-utils`, `ipxe-qemu` added to the install-window role and installed in one window (closed; VM egress blocked again).
- Isolation: the QEMU process has `-net none` and only the GNS3 loopback UDP tunnel; its monitor listens on 127.0.0.1 inside the VM. T9-N checks this; T1-N re-run.
- Inverse: in `build-isp1.py` put the Docker WWW2 spec back (git history), stop and rename the QEMU node, rename `WWW2-retired` back and relink it to SW3 port 2 (or restore checkpoint `p11-5-rh`); remove the `[Qemu]` section and the three packages in the next window; move `rh62-www.qcow2` and `~/RetroLab/machines/rh62-www` aside.

## D24 — Phase 11.6 period apps: Netscape Communicator 4.03, Eudora Pro 2.1.2, WS_FTP LE 5.06, mIRC 5.91 on a Win98 subscriber · Accepted (owner: "ok go ahead with all 3 remaining items - the software is in the media folder"; licences: "I accept; automate it"; built 2026-12-09)
- Media: the owner's four archives in retro-net-media (SHA-256 in `tests/evidence/T11-6-20261209/media-sha256.txt`). The owner accepted all four licences, so the automation answers the licence prompts; WS_FTP LE's eligibility questions are answered truthfully (not a student or US government employee; home, non-business use).
- `tools/win98-apps.py stage` builds a CD (`~/RetroLab/build/win98-apps.iso`): Netscape's 32-bit setup folder with its own SETUP.INI switched to no dialogs (Netscape's documented knobs), Eudora's [Root] files expanded on the host from the MS Setup floppies (SZDD), mIRC's file tree, WS_FTP's installer, `APPS.BAT`/`POST.BAT` and an INF that adds an "Internet Apps" Start-menu group.
- `install` (a clone of `win98-e2e` via `labctl subscriber add`, offline, fast-forward, about 10 min) runs APPS.BAT, drives the WS_FTP installer and Netscape's first-run profile wizard with keys, then POST.BAT, and checks all four on COM1. The apps point at the lab: Netscape home page www.retronet.test and mail/news servers, Eudora `dialtest@mail.retronet.test`, mIRC irc.retronet.test joining #retronet, WS_FTP a single RetroNet profile for ftp.retronet.test. No password is stored anywhere; each app asks.
- The mIRC archive is someone's installed copy: its MIRC.INI carried their nick, home address, ident and a services login in Perform. Staging drops those sections and writes lab values; nothing of it reaches the guest or git.
- ISP fix found on the way: `ftp.retronet.test` was a CNAME, and unbound returns a local-data CNAME without the target's A record, which Win98's resolver doesn't chase (research.md Discrepancy 22). It is now an A record (10.65.0.80).
- Machine: `~/RetroLab/machines/win98-apps` (failed attempts and the hand-driven prototype moved aside as `win98-apps-fail1`, `-fail2`, `-proto`).
- Inverse: move `win98-apps` aside; put the CNAME back in `isp1/dns/unbound.conf` and `build-isp1.py up`.

## D25 — Phase 11.10 RetroNet Web Cache: Wayback harvest on the host, offline replay on ISP1 · Accepted (owner: "for 11.10, can't you utilize something like the waybackmachine?", "ok go ahead with all 3 remaining items"; built 2026-12-09)
- Harvest (host only, once): `tools/archive.py harvest` takes the sites in `isp/archive/sites.txt`, asks the Wayback Machine's `id_` replay (unmodified content) for the capture nearest 1999-06-15, keeps it only if it is from 1998-2000, and also fetches the page's images, CSS and frames plus up to 8 same-site pages, at most 35 resources per site. One request per 6 s with back-off on 429/503 (the Archive publishes no limit; clients report about 24/min), a descriptive User-Agent with no personal details. Output: standard WARC/1.0 files in `~/RetroLab/archive/warc/` (written with the standard library, so nothing was installed). Never in git.
- Internet Archive terms (archive.org/about/terms, 2014-12-31): scholarship and research use, fair use, no interference with their servers, no collecting personal data. So the list is corporate, news and organisation front pages only, with no personal homepages (no GeoCities), private use only.
- Replay: `tools/archive.py tree` unpacks the WARCs into `~/RetroLab/build/archive-tree/<host>/<path>`, and `build-isp1.py` uploads them to a new ISP1 node CACHE (plain pinned nginx, 10.65.0.8, SW1 port 7, `cache.retronet.test`). Port 8080 is an HTTP proxy that serves archived sites and sends anything missing to a "not in the cache" page. Lab sites (`*.test`) are proxied to their own servers, so a subscriber can leave the proxy on. Only a missing *page* (a path ending in `/`, `.htm(l)`, `.shtml`, `.asp`, `.cgi`, `.pl`, `.php`, `.cfm`, or with no dot in its last segment) gets the not-cached page. Any other missing file, and a malformed request (nginx's 400), comes back empty, because Netscape 4 shows a failed script's error page in place of the page that loaded it. Captures that redirect between `www.x` and `x` are found under either name. Port 80 shows the list of cached sites. pywb was the first plan, but its replay injects modern JavaScript that Netscape 4 and IE 5 can't run, and plain static replay needs no new software in the lab.
- Isolation: the lab still never fetches from the internet. CACHE can only proxy `.test` names, which resolve to lab addresses. T1-N re-run.
- Inverse: remove CACHE from `build-isp1.py` and stop/delete the node (or restore the previous checkpoint), drop the two DNS records, move `~/RetroLab/archive` and the tree aside.

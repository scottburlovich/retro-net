# Retro Internet Lab — phased plan (rev 3a, approved 2026-12-04 for Phase 0)

> **Phase 0 corrections (2026-12-04):** where this plan and `research.md` differ, research wins. Main changes: transport is host `127.0.0.1:5401` → UTM Emulated VLAN hostfwd (Isolate = `restrict=on`), not vmnet. 86Box v6.0 never sends `BUSY`, and its `0.0.0.0` service is SLIP-only. Dynamips ≥0.2.26 has an arm64 JIT. GNS3 is 2.2.62. Debian 13 pppd is 2.5.2 (see D10). Decisions: `decisions.md`. Gate status: `phase-0-report.md`.

## Context
The brief (`~/Downloads/retro-isp-planning-brief-v2.md`) describes a recreated 1998–2001 dial-up ISP. 86Box Windows subscribers make genuine PPP calls to a Linux pppd NAS behind a GNS3-routed ISP, which later grows into a small private Internet. This is a personal project: keep the gates and the evidence, cut the paperwork. The first target is narrow: **one Win98 SE PC, one modem, one number, one PPP session, one web page**, behind a proven isolation boundary.

### Host facts (read-only checks, 2026-12-04)
| Fact | Consequence |
|---|---|
| macOS 27.2.1, Apple **M1 Max arm64**, 10 cores, 64 GB, APFS | pppd runs in an arm64 Linux VM. APFS clones (`cp -c`) are available for cheap image copies and checkpoints. |
| **132 GiB free (93 % used)** | Tight. See the budget below. |
| **86Box 4.0 already installed** (universal), plus `/Applications/86box.cfg` (P2 board, empty 8.5 KB `~/win98sehdd.VHD`, a PCnet NIC on pcap `bridge0`) | 86Box must be upgraded to the v6.0 pin. The existing cfg has a NIC and is **not** reused as-is. A fresh dial-up-only machine is built. The empty VHD holds nothing worth keeping. |
| **UTM 4.5.3 installed**, with `utmctl` | No UTM install needed. Snapshot and scripting capabilities of this version are checked in experiment E4. |
| `/usr/bin/sandbox-exec` and `/sbin/pfctl` present | Candidate host-level isolation for the 86Box process (E1). |
| Docker, Parallels 18, VirtualBox 6.1 (unusable on arm64) | Not used for the core path. |

### Owner decisions
- UTM/QEMU for the Linux VM.
- Win98 SE media, licence and 86Box ROMs are owned.
- FRR first in arm64 GNS3 containers. IOS on Dynamips is an optional branch (owner has images). No x86 router appliances.
- 86Box v6.0 for Phases 1–2. Nightly allowed from Phase 3.

---

## Response to the adversarial review
| # | Finding | Verdict | How the plan changes |
|---|---|---|---|
| 1 | The phonebook is not access control. 86Box can direct-dial any IP:port, and `0.0.0.0` starts its built-in SLIP/PPP via SLiRP. | **Accepted.** | Isolation now lives on the host, enforced on the 86Box process, and is built and tested **before** any subscriber connectivity (Phase 1 step 1). Mechanism (to verify in E1/E4): **(a)** run 86Box under a `sandbox-exec` profile that denies outbound network except `localhost:5401` (plus the unix sockets the app needs). **(b)** UTM forwards host `127.0.0.1:5401` → VM `:5401`. That forward is the only route into the lab, and the VM gets no NAT egress. Fallback if (b) can't be restricted: allow port 5401 only in the sandbox, plus a pf anchor that passes TCP/5401 only to the VM transport IP. Second fallback: LuLu per-app rules (owner install). Negative tests T1-N01..N07 below. |
| 2 | `ip-up` runs after IPCP, so it can't allocate addresses. | **Accepted.** | Phase 1 uses one static peer address, so nothing changes yet. From Phase 4, a per-call wrapper takes a lease **before** pppd starts: `flock -n` on `/run/retro-isp/lease/<ip>`, then `exec pppd … 10.64.0.1:<ip>` with the lock fd inherited. The kernel releases the lock when pppd exits for any reason (auth failure, EOF, crash, kill -9). `ip-up`/`ip-down` only do bookkeeping and shaping. |
| 3 | Transport and lifecycle validation, and call vs TCP vs PPP. | **Accepted.** | Three defined terms: **call** = modem ATDT…CONNECT…NO CARRIER. **Transport connection** = the TCP stream. **PPP session** = LCP open through Terminate, with auth and IPCP inside. Each has its own log line and ID. Test set T1-L01..L10 covers transparency, logging separation, EOF, DTR drop, `+++` escape, auth failure, idle/LCP-echo timeout, reconnect. **socat stays** as the transport. systemd socket activation is only adopted if a test shows a need (e.g. line cap or cleanup in Phase 4). |
| 4 | 86Box paces serial and reports CONNECT at the configured baud. 115200 does not disable pacing. | **Accepted.** | The plan now reads: 86Box's configured baud = DTE pacing rate = the CONNECT string. This is a **per-machine** setting, so modem class belongs to the subscriber machine, and different machines can call the same number. Carrier asymmetry (V.90 down/up) and effective throughput are separate layers. NAS `tc` shaping is documented as **throughput simulation, not modulation**. Per-machine asymmetric profiles need the NAS to identify the machine (username to start with). Anything better is an optional Phase 3 86Box patch, only after native options are tested. |
| 5 | Docker/GNS3 alter the firewall, forwarding and bridges. One curl proves nothing. | **Accepted.** | Phase 2 configures Docker so it doesn't touch the firewall (`iptables:false`, `ip-forward:false`, no default bridge) [VERIFY GNS3 Docker nodes still work: GNS3 attaches them via ubridge, not Docker networks]. gns3server and its consoles bind to the mgmt address only. Isolation evidence = ruleset/route/sysctl snapshot diffs + active probes from every namespace and container + tcpdump on the egress paths showing zero packets. The suite re-runs after Docker/GNS3 install or restart, VM reboot, topology change and checkpoint restore. |
| 6 | Multiple ISPs must not share one routing table. | **Accepted, deferred to Phase 9.** | Phase 9 puts each ISP's NAS in its own netns (or VRF). Adds a test that withdrawing a BGP route breaks cross-ISP subscriber traffic. |
| 7 | Smaller disk budget, a free-space floor, image formats, adjustable VM sizing, measurements. | **Accepted.** | Budget **≈ 20 GiB for Phases 0–2**, measured at every gate. A guard check refuses image/snapshot creation if host free space < **100 GiB** (owner-adjustable). UTM uses qcow2. 86Box uses VHD (dynamic, and differencing if E9 confirms). Golden images are copied with APFS `cp -c`. VM starts at 2 vCPU / 1.5 GB and is resized from measurements. Idle, active and sustained CPU/RAM/disk are recorded at each gate. |
| 8 | Consistent checkpoints, verify UTM capabilities, no destructive rollback. | **Accepted.** | One checkpoint = all machines stopped → APFS clone of the `.utm` bundle (VM disk, GNS3 project, container data) + the 86Box machine dir (VHDs, cfg, NVRAM) into `~/RetroLab/checkpoints/<name>/`, + a git tag. Restore = move the current copy aside, then clone the checkpoint back. Nothing is deleted. E4 checks whether `utmctl`/qemu-img snapshots are better. Versions are pinned (86Box tag, Debian packages, image digests) in one `versions.md`. |
| 9 | Dynamips is an optional Phase 2 branch, one image, never blocking. | **Accepted.** | Phase 2b (optional) benchmarks one owner-supplied IOS image. G2 depends only on FRR. A plain Linux bridge setup is a diagnostic only, not completion. |
| 10 | Dependencies: tracks after Phase 2. RADIUS, exchange, etc. not prerequisites. | **Accepted.** | After G2 there are three independent tracks: Modem (3), Subscribers (4), Services (6). RADIUS (5), exchange (7), automation (8) and multi-ISP (9) are optional and nothing basic depends on them. Historical server OSes become Phase 6 Branch D. |
| 11 | Less overhead. Phase 0 may write repo docs. | **Accepted.** | Phase 0 writes repo docs and changes **no host configuration**. Docs are consolidated into `docs/research.md` (inventory + compatibility matrix + discrepancies), `docs/decisions.md` (short ADR entries), `docs/plan.md` and `docs/tests.md`. Distant phases stay at roadmap level. |

## Questions only experiments can answer
| ID | Experiment | Phase | Decides |
|---|---|---|---|
| E1 | Does 86Box (Qt, audio, Vulkan) run under a `sandbox-exec` profile that denies network-outbound except `localhost:5401`? Are direct-dial, `0.0.0.0` SLIP and the dial-in listener all blocked? | 1 | The isolation mechanism |
| E2 | Raw-mode 8-bit transparency in both directions (all 256 bytes, `+++` with and without guard time). Pacing at 115200, 57600 and 33600. | 1 | Branch A viability, the speed model |
| E3 | pppd + socat lifecycle: EOF, DTR drop, idle, LCP-echo, auth fail, kill -9, 20 reconnects. Clean exit and interface teardown. | 1 | Transport config |
| E4 | UTM 4.5.3: does its "isolate" setting map to QEMU `restrict=on` (forward-only, no guest egress)? Are forwards bound to 127.0.0.1, checked against the real listening sockets (`lsof -iTCP -sTCP:LISTEN`)? Is the host-only subnet settable? What snapshot/clone/`utmctl` operations exist? | 0→1 | Transport path, checkpoint method |
| E5 | Win98 SE DUN negotiation against pppd (PAP, MD5-CHAP, VJ, RFC 1877 DNS, rejected NCPs) | 1 | pppd options |
| E6 | Effect of Docker and gns3server on nftables, forwarding and bridges, with the restricted Docker config | 2 | Docker/GNS3 settings |
| E7 | Host cost of one, then N, 86Box Win98 instances (CPU, RAM, energy) | 1, 4 | Subscriber count |
| E8 | One IOS image on arm64 Dynamips: boot, idle CPU (idle-PC), RSS, forwarding vs FRR | 2b | Whether IOS is used |
| E9 | 86Box v6.0 differencing VHDs on macOS | 1 | Golden-image strategy |

---

## Phase 0 — Discovery and planning (repo docs only; host read-only) · effort S–M
1. `git init`, `.gitignore` (images, ROMs, ISOs, `.rec`, pcaps, `local/`, `.env*`), `CLAUDE.md` (brief §0.1 rules + the isolation rule from finding 1).
2. `docs/research.md`: host inventory (above), media list (filename + SHA-256 only, from paths the owner gives), and the compatibility matrix. Each §5 claim is re-verified against 86Box `net_modem.c`/docs **at tag v6.0**, pppd 2.5.x, socat, UTM 4.5.3 and GNS3 2.2.61, with URL@SHA#line evidence. Each row is marked verified, unverified, or "needs experiment" (E-ID).
3. `docs/decisions.md`: NAS in one UTM VM; transport socat + localhost forward; isolation mechanism (pending E1); 86Box v6.0; GNS3 2.2.x; FRR (IOS optional); address/number plan (brief §6, transport = localhost); disk budget and checkpoints.
4. `docs/plan.md` (this plan, refined), `docs/tests.md` (test catalogue), and the Phase 1 approval list (below).
- **G0:** the owner approves the decisions and the Phase 1 command list.

## Phase 1 — Minimal proof of concept · effort L
Dominant uncertainty: E1 (sandboxing 86Box) and E2 (transparency).

**Step 1 — Isolation first, no PPP yet.**
- Create the Debian 13 arm64 VM `retrolab` in UTM. Its install-window NIC is removed after setup. Transport = forward `127.0.0.1:5401` → VM.
- Write `infrastructure/host/86box-sandbox.sb` and a launcher `run-86box.sh` (`--dry-run`).
- Upgrade 86Box to v6.0 (owner downloads the official release or approves `brew install --cask 86box` [VERIFY cask version]).
- Build machine `win98-dialup`: i430TX, P-MMX 233, 64 MB, S3 Trio64V+/ViRGE, SB16, **no NIC**, PS/2 mouse, COM2 modem at baud 115200, Telnet off, listen port 0, phonebook `5550142 127.0.0.1:5401`.
- Install Win98 SE by hand from the owner's media. Clean-install checkpoint `win98-clean`.
- Run negative tests T1-N01..N07 (below) against a VM-side byte logger. **Gate inside Phase 1: no pppd until all N tests pass.**

**Step 2 — Transport probes.** E2 transparency/pacing with a small Python logger in the VM. E9 differencing VHD.

**Step 3 — PPP.**
- `apt install ppp socat busybox nftables tcpdump` in the VM.
- `socat TCP-LISTEN:5401,bind=<transport-ip>,reuseaddr,fork,max-children=1 EXEC:"pppd call retro-line"` under a systemd service (validate `notty`, `local`, `nodetach`, `nopersist`, logfile options for this transport). Peer file per brief §1.3: `require-pap` first, then `require-chap`; static `10.64.0.1:10.64.1.10`; `noipv6`; LCP echo; `record` only on diagnostic runs; synthetic `dialtest` credentials; separate logs for transport (socat) and PPP (pppd).
- `nas0` dummy 10.64.0.1 + busybox httpd serving a period HTML 3.2 page. nftables per brief §1.3. `ip_forward=0`.
- Configure DUN per brief §1.1 checklist.

**Tests (all evidence under git-ignored `tests/evidence/`, index committed):**
- **Isolation, T1-N01..N07:**
  1. ATDT a direct LAN IP:port → fails.
  2. ATDT a public IP → fails.
  3. ATDT `0.0.0.0` (built-in SLIP/PPP) → no IP path.
  4. Unlisted number → fails.
  5. VM mgmt address → unreachable.
  6. Any listener on the host besides 5401 → unreachable.
  7. The VM itself has no egress to LAN/Internet: route table, nft counters and tcpdump on the host side all show zero packets.
  Re-run after a VM reboot and after a checkpoint restore.
- **Lifecycle, T1-L01..L10:** transparency both ways, `+++` guard, socket EOF → pppd exits ≤ 5 s, DTR drop hangup, auth failure exits cleanly, LCP-echo timeout ≤ 40 s on 86Box kill, idle timeout, 20 reconnect cycles with no leaked processes or `ppp*` interfaces, distinct call/transport/session log records.
- **Function:** brief T1-01..T1-15 (dial, LCP, PAP/CHAP valid and invalid, IPCP 10.64.1.10, ping, HTTP page with image, pppdump shows 7E-framed PPP, throughput ≈ DTE rate minus overhead, disconnected = no path).
- **Resources:** E7 with one instance; disk use against the 20 GiB budget.

**Checkpoints:** `p1-baseline` (VM after install), `win98-clean`, `p1-final`. Restore per finding 8.
- **G1:** mandatory, cannot be waived: every isolation test (T1-N), genuine PPP (LCP/auth/IPCP in the pppd log + raw-stream evidence from a diagnostic `record` run), PAP/CHAP valid and invalid, HTTP page over PPP. Other L, function and performance tests pass or are deferred with a written reason. This is the first meaningful success.

## Phase 2 — One ISP in GNS3 (FRR) · effort M–L
- Install gns3server 2.2.x + Docker in `retrolab`. Docker restricted (no iptables or forwarding changes). Server and consoles bound to mgmt. GNS3 GUI on macOS reaches it via the mgmt forward only.
- Topology: NAS `eth-uplink` (veth → isolated `br-isp1-up`, no uplink) → Cloud → **R1 FRR container** → switch → DNS (Unbound/NSD, `retronet.test`, no forwarders) and WWW (nginx, HTTP only) containers.
- Static routes. NAS `ip_forward=1` with forwarding `ppp+ ↔ eth-uplink` only. `ms-dns 10.65.0.53`.
- Image digests pinned.
- **Tests:** brief T2-01..T2-07 (DNS, homepage via R1, no NAT, R1 down breaks it, disconnected = no path, Phase 1 regression), plus the **full isolation suite re-run** after Docker/GNS3 install, restart, VM reboot, topology change and checkpoint restore, with E6 diff evidence. Measure resources.
- **Phase 2b (optional, never blocks G2):** E8 with one owner IOS image. If it's acceptable, swap R1 → IOS with the same addressing and re-run T2.
- **G2:** a working FRR ISP across real GNS3 links, with isolation proven. A plain Linux bridge setup is diagnostic only.

---

## After G2 — independent tracks (roadmap level)
**Track M — Phase 3, modem authenticity.**
- First evaluate a nightly 86Box for modem audio and handshake sounds.
- Per-machine modem class: the 86Box baud sets DTE pacing and CONNECT. Optional NAS `tc` shaping by username for asymmetric V.90 (documented as throughput simulation).
- A small upstream 86Box patch (separate reported carrier rate) only if native options fall short. Tests: throughput within ±10 % of profile; audio matches call state.

**Track S — Phase 4, more subscribers.**
- Win95 (DUN 1.3 [VERIFY]) and Win2000/second Win98 machines, cloned via APFS/differencing VHD.
- Lease-before-pppd wrapper (finding 2). socat `max-children=4` or systemd if a test shows the need.
- Tests: 4 concurrent sessions with unique IPs; 5th call outcome observed and documented; no leaked leases after kill -9 or auth failure; E7 scaling.

**Track W — Phase 6, private Internet services.**
- Add DNS/HTTP portal/personal pages, FTP (passive range), Postfix+Dovecot (no relay), ngircd, NNTP, and a period search portal, one container at a time.
- Tested with IE5/Netscape/OE/mIRC. Offline baseline.
- **Branch D (optional):** historical server OSes in isolated service segments.

**Optional, never prerequisites:**
- **Phase 5:** FreeRADIUS + pppd radius plugin, accounting, a CLI before any dashboard.
- **Phase 7:** phonebook number→port mapping, a busy number, BBS reached without PPP. A Go exchange only if needed. **Done 2026-12-07** (`phase-7-report.md`, D15): no exchange needed.
- **Phase 8:** consolidate the scripts written along the way. The 86Box automation socket only on a self-built Unix-socket build.
- **Phase 9:** ISP2 + FRR transit with private ASNs and eBGP. Per-ISP NAS netns/VRF (finding 6). Test that a BGP withdraw breaks cross-ISP traffic. No real peering, ever. **Done 2026-12-08** (`phase-9-report.md`, D16): one shared GNS3 project, scripted ISP2 subscribers.

**Drafted 2026-12-06 (owner asked for all optional paths plus NOC apps and full-stack automation).** Approval lists:
- `phase-8-approval.md`: rebuild everything from media with Ansible, `labctl` and the 86Box automation socket.
- `phase-5-approval.md`: RADIUS.
- `phase-10-approval.md` (new): NOC and staff apps in a `noc` VM.
- `phase-7-approval.md`: numbers, BBS, true BUSY.
- `phase-9-approval.md`: ISP2 and transit.
- `phase-11-roadmap.md`: further ideas. **11.1, 11.2, 11.3, 11.4, 11.5, 11.8, 11.9, 11.12 done 2026-12-08** (`phase-11-report.md`, D17–D22; 11.5 without Red Hat 6.2, which needs i386 media); 11.6, 11.7, 11.10, 11.11 wait for owner media.

Recommended order: **8 → 5 → 10 → 7 → 9 → 11.x**.
- 8 first, so every later phase is written as code and rebuilt rather than done by hand.
- 5 before 10, because the customer manager needs the RADIUS database.
- 7 and 9 are independent of each other.

## Risks (top)
| Risk | Fallback |
|---|---|
| E1: sandbox-exec breaks 86Box or is unreliable | pf anchor (port + destination) → LuLu per-app rules → run 86Box in a dedicated macOS user with a pf `user` rule [VERIFY] |
| E2: raw mode not transparent | 86Box serial passthrough (named pipe/TCP) to socat → pppd (Branch B) |
| E4: UTM forward can't be restricted | Host-only network + pf, transport IP fixed in the sandbox/pf rules |
| Disk floor reached | Stop, prune checkpoints; nothing is created below 100 GiB free |
| Docker/GNS3 firewall interference | Restricted Docker config; split GNS3 into its own VM |

## Phase 1 approval list (to present at G0, each with an inverse)
- Upgrade 86Box 4.0 → v6.0 (release download, checksum verified). Inverse: keep 4.0 app copied aside.
- Debian 13 arm64 netinst ISO from deb.debian.org (SHA-256 verified).
- Create `retrolab` in UTM. Inverse: restore checkpoint, never delete.
- apt installs inside the VM.
- `sandbox-exec` launcher (no system change).
- pf anchor only if E1/E4 require it. Inverse: `pfctl -a retrolab -F all`.
- Win98 install by hand by the owner from their media.

## Rev 3a amendments (owner, approved for Phase 0 execution)
1. E4 covers QEMU `restrict=on` (forward-only, no guest egress), whether UTM 4.5.3 "isolate" exposes it, and forwards bound to 127.0.0.1, checked against the actual listening sockets.
2. socat listener uses `fork` + `bind=`. pppd `notty/local/nodetach/nopersist`/logging are validated (fixed above).
3. G1 mandatory, no waiver: all isolation tests (N), genuine PPP (LCP/auth/IPCP in log + raw evidence), PAP/CHAP auth, HTTP over PPP. Other compatibility and performance tests can be deferred with a written reason.
4. The launcher **fails closed**: no sandbox profile, or the profile fails self-test → it refuses to start 86Box. No port-only filtering. Fallback: 86Box in a restricted arm64 Linux VM.
5. Docker firewall assessment covers IPv6 (ip6tables/nft inet). The restricted Docker config is a candidate to validate, not a requirement.
6. Synthetic credentials only. pppd `record` only during diagnostic runs, not left on.
7. Phase 4: lock lifetime and lease release are proven by experiment (kill -9, auth fail, EOF, socat crash).
8. Checkpoint retention and copy-on-write growth count against the 20 GiB budget and the 100 GiB floor. Retention: keep the last 3 plus gate checkpoints.
9. **Phase 1b (optional):** a newer 86Box build in a separate app location on an APFS-cloned subscriber, testing negotiation audio. No baseline changes, no custom development, doesn't block Phase 2.

## Verification of this plan's execution
Every gate report lists each test ID as passed, failed, blocked or not tested, with its artifact. The isolation suite re-runs at every gate and after every environment-changing event. `git status` never shows binaries or secrets. Free disk is recorded at each gate. **The next step after approval is Phase 0 only, stopping at G0.**

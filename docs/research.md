# Research: inventory, compatibility matrix, discrepancies (Phase 0, 2026-12-04)

Method: read-only. Local commands on the host; upstream source read from shallow clones at pinned SHAs (no builds, nothing installed). The only things executed beyond inspection were `sandbox-exec` probes running `nc`/`curl`/`true` (no state change) and `pfctl -n` (parse only, no sudo).

Link prefixes used below:
- **86V** = https://github.com/86Box/86Box/blob/4fef696a4eead1d55a28d6ac0e5bd2864e5454da (tag v6.0)
- **86M** = https://github.com/86Box/86Box/blob/9079b8f3874f88ed7144f54475bd60c58e5bad2d (master, 2026-12-05)
- **PPP** = https://github.com/ppp-project/ppp/blob/9f612dc02c34509f062ed63b60bcc7e937e25178 (v2.5.2 = Debian 13); **PPP5** = …/4dc474cacfa045d1ee1b10c388d8c864e3ed3b30 (v2.5.5)
- **UTM** = https://github.com/utmapp/UTM/blob/1e0e6b20621e9cfb63b71fb983995bb59bf34ea1 (v4.5.3)
- **G3** = https://github.com/GNS3/gns3-server/blob/2b1c890c8d69ab77bebdda51c7d84b91cfd49173 (v2.2.62)
- **DYN** = https://github.com/GNS3/dynamips (v0.2.26 = 240add2841957240133df4dfc06f6a30eb1d36b6)

## 1. Host inventory (P0-01..07)
| Item | Value | Source |
|---|---|---|
| Machine | MacBook Pro MacBookPro18,2, Apple M1 Max (8P+2E cores), 64 GB | `system_profiler SPHardwareDataType` |
| OS | macOS 27.2.1 (26B131), arm64, APFS | `sw_vers`, `uname -m`, `diskutil info /` |
| Disk | 1.8 TiB, **141 GiB free (93 % used)** | `df -h /System/Volumes/Data` |
| 86Box | **4.0** (build 4.0.0.5000), universal x86_64+arm64, **no entitlements (not app-sandboxed)** → `sandbox-exec` can wrap it | `defaults read …Info`, `lipo -archs`, `codesign -d --entitlements -` |
| Existing 86Box cfg | `/Applications/86box.cfg`: P2 `p3v4x`, PCnet-FAST NIC on pcap `bridge0`; HDD `~/win98sehdd.VHD` is 8.5 KB (empty) | file read |
| UTM | **4.5.3** (bundles QEMU 7.2.0), `utmctl` present, **no VMs** | `utmctl list`, binary strings |
| GNS3 / dynamips / ubridge / socat / tshark / QEMU CLI | not installed | `command -v` |
| Docker | 29.10.1 client+server running (Docker Desktop) — not used on core path | `docker version` |
| Parallels | 18.3.3, one VM "Windows 11" (invalid) — not used | `prlctl list -a` |
| VirtualBox | 6.1.38 (Intel-era, unusable on arm64) — not used | `VBoxManage --version` |
| Isolation tools | `/usr/bin/sandbox-exec` (deprecated, works), `/sbin/pfctl`, `/usr/sbin/tcpdump` | `ls -l` |
| Repo | was empty, not git → `git init` (branch `main`) | — |

**Media (P0-06) — [OWNER] pending:** owner states Win98 SE media + licence, an 86Box ROM set and Cisco IOS images are owned. Provide paths; I record filename + SHA-256 here (never copied into the repo).
Location: `~/development/retro-net-media/` (outside the repo). Hashes are of the archives as supplied (2026-12-04). Archives carry `winworldpc.com.txt` notes, meaning they were obtained from an abandonware site. The owner states they hold the licences; recorded here for provenance.
| Item | Archive → content | SHA-256 (archive) |
|---|---|---|
| Win98 SE 4.10.2222 retail full | `Microsoft Windows 98 Second Edition (4.10.2222) (Retail Full).7z` → `Windows 98 SE (101 - Retail Full).iso` | e3b3376b38368a473b56515310903b7a53c6a2f02d4a684eb59aaaf23d932665 |
| MS-DOS 6.22 + Supplemental | `Microsoft MS-DOS 6.22 Plus Enhanced Tools (3.5).7z` → Disk1–3.img, Suppdisk.img | 3e5916663284e39e793ef1dbec61c7893b20ece3a7a2847946f0b6624603d76f |
| Windows 3.1 | `Microsoft Windows 3.1 (3.10.103) (3.5).7z` (not needed yet) | 1669bd0a505024ed1b852c1d77a71fcbcbd6dcf4fddd78163e780c7778225cd5 |
| Cisco IOS (Phase 2b) | `Cisco 2600.zip` → `c2600-adventerprisek9-mz.124-15.T14.image` (+ .md5sum). 12.4(15)T14 is a 2600XM image (dynamips c2600, PPC32). Owner prefers these GNS3-recommended images over strict period correctness, since behaviour is unaffected | 827654582e4f33a3bff8aac01f4a3e1d7d654100cabd2d10575a952a44bdc89f |
| 86Box ROM set v6.0 | official https://github.com/86Box/roms tag v6.0 → `~/RetroLab/roms/v6.0` (477 machines incl. tx97, p55t2p4) | c0236ab19216d2cc8126222f4ba0cf3cfadd5161e56a38a43387a56f909463d4 (codeload zip) |
| 86Box v6.0 app | `86Box-macOS-x86_64+arm64-b9001.zip` → `~/RetroLab/apps/86Box-6.0/86Box.app` (universal, no entitlements) | fc66fc97225012af20145ae04193911bbf689fc75f89590774a904483140a5a9 (matches GitHub digest) |
| Debian 13.8.0 arm64 netinst | `~/development/retro-net-media/debian/debian-13.8.0-arm64-netinst.iso` | f4e05f67b5c74e3ff7b24c2a8f889960f9eb31fe0c1ac8513d27d5656958b6b3 (matches SHA256SUMS) |

## 2. Compatibility matrix
Status: **V** verified · **P** partly · **W** brief claim wrong/outdated · **E#** needs experiment.

### 86Box (v6.0, the pin)
| Capability | Status | Finding | Evidence |
|---|---|---|---|
| Latest release / macOS arm64 | V | v6.0 (2026-05-31) latest; ships `86Box-macOS-x86_64+arm64-b9001.zip` | GitHub releases API |
| Phonebook | V | `number address` whitespace-separated, ≤200 entries (256 master), exact `strcmp`; numbers only `0-9*=,;#+>` — a key with `-` is **silently dropped**; dialled string not hyphen-stripped | 86V/src/network/net_modem.c#L262-L266, #L833 |
| Arbitrary direct dial | V (**isolation-critical**) | Non-phonebook strings → `inet_addr` → blocking `gethostbyname` → `connect()`; default port 23; ≥12 digits → dotted IP + port. **No allowlist** (v6.0 or master) | 86V/…/net_modem.c#L680-L724; 86V/src/unix/unix_netsocket.c#L141-L173 |
| Host sockets | V | Plain BSD sockets, AF_INET only; host sandbox/firewall apply; TCP mode bypasses SLiRP | 86V/src/unix/unix_netsocket.c |
| `0.0.0.0` built-in service | P / W | v6.0: **SLIP only** (no PPP), via `0.0.0.0`, `0000`, `000000000000`; uses SLiRP only if NIC net type ≥ pcap, packets dropped with type None. Master: PPP (default)/SLIP/CSLIP/RAS | 86V/src/network/network.c#L492-L496 |
| Raw mode transparency | V (source) / E2 | Telnet off: no CR/LF, IAC, XON/XOFF translation either direction; `+++` bytes also forwarded; outbound socket `TCP_NODELAY`; socket read 16 B per 1 ms tick (~16 KB/s ceiling, > 115200's ~11.5 KB/s) | 86V/…/net_modem.c (see agent notes); runtime still E2 |
| Result codes | V / **W** | Refused/DNS fail/remote close → `NO CARRIER`; connect timeout 5 s → `NO ANSWER`; **`BUSY` never emitted** in v6.0 | 86V/…/net_modem.c#L1365-L1394 |
| CONNECT speed & pacing | V | `CONNECT <configured baud>`; host→guest paced 9 bit-times/byte at configured baud (not UART divisor); guest→host limited only by emulated UART. Master: derives from UART divisor capped at configured baud | 86V/…#L430-L464, #L528; 86M/…#L1248-L1266 |
| DTR | V | Default `&D2`; DTR drop → idle → TCP closed after hardcoded 1 s | 86V/…#L1133-L1142, #L594-L595 |
| `+++` escape | V | Guard time S12=50 → 1 s silence before/after | 86V/…#L1475-L1486 |
| Dial-in listener | V (**isolation-critical**) | Port default 0 (off); when on, binds **INADDR_ANY**; one call at a time | 86V/src/unix/unix_netsocket.c#L47-L81 |
| Modem sounds | V | **Not in v6.0.** Master since PR #8813 (merged 2026-11-09, commit e4a63d1) → Phase 1b needs a nightly | 86M |
| Automation socket | V | Not in v6.0; master `option(AUTOMATION … OFF)` from PR #8365 (2026-10-17); "latest" docs describe it | 86M/CMakeLists.txt#L149 |
| Serial passthrough (macOS) | V | Backends: host tty, Named Pipe (FIFO pair or char device, e.g. socat pty), File, Stdio, Loopback; **no TCP backend** → Branch B needs socat bridge | 86V/src/char/char.c#L72-L76; char_pipe.c#L197-L218 |

### macOS host isolation
| Capability | Status | Finding | Evidence |
|---|---|---|---|
| `sandbox-exec` network restriction | V (probe) / E1 | `(deny network-outbound)(allow network-outbound (remote ip "localhost:5401"))`: 127.0.0.1:5402 and 1.1.1.1:80 → *Operation not permitted*; 127.0.0.1:5401 and ::1:5401 allowed. Host part must be `*` or `localhost` (numeric IP rejected, rc 65). DNS blocked unless mDNSResponder socket allowed (we don't want it). Whether 86Box's Qt/Vulkan/audio run under the profile = **E1** | probes with `nc` under sandbox-exec; Apple profiles `/System/Library/Sandbox/Profiles/application.sb:791` |
| pf `user` keyword | P | Documented and parsed (`pfctl -n`), XNU implements UID match; runtime untested (needs sudo) — fallback only | `man pf.conf`; xnu bsd/net/pf.c |

### UTM 4.5.3 / QEMU 7.2
| Capability | Status | Finding | Evidence |
|---|---|---|---|
| Isolate → `restrict=on` | V | **Emulated VLAN** mode + "Isolate Guest from Host" (Advanced) emits `restrict=on`. libslirp: guest TCP not matching a hostfwd is reset, all guest UDP dropped, ICMP out dropped, DHCP gives no gateway/DNS; hostfwd unaffected. **In vmnet modes the same toggle emits `isolated=on`** (blocks other VMs, *allows* host) — not what we want | UTM/Configuration/UTMQemuConfiguration+Arguments.swift#L858-L888; QEMU 7.2 qemu-options.hx 2928-2932; libslirp tcp_input.c 383-398 |
| Port-forward bind address | V | Emits `hostfwd=tcp:<host>:<port>-<guest>:<port>`; **blank host → 0.0.0.0 (LAN-exposed)**; "127.0.0.1" in the form is only a placeholder → must be typed | UTM/…Arguments.swift#L927; QEMU net/slirp.c 765, 792; UTM/…/VMConfigPortForwardForm.swift#L29 |
| Host-only subnet | P / E4 | Derived from "Guest Network" CIDR (+ DHCP start/end); not needed now (we use Emulated VLAN) | UTM/…Arguments.swift#L798-L833 |
| Extra QEMU args | V | `additionalArguments` appended; can't edit UTM's own `-netdev` (workaround: 0 NICs + own `-netdev`) | UTM/…UTMQemuConfigurationQEMU.swift#L61 |
| Snapshots / utmctl | V | `utmctl`: list, status, start, suspend, stop, attach, file, exec, ip-address, clone, delete, usb. **No snapshot/export.** GUI: suspend state and "run without saving" only → checkpoints = APFS clone of stopped `.utm` bundle (decided) | `utmctl --help`; UTM/…UTMQemuVirtualMachine.swift |
| Backend | V | Emulated VLAN + port forwarding are **QEMU backend only** (QEMU+HVF); Apple Virtualization offers Shared/Bridged only. Debian 13 on QEMU 7.2 untested → E4 | UTM/…UTMAppleConfigurationNetwork.swift#L24-L25 |

### pppd / socat (Debian 13)
| Capability | Status | Finding | Evidence |
|---|---|---|---|
| Versions | V | Upstream 2.5.5 (2026-10-31). **Debian 13 arm64: ppp 2.5.2-1+1, socat 1.8.0.3-1+deb13u1** | packages.debian.org/trixie/arm64 |
| pppd 2.5.2 security | V (**risk**) | security-tracker: trixie **vulnerable** to CVE-2026-75883 (remote buffer overflow) and CVE-2026-85495; fixed ≥2.5.4 / forky/sid | security-tracker.debian.org — see decision D10 |
| `notty` | V / E3 | Creates pty + "charshunt" child relaying stdin/stdout; forces `modem=0` (implies `local`), `lockflag=0`, `nodetach=1`; never reads `options.ttyXX`. `local`, `nodetach`, `nopersist` accepted but redundant. **`noctty` is not a pppd option** (would error) | PPP/pppd/tty.c#L524-L528, #L545-L546, #L579-L586, #L703-L721 |
| Socket EOF | V / E3 | Shunt exits → pppd "Modem hangup" (exit 16) → link_terminated → ip-down; socat also SIGTERMs child after `-t` 0.5 s. Which wins = race → E3 | PPP/pppd/main.c#L1132-L1157; socat xioclose.c 77-90 |
| Privileges | V | v2.5.2 needs real root (CAP_NET_ADMIN-only support arrives 2.5.4); `name`, `noauth`, `plugin` privileged; `call` peer files count as privileged | PPP/pppd/main.c#L401, #L451-L458; PPP5/pppd/sys-linux.c#L2857-L2873 |
| `record` / `pppdump` | V | Both directions, 0.1 s resolution; `pppdump -p` rebuilds frames + checks FCS; in Debian `ppp` | PPP/pppd/tty.c#L1120-L1270 |
| Timers | V | echo: n×m s → exit 15; `idle` needs no IP traffic either direction → 12; `maxconnect` → 13 | PPP/pppd/lcp.c#L2205-L2214; auth.c#L1305, #L1197 |
| ip-up timing | V | Runs after IPCP Opened; peer address already decided → cannot allocate (confirms review finding 2) | PPP/pppd/ipcp.c#L1538-L1560, #L2003 |
| Pre-IPCP address | V | `local:remote` on command line (per-call wrapper `exec pppd call retro-line 10.64.0.1:<ip>`) or the IP column of pap/chap-secrets | PPP/pppd/ipcp.c#L1553-L1560; auth.c#L2071-L2088 |
| socat `max-children` | V | Since 1.7.2.0; requires `fork`; extra callers **queue in the kernel backlog** (connected, silent) — not refused. `reuseaddr` implicit for TCP-LISTEN since 1.8.0 | socat xio-listen.c 398-406; CHANGES |
| Slot vs ip-down overlap | E3 | socat slot may free while old pppd still runs ip-down | — |

### Windows 98 SE DUN
| Capability | Status | Finding | Evidence |
|---|---|---|---|
| Auth | P / E5 | PAP, SPAP, CHAP-MD5, MS-CHAP; MS-CHAPv2 with SP1+/DUN 1.4. "Require encrypted password" → CHAP/MS-CHAP only | MS Learn cc784612; Win98 Resource Kit ch.19 |
| LCP/IPCP | P / E5 | Requests ACCM, magic, PFC, ACFC, **callback** (pppd rejects — fine), VJ, DNS/WINS (RFC 1877; pppd `ms-dns`), CCP when "software compression" ticked (MPPC/STAC unsupported → `noccp`) | KB 156435 (Win95 example log) |
| PPPLOG | V | Win98: connection Properties → Server Types → "Record a log file for this connection" → `C:\WINDOWS\PPPLOG.TXT` (brief said Dial-Up Adapter → Advanced, which is the Win95 location) | Win98 Resource Kit |

### GNS3 / routers (Phase 2)
| Capability | Status | Finding | Evidence |
|---|---|---|---|
| Version | V | **gns3-server 2.2.62** (2026-12-04) latest 2.2.x; 3.x: 3.0.6 stable, 3.1.0a7 pre | GitHub releases |
| arm64 server | V | Pure Python ≥3.10 (Debian 13 has 3.13); not in Debian → `pipx install gns3-server==2.2.62`; ubridge built from source (or GNS3 PPA arm64 for Ubuntu) | G3/setup.py#L67-L86 |
| macOS GUI | V | GNS3 2.2.62 DMG is **Apple Silicon only** | release notes |
| Docker nodes | V / E6 | Containers created `NetworkDisabled:true`, interfaces = ubridge **TAP** moved into netns; no docker0/iptables use → restricted Docker daemon is plausible (candidate) | G3/gns3server/compute/docker/docker_vm.py#L384-L396, #L978-L1011 |
| Bind addresses | P | `[Server] host` = API + consoles bind; keep `allow_remote_console=False`; **UDP tunnel ports 20000-30000 always bind 0.0.0.0** → firewall non-mgmt ifaces | G3/gns3server/web/web_server.py#L338; compute/port_manager.py#L42-L43, #L84-L102 |
| Cloud node | V | On a Linux bridge, GNS3 adds a `gns3tap*` TAP to it; else raw AF_PACKET on iface | G3/gns3server/compute/builtin/nodes/cloud.py#L336-L357 |
| Dynamips arm64 | **W** (brief/plan outdated) | **v0.2.26 (2026-11-30) adds arm64 JIT** for MIPS64 and PPC32; CI builds linux-arm64. Older builds (PPA 0.2.25) interpret. Platforms c1700, c2600 (PPC32), c2691, c3600, c3725, c3745, c7200 (MIPS64). No benchmarks; c7200 needs Idle-PC → E8 must use ≥0.2.26 built from source. **E8 (2026-12-08): the PPC32 JIT crashes on the c2600 image; the interpreter build runs it (Discrepancy 3.17)** | DYN ChangeLog; stable/mips64_arm64_trans.c; .github ci-build.yml#L65-L67 |
| FRR images | V | `quay.io/frrouting/frr:10.7.1` (2026-08-26) multi-arch incl. arm64 | quay.io API |

### Third-party modem projects (P0-17)
Not re-verified in depth (not on the core path). Brief §5.4 stands: Heddle terminates PPP itself (excluded from core); VirtualModem has no licence (external tool only, Phase 3 Branch B, owner consent). Note: 86Box v6.0 has no TCP serial backend, so either would need a socat pty bridge into a Named Pipe port.

## 3. Discrepancies with the brief (upstream wins)
1. **86Box `0.0.0.0`** gives SLIP only in v6.0 (brief: SLIP/CSLIP/PPP "on current master" — correct for master only).
2. **BUSY**: v6.0 never sends `BUSY`; timeout → `NO ANSWER` (5 s), all else → `NO CARRIER`. A Phase 4/7 "busy" number cannot produce `BUSY` on v6.0.
3. **CONNECT/pacing**: both use the configured baud; 86Box always paces host→guest. "115200 = no pacing" is wrong (already corrected in plan).
4. **Modem sounds / automation socket**: master only (Nov/Oct 2026), not v6.0.
5. **Dial-in listener** binds all interfaces → must stay at port 0 (isolation).
6. **Phonebook hyphens**: keys with `-` silently ignored, dialled hyphens not stripped → DUN must dial `5550142` exactly.
7. **Dynamips**: arm64 JIT exists since 0.2.26; Debian's dynamips is amd64-only/non-free.
8. **GNS3**: latest 2.2.x is 2.2.62, not 2.2.61.
9. **pppd**: Debian 13 ships 2.5.2 (not ≥2.5.4) with open remote CVEs; non-root CAP_NET_ADMIN not available in 2.5.2.
10. **Win98 PPP log location**: per-connection "Server Types" checkbox, not Dial-Up Adapter → Advanced (Win95).
11. **UTM isolate** means `restrict=on` only in Emulated VLAN; in vmnet modes it is `isolated=on` (host still reachable).
12. **Transport address plan**: no 10.98.0.0/24 net exists; transport = host `127.0.0.1:5401` → UTM hostfwd → VM slirp NIC (default 10.0.2.15).
13. **86Box modem config (v6.0)**: the modem is a *network card* (`net_01_card = modem`; COM port = the device's `port` option, 0–3), not a `serialN_device` (src/network/network.c@4fef696a#L102, src/network/net_modem.c#L1491-1520). With `net_type none` the `0.0.0.0` SLIP path has no backend. The launcher allows only this card.
14. **Win98 SE ISO not bootable** (local check 2026-12-04): `Windows 98 SE (101 - Retail Full).iso` has no El Torito boot record (sector 17 is a Joliet SVD). Install boots from a DOS 6.22 Disk 1 floppy with OAKCDROM.SYS added (runbook).
15. **S3 card names**: `stealth64v_pci` and `px_trio64vplus_pci` are BIOS option names, not `gfxcard` values. The Trio64V+ PCI card is `s3_trio64vplus_pci` (src/video/vid_s3.c@4fef696a#L13126-13137).
16. **Sandbox `(deny network*)` does not stop DNS** (local test 2026-12-06): 86Box resolves dial strings with `gethostbyname` (src/qt/win_netsocket.c@4fef696a, `plat_netsocket_connect`), which talks to mDNSResponder over a unix socket. Allowing all unix sockets let `ATDTisolation-probe.example.com` put `A? ISOLATION-PROBE.EXAMPLE.COM` on en0 (tests/evidence/T1-N-20261206/run1). Fixed by denying the mDNSResponder socket path (D3).
17. **Dynamips arm64 JIT (Phase 11.4, measured 2026-12-08)**: v0.2.26 built with the arm64 recompilers (`DYNAMIPS_CODE=stable`) segfaults (exit 139) within a second of starting the c2600 / 2621XM simulation with IOS 12.4(15)T14 (`T11-4-20261208/e8-jit-segfault.txt`); with `-j` the same image boots. The JIT can't be turned off for hypervisor-mode VMs (`stable/vm.c:364` sets `jit_use = JIT_SUPPORT`; only the CLI `-j` clears it), so the lab builds `DYNAMIPS_ARCH=nojit`. Not yet reported upstream.
18. **Debian 2.2r0 CD1 boot (local check 2026-12-08)**: its El Torito entry is media type 3, 2.88 MB floppy emulation (`boot/rescue.bin`, catalog at LBA 831). The 86Box tx97 Award BIOS doesn't boot it ("DISK BOOT FAILURE" with CDROM first), so the install boots the CD's own 1.44 MB `images-1.44/rescue.bin` + `root.bin` (`tests/evidence/T11-5L-20261208/deb/RESULT.md`).
19. **Red Hat 6.2 i386 not obtainable from Red Hat (2026-12-08)**: archive.download.redhat.com fails the TLS handshake and returns HTTP 400 over plain HTTP; ftp.redhat.com points there; current mirrors don't carry 6.2. The owner's `redhat-6.2-alpha.iso` (sha256 09d87644…50038) is the Alpha build, and `Red Hat Linux Release 6.2 - Install i386.iso` is truncated (104509440 of 671881216 bytes). The owner's later 3-CD set is complete and is what the lab uses.
20. **Trumpet Winsock 3.0 time lock (2026-12-08)**: with the guest clock in 2026 it shows "Your demonstration has expired" but keeps working. Online it opens a modal licence dialog that ignores the keyboard; the test cancels it with the mouse. TRUMPWSK.INI's `ppp-username`/`ppp-password` are encoded (position-dependent, unpublished), so plain values send a garbage CHAP name.
21. **Short frames vs. Linux 2.2 NIC drivers under QEMU (2026-12-08)**: GNS3's QEMU links use `-netdev socket,udp=…`, which delivers frames shorter than Ethernet's 60-byte minimum unpadded (the Docker nodes' veths send 42-byte ARP). Red Hat 6.2's 2.2.14 `ne2k-pci` logs "bogus packet size: 46" and `pcnet32` logs "Runt packet" and both drop them, so the guest never answers ARP (`T11-11-20261208/gns3-www2-diag1.png`, `gns3-www2-pcnet2.png`). The 2.2 `rtl8139` driver accepts them. GNS3 2.2.62 also attaches `hda_disk_image` with `if=none` and no device unless `hda_disk_interface` is set, so the BIOS finds no disk (`gns3-www2-console1.png`).
22. **Local CNAMEs in unbound vs. the Win98 resolver (2026-12-09)**: ISP1's `ftp.retronet.test` was `local-data` CNAME → www.retronet.test. unbound 1.26.2 answers it with the CNAME alone (no A record for the target, `T11-6-20261209/dns-cname.txt`). Win98 SE's resolver doesn't follow the CNAME, so both 32-bit (`PING`) and 16-bit Winsock apps (WS_FTP LE) report the name unknown. Fixed by making it an A record (`dns-after.txt`).
23. **Netscape Communicator 4.03 CD setup and Win98 batch files (2026-12-09)**: `WINDOWS\SETUP\WIN32\SETUP.EXE` hands over to InstallShield and exits at once, so `START /W` doesn't wait for the install; the batch polls for the Start-menu folder setup creates last. With `Show Dialogs=NO` in its SETUP.INI the install takes the defaults with no prompts (`T11-6-20261209/s1.png`). COMMAND.COM silently cuts batch lines at 127 characters (a long `FOR … DO IF EXIST … >> log` lost its redirect, `build-fail2/done.png`), and back-to-back redirects to COM1 drop lines, so checks write one log and `COPY /B` it to COM1.
24. **Netscape 4 and a failed `<SCRIPT SRC>` (2026-12-09)**: through the web cache, CNN's August 2000 front page loaded (200, 65 KB) and then its `/virtual/2000/code/main.js`, which Wayback never archived, got the 404 "not cached" HTML. Netscape 4.03 then showed that error page in place of the CNN page (`T11-10-20261209/online/04-www.cnn.com.png`; CACHE log). Space Jam's ad script (`/js.ng/params.richmedia=…`, no `.js`) did the same, and its ad markup then made Netscape request a malformed host (`http://ng3.ads.warnerb>`), whose nginx 400 page also replaced the document. So the cache now gives the not-cached page only to page-like paths and an empty 200 to everything else, 400s included (`replay-missing.txt`). CNN and Space Jam then render (`online-cnn/`, `online-final/`). Also, the Wayback `id_` lookup for www.amazon.com near 1999-06-15 redirects to a 2013 capture, so Amazon is not in the cache (`harvest.log`).

## 4. Open experiments (cannot be settled by desk research)
| ID | Question |
|---|---|
| E1 | Does 86Box v6.0 (Qt, Vulkan/OpenGL, CoreAudio) run normally under the restrictive `sandbox-exec` profile; are direct-dial, `0.0.0.0` SLIP, and DNS lookups all blocked; does the launcher's self-test reliably detect a missing/broken profile? |
| E2 | Runtime byte transparency both ways (all 256 values, `+++` with/without guard); wall-clock pacing at 115200/57600/33600. |
| E3 | pppd/socat EOF race and logs; DTR-drop timing; LCP-echo kill detection; 20-cycle leak check; queued second caller; ip-down vs new call overlap. |
| E4 | Debian 13 arm64 on UTM 4.5.3 QEMU backend; Emulated VLAN + Isolate actually yields no guest egress (v4+v6) while `127.0.0.1:5401` forward works; `lsof` shows only loopback listener; APFS clone checkpoint/restore works and its CoW growth. |
| E5 | Win98 SE DUN ↔ pppd negotiation (PAP, MD5-CHAP, VJ, DNS, CCP with `noccp`, multilink options); PPPLOG + pppd debug side by side. |
| E6 | Docker daemon restricted config (`iptables/ip6tables/ip-forward:false`, `bridge:none`) vs GNS3 Docker nodes; nft/ip6 ruleset, sysctl and route diffs before/after install, restart, reboot. |
| E7 | Host CPU/RAM/energy for 1…N 86Box Win98 instances. |
| E8 | One IOS image on dynamips ≥0.2.26 (arm64 JIT, self-built) with Idle-PC: boot time, idle CPU, RSS, forwarding vs FRR. |
| E9 | 86Box v6.0 differencing VHDs on macOS vs APFS clone of a dynamic VHD. |

## 5. Modem handshake reference timeline (Phase 3b)
Sources: ITU-T V.34 (02/98) and V.90 (09/98) PDFs from itu.int, kept in `~/RetroLab/downloads/itu/` (not committed):
- V.34 SHA-256 `d1291c87feaf60341e5b89b37638400ef2bedece3b7fba278669582548ada0d3`.
- V.90 SHA-256 `adb2c213d2e28750d8dd3411c5ac82ddabbf26d4554e31d2aa0d61837c7cd4a7`.
- V.8 was not fetched (the download was rejected); V.34 §10.1.1 defers to it, and the existing V.8 imitation is unchanged.

| Phase | Signal | Spec | Implemented as (`tools/modem-sound/modem_sound.patch`) |
|---|---|---|---|
| 2 | INFO0/INFO1 | V.34 §10.1.2.3.1: binary DPSK 600 bit/s; answer 2400 Hz −1 dB + 1800 Hz guard −7 dB, call 1200 Hz; both ends at once | `SEG_DPSK`, fill + frame sync 01110010 + pseudo-random bits, RRC 0.25 |
| 2 | Tones A/B, ranging | V.34 §10.1.2.1-2, §11.2.1: A 2400 Hz + 1800 Hz guard; A reversal, B reverses 40 ms after hearing it, A again 40 ms later; 10 ms tails | `SEG_REV`, synthetic RTD 24 ms |
| 2 | L1/L2 | V.34 §10.1.2.4 + Table 17: 150-3750 Hz every 150 Hz, without 900/1200/1800/2400 Hz, fixed 0/180° phases; L1 160 ms +6 dB, L2 ≤ 550 ms; answer side probes first | `SEG_PROBE` |
| 2 | Roles in V.90 | V.90 §9.2, Figure 4: analogue modem takes the A role, digital modem the B role | `hs_plan_v34_v90(v90=1)` |
| 3 | S, S̄, PP, TRN, J | V.34 §10.1.3.6-8, §11.3, Figure 19: answer side first (70 ms silence, S 128T, S̄ 16T, PP 288T, TRN ≥ 512T, J), then call side | `SEG_QAM` patterns, 3429 Bd/1959 Hz (V.34), 3200 Bd/1829 Hz (V.90 analogue) |
| 3 | Sd, S̄d, TRN1d, Jd, DIL | V.90 §8.4, §9.3, Figure 5: Sd = 64 × {+W,+0,+W,−W,−0,−W} (384T), S̄d 48T, TRN1d ≥ 2040T, Jd, Jd′, DIL while the analogue modem sends S, S̄, SCR; unshaped PCM at 8000/s | `SEG_PCM` patterns |
| 4 | TRN, MP/CP, E, B1 | V.34 §11.4; V.90 §9.4 | 16-point QAM / PCM data, both ends |
| all | line | 300-3400 Hz telephone channel | biquad band-pass after the line noise |

Simplifications:
- INFO payload bits and DIL contents are pseudo-random, not real capability data.
- J, Jd and SCR use scrambled-looking points.
- Phase 4 lengths are approximate.

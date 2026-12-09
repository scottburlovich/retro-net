# Retro Internet Lab

A recreated 1998–2001 dial-up ISP running on an Apple Silicon Mac. Emulated Windows 98 PCs dial a fictional
number through an emulated modem, make a **genuine PPP call** (LCP, CHAP, IPCP) to a Linux `pppd` access server,
and browse a small private Internet: web, FTP, mail, news, IRC and DNS for `retronet.test`. Nothing in the lab can
reach the real Internet.

```
86Box (Win98 SE, Hayes modem)  --ATDT5550142-->  127.0.0.1:5401  (sandbox-exec allows only the phonebook ports)
        │ UTM/QEMU port forward, VM isolated (no egress)
        ▼
retrolab VM (Debian 13 arm64): socat hunt group (4 lines) → retro-lease → pppd 2.5.5 → nftables
        also 5550143 noisy line (:5403), 5550171 RetroNet BBS (:5471, no PPP), 5550199 busy (:5499); a CDR per call
        │ br-isp1-up
        ▼
GNS3: R1 (FRR) → SW1 → DNS .53 · WWW/FTP .80 · MAIL .25 · NEWS .119 · IRC .66   (10.65.0.0/24)
            R1 → SW2 → AAA .12 (FreeRADIUS) · DB .54 (PostgreSQL)              (10.65.1.0/24, no subscriber access)

noc VM (Debian 13, isolated) 10.99.0.30 ── QEMU UDP socket link on 127.0.0.1 ── retrolab 10.99.0.10 (mgmt, NAS-filtered)
        Nagios · MRTG · SmokePing · rsyslog · nfcapd · gitweb · Django staff app    → http://127.0.0.1:8098/
```

## What's in it
| Area | Status |
|---|---|
| Isolation: fail-closed 86Box launcher under `sandbox-exec`, isolated VM, tests T1-N that can never be waived | done (Phases 1–4) |
| Genuine PPP over the emulated modem, PAP/CHAP, period DUN settings | done (Phase 1) |
| ISP1 in GNS3 with FRR, period services | done (Phases 2, 6) |
| Modem handshake sounds rebuilt from the ITU V.34/V.90 texts (local 86Box patch) | done (Phase 3b) |
| Four-line hunt group, lease-before-pppd, second subscriber, pppd 2.5.5 | done (Phase 4) |
| One-command rebuild (`labctl`, Ansible, 86Box automation socket, unattended Win98) | done (Phase 8) |
| RADIUS AAA (FreeRADIUS + PostgreSQL), accounting, plans, `ispctl` | done (Phase 5) |
| NOC VM: monitoring, graphs, logs, flows, config backups; customers, provisioning, billing, tickets | done (Phase 10) |
| Phone numbers, true BUSY (local 86Box patch), noisy line, BBS with ZMODEM, call records | done (Phase 7) |
| Second ISP + BGP transit (BlueWave, T1, root DNS) | done (Phase 9) |
| Extras: V.90/V.34 speed per plan, outage drills, online signup, NOC wallboard, shell accounts, abuse desk | done (Phase 11; game servers skipped for now) |
| Cisco IOS 12.4 (2621XM on dynamips) as ISP2's router, eBGP with FRR | done (Phase 11.4) |
| More subscribers: Windows 3.1 + Trumpet Winsock, Slackware 7.1 (KDE), Debian 2.2 (GNOME), Red Hat 6.2 (KDE) | done (Phase 11.5) |
| Historic server: Red Hat 6.2 + Apache 1.3 as BlueWave's web server (QEMU node in GNS3) | done (Phase 11.11) |
| Period apps on Win98: Netscape Communicator 4.03, Eudora Pro 2.1.2, WS_FTP LE, mIRC 5.91 | done (Phase 11.6) |
| RetroNet Web Cache: 1998–2000 sites from the Wayback Machine, replayed offline through a proxy | done (Phase 11.10) |

Plans, decisions and gate reports live in [`docs/`](docs/): start with [`plan.md`](docs/plan.md),
[`decisions.md`](docs/decisions.md), [`tests.md`](docs/tests.md) and the phase reports.

## Requirements
- Apple Silicon Mac, macOS with `sandbox-exec`, ≥ 100 GiB free (the tooling refuses to create images below that).
- UTM 4.5.3; Ansible (ansible-core 2.21 + `ansible.posix`, `community.general`, `community.docker`).
- 86Box: v6.0, or the locally built 7.0 with the modem-sound patch (`tools/modem-sound/`) and, for automation,
  `-DAUTOMATION=ON`.
- **Your own media**, never downloaded from unofficial sources: Windows 98 SE, MS-DOS 6.22 boot disk, 86Box ROMs,
  the Debian 13 arm64 netinst ISO. Optional: a Cisco IOS image you're licensed for.
- Synthetic secrets in `local/secrets/` (git-ignored; see the `*.example` files).

## Using it
```bash
./labctl status                                   # VMs, isolation flag, running machines, free space
./labctl vm start                                 # boot the NAS VM (isolated)
./labctl test vm-egress                           # the VM must have no way out
infrastructure/host/run-86box.sh ~/RetroLab/machines/win98-dialup-2   # the ONLY way to start 86Box
./labctl test isolation ~/RetroLab/machines/win98-dialup-2 tests/evidence/T1N-$(date +%Y%m%d)
./labctl test t4                                  # 4-line hunt group tests inside the VM
ssh -F local/ssh_config retrolab sudo ispctl sessions   # who is online (RADIUS accounting)
./labctl vm start noc                             # NOC VM; then http://127.0.0.1:8098/ (staff logins in local/secrets/noc.env)
tests/t10_web.py pages                            # every NOC page behind the staff login
./labctl test t7                                  # numbers, BBS, noisy line, call records (scripted, in the VM)
ssh -F local/ssh_config retrolab sudo tail /var/log/retro-isp/cdr.log   # one record per call
./labctl --dry-run nas                            # Ansible --check --diff of the NAS config
./labctl checkpoint my-checkpoint                 # APFS clones of every VM and machine (all stopped)
./labctl restore my-checkpoint                    # live copies move to checkpoints/displaced/, then re-run T1-N
```
From scratch (Phase 8; each step is idempotent or refuses to overwrite):
```bash
./labctl vm build retrolab-new                    # preseeded Debian install, ~2 min
./labctl window open retrolab-new && ./labctl window-setup --host retrolab-new && ./labctl window close retrolab-new
tools/bbs-seed.py                                 # Synchronet system and NightOwl sysop passwords
tools/isp2-seed.py                                # BlueWave (ISP2) CHAP accounts
./labctl nas --host retrolab-new && ./labctl topology up
tools/win98-build.py win98-new tests/evidence/W98-$(date +%Y%m%d)   # Win98 SE from your media, ~8 min, no input
./labctl test isolation ~/RetroLab/machines/win98-new tests/evidence/T1N-$(date +%Y%m%d)
tools/win98-dun.py ~/RetroLab/machines/win98-new tests/evidence/DUN-$(date +%Y%m%d)  # saves the PPP password, dials once
./labctl subscriber add win98-two --from ~/RetroLab/machines/win98-new --baud 33600
tools/noc-seed.py && tools/radius-seed.py         # NOC secrets (SNMP, staff, kick key, probe user)
./labctl vm build noc && ./labctl window-setup --host noc && ./labctl window close noc
./labctl nas && ./labctl nas --host noc           # NAS mgmt side, then the NOC apps (one Ansible playbook)
```
In Win98, dial `5550142` with Dial-Up Networking ("RetroNet"), user `dialtest`, then browse
`http://www.retronet.test/`. For the BBS, dial `5550171` in HyperTerminal, press Enter and sign up with `NEW`. `5550199` is always busy. `5550144` is the online signup number: user `signup` (password in `local/secrets/signup.env`), then open `http://10.64.0.1/signup.html`. Customers can `telnet shell.retronet.test` (pine, lynx, irssi). `5550150` is BlueWave, the second ISP (`www.bluewave.test`).

## Rules (from [`CLAUDE.md`](CLAUDE.md))
- **Isolation before connectivity.** The 86Box phonebook is not access control; the sandbox is. The isolation tests
  re-run after every environment change and are never waived.
- Read-only by default; every change ships with its inverse; state-changing scripts support `--dry-run`.
- No binaries, disk images, ROMs, keys or real credentials in git. Evidence goes to `tests/evidence/` (git-ignored,
  indexed in `INDEX.md`).
- Never peer with or announce to anything real; never expose GNS3, consoles or automation beyond loopback.

## Layout
| Path | What |
|---|---|
| `labctl` | lab CLI (Phase 8) |
| `infrastructure/host/` | 86Box launcher + sandbox profile, UTM bundle builder, preseeded installer |
| `infrastructure/ansible/` | NAS install-window and offline configuration roles |
| (retired) `deploy-nas.sh` | replaced by Ansible after T8-03 parity; old `rollback <ts>` inverses: `git show 08190bb:infrastructure/vm/deploy-nas.sh` |
| `isp/` | NAS (ppp, nftables, hunt group), GNS3 topology builder, service container builds |
| `isp/noc/` | NOC VM: Django app, Nagios/MRTG/SmokePing/rsyslog/nginx configs, backup scripts |
| `isp/bbs/` | RetroNet BBS: Synchronet setup (`sbbs-setup.py`, `sbbs.service`), the modem-line telnet shim `retro-sbbs-line`, the file area; the older Python BBS `retro-bbs` (inverse) |
| `machines/templates/` | 86Box config, phonebook, Win98 `MSBATCH.INF` templates |
| `tools/auto86/` | client for the 86Box automation socket |
| `tools/modem-sound/` | V.34/V.90 handshake synthesis patch and analysis |
| `tools/modem-busy/` | 86Box patch: BUSY when the far end hangs up before CONNECT |
| `tests/` | isolation, line, service and transparency tests; `tests/guest/` runs inside Win98 |
| `docs/` | plan, decisions, research, test catalogue, runbooks, phase approvals and reports |

Personal project. The fictional names (`retronet.test`, 555-01xx numbers, private ASNs) are chosen so nothing can
collide with the real world.

# Phase 0 report: Gate G0 (2026-12-04)

Phase 0 is complete. It wrote repo docs only: `git init`, `.gitignore`, the project rules, `docs/{plan,research,decisions,tests,phase-0-report}.md` and `tests/evidence/INDEX.md`. No host configuration was changed, nothing was installed, and no VM was created.

## What Phase 0 established
- **Isolation is feasible natively, and nothing else enforces it.**
  - 86Box v6.0 will dial any IPv4 host:port, and its dial-in listener binds all interfaces.
  - A `sandbox-exec` profile allowing only `localhost:5401` blocked other ports and public IPs in a live probe.
  - 86Box.app has no App Sandbox entitlements, so the wrapper should apply. Whether 86Box itself runs normally under the profile is experiment E1.
- **The VM transport can be loopback-only with no guest egress.**
  - UTM 4.5.3 Emulated VLAN + "Isolate Guest from Host" = QEMU `restrict=on`.
  - The port forward must be typed `127.0.0.1`; a blank field binds 0.0.0.0.
  - In vmnet modes the same toggle does something else (`isolated=on`), so those modes aren't used.
  - UTM has no snapshots, so checkpoints are APFS clones.
- **pppd `notty` under socat EXEC is the right transport.**
  - `notty` implies `local` and `nodetach`. `noctty` doesn't exist.
  - socat `max-children` queues extra callers in the backlog rather than refusing them.
  - Debian 13 ships **pppd 2.5.2, which has open remote CVEs**. Decision D10 needs your call.
- **The brief needed corrections** (`research.md` §3):
  - v6.0 never sends `BUSY`.
  - The `0.0.0.0` built-in service is SLIP-only.
  - Modem sounds and the automation socket are master-only (Phase 1b needs a nightly).
  - **Dynamips 0.2.26 has an arm64 JIT**, which helps the IOS branch.
  - GNS3 latest is 2.2.62, and its macOS GUI is now Apple Silicon only.
  - The Win98 PPP log setting lives under the connection's Server Types.
- **Storage:** 141 GiB free now, against a 100 GiB floor. That leaves about 41 GiB of headroom for the 20 GiB budget.

## Unresolved: needs experiments, not more research
E1 86Box under the sandbox · E2 byte transparency and pacing · E3 pppd/socat lifecycle (EOF race, DTR, queued caller, ip-down overlap) · E4 Debian 13 on UTM QEMU, real no-egress, loopback-only listener, APFS checkpoint and CoW growth · E5 Win98 DUN ↔ pppd negotiation · E6 Docker/GNS3 firewall effects incl. IPv6 (Phase 2) · E7 86Box host cost · E8 IOS on dynamips ≥0.2.26 (Phase 2b) · E9 differencing VHDs. Details: `research.md` §4.

## Decisions for you at G0
See `decisions.md`. D1–D9 are recommended as written. **D10 (accept pppd 2.5.2 for Phase 1, rebuild 2.5.5 before Phase 4) needs your explicit choice.**

## Media details I need from you
The paths of your Win98 SE CD image, your 86Box ROM set and one IOS image (for optional 2b). I'll record the filename and SHA-256 in `research.md`. Nothing gets copied into the repo.

## Phase 1 approval list (exact actions, each with its inverse)
Lab files outside the repo live under `~/RetroLab/{apps,roms,machines,checkpoints}`. Every host step checks the 100 GiB free-space floor first.

| # | Action | Command / method | Inverse |
|---|---|---|---|
| 1 | Create lab dirs | `mkdir -p ~/RetroLab/{apps,roms,machines,checkpoints}` | `rmdir` (when empty) |
| 2 | Get 86Box v6.0 (official release, not brew) | Download `86Box-macOS-x86_64+arm64-b9001.zip` from https://github.com/86Box/86Box/releases/tag/v6.0, check SHA-256 against the GitHub asset digest, unzip to `~/RetroLab/apps/86Box-6.0/`. `/Applications/86Box.app` (4.0) stays untouched. | Delete `~/RetroLab/apps/86Box-6.0/` |
| 3 | Get Debian 13 arm64 netinst | `curl -LO` the current `debian-13.*-arm64-netinst.iso` + `SHA256SUMS` + `SHA256SUMS.sign` from https://cdimage.debian.org/debian-cd/current/arm64/iso-cd/ into `~/development/retro-net-media/`. Verify the checksum (and the GPG signature if the key is available). | Delete files |
| 4 | Create VM `retrolab` | UTM GUI, done by you or by me through computer use with your OK: Virtualize → Linux, QEMU backend (not Apple Virtualization), 2 vCPU, 1536 MB, 16 GB disk, NIC = Emulated VLAN, port forwards `tcp 127.0.0.1:5401 → :5401` and `tcp 127.0.0.1:2222 → :22`, **Isolate off only for the install window** (D11) | Move the `.utm` bundle aside (never delete) |
| 5 | Install Debian, minimal + SSH server | Interactive installer; synthetic admin user, key-based SSH | Restore checkpoint `p1-baseline-pre` (empty disk) |
| 6 | Packages in VM (install window) | `apt-get install --no-install-recommends ppp socat busybox nftables tcpdump python3` | `apt-get purge …` |
| 7 | Close the install window | UTM: Isolate Guest from Host **on**, restart VM. Run E4 / T1-N07 (no egress v4/v6) and T1-N06 (`lsof -iTCP -sTCP:LISTEN` on host shows only 127.0.0.1:5401 and :2222) | Toggle off (only in a new approved window) |
| 8 | Checkpoint `p1-baseline` | VM stopped → `cp -c -R <bundle> ~/RetroLab/checkpoints/p1-baseline/` + `git tag p1-baseline` | Remove checkpoint dir (owner approval) |
| 9 | Repo files (no system change) | `infrastructure/host/86box-sandbox.sb`, `infrastructure/host/run-86box.sh` (fail-closed, `--dry-run`, self-test), `isp/ppp/peers/retro-line`, `isp/ppp/*.example`, `isp/ppp/systemd/retro-line1.service`, `isp/nas/{nas0.netdev,nas0.network,nft-p1.nft,99-retro.conf}`, `isp/services/www-test/index.html`, `machines/templates/win98-dialup.cfg.tmpl`, `docs/runbooks/win98-dun-setup.md`, `tests/e2_byte_probe.py` | `git revert` |
| 10 | 86Box machine `win98-dialup` | Render the cfg into `~/RetroLab/machines/win98-dialup/` (i430TX, P-MMX 233, 64 MB, S3, SB16, **no NIC**, PS/2, COM2 modem 115200, Telnet off, listen 0, phonebook `5550142 127.0.0.1:5401`) + an empty dynamic VHD (≈2 GB max) | Move the dir aside |
| 11 | E1 sandbox run | Start 86Box **only** via `run-86box.sh`; T1-N00 (fail-closed) first | — |
| 12 | Win98 SE install | **You** install by hand from your media (no unattended install), then checkpoint `win98-clean` | Restore checkpoint |
| 13 | Isolation suite | T1-N01..N07 against a VM-side byte logger (`tests/e2_byte_probe.py` on 5401). **No pppd until all pass.** Host-side `sudo tcpdump -ni en0` for evidence (sudo: approved per run) | — |
| 14 | E2 probes | Byte logger in the VM; guest-side DOS terminal tool sends and receives 256-byte patterns | — |
| 15 | NAS config in VM (root via SSH) | Install the repo files into `/etc/ppp/peers/`, `/etc/ppp/pap-secrets` (synthetic, mode 600), `/etc/systemd/system/`, `/etc/systemd/network/` (nas0 10.64.0.1/32), `/etc/nftables.conf`, `/etc/sysctl.d/99-retro.conf` (`ip_forward=0`), busybox httpd on 10.64.0.1:80; `systemctl enable --now retro-line1 nftables` | `systemctl disable --now …`, restore `p1-baseline` |
| 16 | PPP tests | T1-L*, T1-0x, with diagnostic `record` runs only for T1-09 | — |
| 17 | Checkpoint `p1-final` + `docs/phases/phase-1-report.md` | As in #8 | — |

Not requested: pf/LuLu (only if E1 fails, as a separate request), sudo on the host beyond tcpdump evidence runs, any Docker/GNS3 work (Phase 2).

## G0 checklist (owner)
- [ ] Approve D1–D9 (or amend)
- [ ] Choose D10 (pppd 2.5.2 now vs build 2.5.5)
- [ ] Supply media paths for hashing
- [ ] Approve the Phase 1 list above (all of it, or which items)
- [ ] Say who does the UTM GUI steps (#4, #7): you, or me via computer use

## G0 outcome (2026-12-04)
Approved by the owner: D1–D9 as written, **D10 = keep Debian pppd 2.5.2** for Phase 1 (rebuild 2.5.5 before Phase 4), and the Phase 1 list. Still open: media paths, and who does the UTM GUI steps.

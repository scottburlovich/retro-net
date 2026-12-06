# Phase 3 approval list: modem authenticity (draft, 2026-12-06)

Starting point: checkpoint `p2-final`. Goal (brief Phase 3 Branch A, plan amendment 9 "Phase 1b"): hear the call (dial tone, DTMF, ringback, handshake) and see period CONNECT speeds on an official 86Box development build. **The v6.0 baseline machine and app stay untouched.** Each step lists its commands and inverse; nothing runs until approved.

## Facts (checked 2026-12-06, source pinned)
- **Build:** modem sounds landed on master in PR #8813, merge `5e0d0b5` (2026-11-09). There is no tagged release since v6.0.
  - Official dev builds come from Jenkins https://ci.86box.net/job/86Box/. The newest is **b11402 = master `b0d8a70`**, artifact `86Box-macOS-x86_64+arm64-b11402.zip`.
  - **No checksum or signature is published.** We record our own SHA-256 and pin the build number.
- **Sounds:** synthesized, with no asset or ROM files (`src/device/modem/modem_sound.c@5e0d0b5#L36-L190`).
  - Events: dial tone, DTMF, ringback, busy, ring, and a V.21–V.92 handshake.
  - `ATM0/1/2/3` and `ATL` are honoured.
  - Config keys `sound_region` and `sound_standard` (`net_modem.c@b0d8a70#L4937-L4990`).
  - With full handshake sound, CONNECT arrives several seconds later than today.
- **Isolation-relevant changes since v6.0** (`net_modem.c@b0d8a70`):
  - Direct dialling (hostname, IP:port) is unchanged.
  - The local-IP aliases are now `0.0.0.0`, `0000` and `000000000000`, with a built-in PPP/SLIP/CSLIP/MS-RAS service on the 86Box network card.
  - `listen_port` still binds INADDR_ANY.
  - A new char-device modem backend exists (`src/char/char_modem.c`).
  - The built-in FTP/SMB/TFTP/IPX/PPTP services are compiled off by default.
  - **This is a new binary, so the full T1-N suite is mandatory before it may dial pppd**, with the new aliases added.
- **Speed:** CONNECT and pacing follow the DTE rate, measured from the UART and capped at the configured `baudrate` (`#L1247-L1267`). Per-machine baud is the native speed model.
- **ROMs:** v6.0 ROMs probably still work for our board (i430TX). Not confirmed; the roms repo has "7.0" pre-releases.

## 1. Download and pin the dev build (host, owner approval for the download)
```
mkdir -p ~/RetroLab/downloads/86box-b11402 && cd ~/RetroLab/downloads/86box-b11402
curl -fLO https://ci.86box.net/job/86Box/11402/artifact/<path from the build page>/86Box-macOS-x86_64+arm64-b11402.zip
shasum -a 256 86Box-macOS-x86_64+arm64-b11402.zip        # recorded in docs/versions.md and research.md
ditto -x -k 86Box-macOS-x86_64+arm64-b11402.zip ~/RetroLab/apps/86Box-b11402/
codesign -dv ~/RetroLab/apps/86Box-b11402/86Box.app 2>&1 | head -5; codesign -d --entitlements - …   # must show no App Sandbox entitlement
```
- The download goes into its own new directory, and nothing in it is run before the launcher self-test.
- Inverse: delete `~/RetroLab/apps/86Box-b11402` and the download directory. v6.0 is untouched.

## 2. A separate subscriber clone (host files only)
- `cp -c -R ~/RetroLab/machines/win98-dialup ~/RetroLab/machines/win98-dialup-p3`. This is an APFS clone, about 0 bytes at first.
- In the clone's `86box.cfg`, keep the modem on COM2 with `net_type none` and `listen_port 0`, and add `sound_region` and `sound_standard`. The exact section is confirmed by letting the new build save its settings once.
- Launcher: `RETRO_86BOX=~/RetroLab/apps/86Box-b11402/86Box.app/Contents/MacOS/86Box run-86box.sh ~/RetroLab/machines/win98-dialup-p3`. The env var already exists.
- The launcher gains a refusal: any non-modem serial/char backend that names `modem`, and any `connection_type` key. Its self-test runs first, unchanged.
  - **Executed (deviation):** the launcher refuses any `= modem` line other than `net_0N_card` (checked with a `serial2_device = modem` cfg, which was refused). `connection_type` is **not** refused: the new build may write that key itself, and with `net_type none` the modem has no network backend whatever it says. T1-N on the new build is what proves this.
- Inverse: move the clone to `checkpoints/displaced/` and revert the launcher with git.

## 3. Isolation on the new build (mandatory, no waiver)
- T1-N00–N07 with the same captures as the gate runs. The dial list adds `ATDT0000` and `ATDT000000000000`.
- The guest must never get IP beyond the emulator: with `net_type none` the built-in PPP server has no backend.
- If anything fails: stop, and the dev build is not used.

## 4. Native authenticity (Branch A), no NAS change
- **T3-01:** audio matches call state: dial tone → DTMF → ringback → handshake → silence after CONNECT with `ATM1`; `ATM0` gives silence. Your ears are the oracle; the modem log gives the timestamps.
- **T3-02:** CONNECT appears before LCP (pppd log after CONNECT in the guest modem log). No PPP regressions: CHAP, IPCP and T2-01/02 still pass.
- **T3-03:** per-machine speed. Set the clone's baud to 33600 → `CONNECT 33600`. Measure with the T1-11 method; it should land within ±10 % of 33600 minus framing. 28800 and 14400 optional. This also finishes the deferred T1-L03.

## 5. Optional: V.90 asymmetry at the NAS (only if wanted after step 4)
- `ip-up` adds `tbf` on `pppN` egress (downstream, e.g. 48 kbit/s) and IFB plus `tbf` for upstream (33.6). Profiles are chosen by username from `isp/ppp/line-profiles`.
- No packages are needed (`tc` and `ifb` are in Debian), and it's deployed with `deploy-nas.sh`.
- Documented as throughput simulation, not modulation.
- Tests:
  - T3-04: ±10 % each way.
  - T3-05: no retransmit storm (count retransmits in the capture).
  - T3-06: no leaked IFB device after 20 calls, a `kill -9` and an auth failure (L09 style). This is the ip-down SIGTERM race noted in G1.
- Inverse: `deploy-nas.sh rollback <ts>`.

## Not in this phase
Patching 86Box for a separate reported carrier rate (Branch C) is done only if steps 4–5 fall short, and upstream first.

## Checkpoint
`p3-final`: both machines stopped, includes the new app and the clone, plus a signed tag.

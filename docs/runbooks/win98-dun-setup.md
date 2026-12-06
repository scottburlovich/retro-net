# Win98 SE dial-up subscriber setup (Phase 1)

## Machine
1. Unpack media (once): `bsdtar -xf "<Win98 SE archive>.7z" -C ~/development/retro-net-media`.
2. Build the boot floppy. The Win98 SE ISO is a non-bootable rip (no El Torito record at sector 17), so the BIOS boot order can't help. A: is DOS 6.22 Disk 1 with the Win98 CD driver added:
   - `bsdtar -xf "Microsoft MS-DOS 6.22 Plus Enhanced Tools (3.5).7z"` → `Disk1.img`, copied to `~/RetroLab/machines/win98-dialup/dos622-cdboot.img`.
   - From the ISO: `bsdtar -xf <iso> win98`, then `cabextract -F oakcdrom.sys win98/BASE4.CAB`.
   - `hdiutil attach -nobrowse -imagekey diskimage-class=CRawDiskImage dos622-cdboot.img`. Copy `OAKCDROM.SYS` in with `cp -X`. Write `CONFIG.SYS` (`DEVICE=OAKCDROM.SYS /D:MSCD001`, `LASTDRIVE=Z`) and `AUTOEXEC.BAT` (`MSCDEX.EXE /D:MSCD001`), both with CRLF line endings. Delete `.fseventsd`/`._*`, then detach.
3. Render the config and copy the phonebook:
   `mkdir -p ~/RetroLab/machines/win98-dialup && sed -e "s#@MACHINE_DIR@#$HOME/RetroLab/machines/win98-dialup#g" -e "s#@WIN98_ISO@#$HOME/development/retro-net-media/Windows 98 SE (101 - Retail Full).iso#" machines/templates/win98-dialup.cfg.tmpl > ~/RetroLab/machines/win98-dialup/86box.cfg && cp machines/templates/phonebook.txt ~/RetroLab/machines/win98-dialup/`
   - The config sets: modem = network card 1 on COM2 (115200, Telnet off, listen 0), `net_type none`, no real NIC, S3 Trio64V+, and `disk.vhd` (2 GB dynamic, IDE 0:0), which 86Box creates on first start.
4. Start **only** via `infrastructure/host/run-86box.sh ~/RetroLab/machines/win98-dialup`. The launcher refuses any NIC other than the modem, any `net_type` other than none, and a nonzero listen port.
5. Install Win98 SE by hand (no unattended install):
   - Boot from A:. The CD-ROM is C: until the hard disk is partitioned.
   - Run `FDISK` and create a primary DOS partition using the whole disk (2 GB FAT16, the DOS 6.22 limit). Reset the machine (Ctrl+Alt+Del).
   - If it then stops at "Missing operating system", the BIOS is trying C: first. Press Del at POST → BIOS Features Setup → Boot Sequence **A,C** → F10.
   - Run `FORMAT C:` (or `F` = `F.BAT`), then `D:\WIN98\SETUP /IS` (or `S` = `S.BAT`). The batch files exist because background keyboard automation can't send `:` or `\`. 86Box maps raw key codes, so Shift combos and typed strings fail; single named keys work.
   - Expected: "SU0650 Out of Memory" during the disk check (no HIMEM.SYS on the floppy). Choose **Continue**: the disk is freshly formatted.
   - Startup Disk: cancel the Insert Disk prompt and **eject A: first**, or setup would overwrite the boot floppy. With A: ejected, the reboot after file copying boots from C:.
   - When done, shut down and take checkpoint `win98-clean`.

## Dial-Up Networking (in the guest)
1. Control Panel → Modems → Add → "Don't detect my modem" → (Standard Modem Types) **Standard 56000 bps V90 Modem** on **COM2** (Win98 SE lists only K56Flex/V90/X2 variants of the 56000 standard modem). Properties: maximum speed 115200.
2. Modem Properties → Connection → Advanced → tick **Record a log file** (`C:\WINDOWS\Standard 56000 bps V90 Modem.log`).
   - Diagnostics → More Info reports "modem failed to respond": Win98 doesn't recognise the 86Box modem's `ATI` replies. Harmless. HyperTerminal (Direct to Com2) gets `OK`, and a DUN dial logs `ATZ`/`ATE0V1&C1&D2S0=0`/`ATM1X4` → OK and `CONNECT 115200` (log 2026-12-06).
3. Dial-Up Networking → Make New Connection "RetroNet", number **5550142** (no hyphen: 86Box ignores phonebook keys containing `-`).
4. RetroNet → Properties:
   - General: **untick "Use area code and Dialing Properties"**.
   - Server Types: PPP; untick "Log on to network"; untick "Enable software compression"; untick "Require encrypted password" (PAP first); untick NetBEUI and IPX/SPX; tick **Record a log file for this connection** (`C:\WINDOWS\PPPLOG.TXT`).
   - Server Types tab → **TCP/IP Settings…** button: server-assigned IP and name servers; IP header compression on; use default gateway on remote network.
5. No Ethernet adapter must exist (Device Manager). Remove "Dial-Up Adapter #2 (VPN Support)" if present.
6. Later, only for test T1-05 (MD5-CHAP, after PAP works): in Win98, Dial-Up Networking → right-click RetroNet → Properties → **Server Types** tab → tick the checkbox **Require encrypted password**, so Win98 won't fall back to PAP. On the NAS, in `/etc/ppp/peers/retro-line` (repo: `isp/ppp/peers/retro-line`), change `require-pap` to `require-chap`. Leave it unticked for initial setup.

Username `dialtest`; password from `local/secrets/ppp.env` (synthetic).

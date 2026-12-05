# Win98 SE dial-up subscriber setup (Phase 1)

## Machine
1. Render config:
   `mkdir -p ~/RetroLab/machines/win98-dialup && sed "s#@MACHINE_DIR@#$HOME/RetroLab/machines/win98-dialup#g" machines/templates/win98-dialup.cfg.tmpl > ~/RetroLab/machines/win98-dialup/86box.cfg && cp machines/templates/phonebook.txt ~/RetroLab/machines/win98-dialup/`
2. Start **only** via `infrastructure/host/run-86box.sh ~/RetroLab/machines/win98-dialup`.
3. Settings: confirm the machine (ASUS TX97), CPU (Pentium MMX 233), and COM2 = Standard Hayes-compliant Modem (baud 115200, Telnet emulation off, listen port 0, phonebook path set). Confirm **no network card**. Add a new ~2 GB IDE hard disk (VHD, dynamic) on 0:0. Mount the Win98 SE ISO on the CD-ROM.
   - Unzip the ISO to `~/development/retro-net-media/` first (it ships inside a .7z; `bsdtar -xf "<archive>.7z" -C ~/development/retro-net-media`).
4. Install Win98 SE by hand (no unattended install). Then shut down and take checkpoint `win98-clean`.

## Dial-Up Networking (in the guest)
1. Control Panel → Modems → Add → "Don't detect my modem" → (Standard Modem Types) **Standard 56000 bps Modem** on **COM2**. Properties: maximum speed 115200.
2. Modem Properties → Connection → Advanced → tick **Record a log file** (`C:\WINDOWS\ModemLog_*.txt`).
3. Dial-Up Networking → Make New Connection "RetroNet", number **5550142** (no hyphen: 86Box ignores phonebook keys containing `-`).
4. RetroNet → Properties:
   - General: **untick "Use area code and Dialing Properties"**.
   - Server Types: PPP; untick "Log on to network"; untick "Enable software compression"; untick "Require encrypted password" (PAP first); untick NetBEUI and IPX/SPX; tick **Record a log file for this connection** (`C:\WINDOWS\PPPLOG.TXT`).
   - TCP/IP Settings: server-assigned IP and name servers; IP header compression on; use default gateway on remote network.
5. No Ethernet adapter must exist (Device Manager). Remove "Dial-Up Adapter #2 (VPN Support)" if present.
6. For T1-05 (CHAP): tick "Require encrypted password" and switch the NAS to `require-chap`.

Username `dialtest`; password from `local/secrets/ppp.env` (synthetic).

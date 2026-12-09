# Period Linux dial-up subscribers (Phase 11.5)

Three desktops dial RetroNet like any other subscriber: Slackware 7.1 with KDE 1.1.2, Debian 2.2r0 "potato" with GNOME 1.0 and Enlightenment 0.16.3, and Red Hat 6.2 "Zoot" with KDE 1.1.2 (D22).

Hardware (`machines/templates/linux-dialup.cfg.tmpl`): tx97, Pentium MMX 233, 64 MB, S3 Trio64V+, SB16, PS/2 mouse, 2 GB IDE disk, ATAPI CD on hdc. The modem is on COM2 (`/dev/ttyS1`, 115200). COM1 is the automation port: guest commands write to `/dev/ttyS0`, and the host reads that output.

## Media
Owner folder `../retro-net-media/linux/`; hashes are in `docs/versions.md`.
- Debian: `debian-2.2/debian-2.2r0-i386-CD1.iso` and `CD2.iso` from cdimage.debian.org (MD5 matches `MD5SUMS`). CD1's El Torito image uses 2.88 MB floppy emulation, and the tx97 Award BIOS won't boot it. Boot from CD1's 1.44 MB images instead:
  `bsdtar -xf CD1.iso -C floppies --strip-components 5 'dists/potato/main/disks-i386/2.2.16-2000-07-14/images-1.44/rescue.bin' '…/root.bin'`, then `cp -c` each to `.img` (86Box picks the image type from the extension).
- Slackware: `slackware-7.1/tree/` (`slakware/` series with MD5s checked, `bootdsks.144/bare.i`, `rootdsks/color.gz`) from the slackware.com mirrors, plus `bare-1440.img` and `color-1440.img` padded to 1.44 MB. 86Box serves `tree/` as a virtual CD.

## Machine
1. `tools/linux-build.py <name> <cd-path>` renders `~/RetroLab/machines/<name>` and `~/RetroLab/build/<name>-setup`. It refuses to run if either exists or if the host has less than 100 GiB free. The PPP account comes from `local/secrets/ppp.env`, the `dial` user from `local/secrets/linux-guests.env`.
2. Start the machine only through `tools/auto86/guest.py` (`Guest.launch`), which runs `infrastructure/host/run-86box.sh --automation --hold`. Set the BIOS boot order with `guest.award_boot_a_first(a, prompt, seq="A,C")`. The prompt function must raise on timeout; a prompt that only returns False hides a missing BIOS option.

## Slackware 7.1
- Boot `bare-1440.img`, then swap in `color-1440.img` when asked for the root disk. Partition with `fdisk` (`t` takes a partition number first), then run `setup`: source CD-ROM `/dev/hdc`, install every series, kernel from bare.i, LILO in the MBR, modem `/dev/ttyS1`, PS/2 mouse, no gpm, loopback-only networking, hostname `slack71.retronet.test`, KDE as the default desktop.
- Slackware starts httpd, samba, sendmail and nfsd. Only lab addresses can reach them, which is true to the period.

## Debian 2.2
- Boot `rescue.img`, press Enter at `boot:`, then load `root.img`. dbootstrap: keyboard qwerty/us.
- cfdisk refuses a blank disk ("Bad signature"). Partition on VT2 (Alt+F2) with `fdisk /dev/hda`: geometry 128 heads × 520 cylinders; hda1 cylinders 1–490 (Linux, bootable), hda2 491–520 (swap, type 82). Answer **No** when dbootstrap offers to wipe the table.
- Swap on hda2 and ext2 on hda1 (keep 2.0 compatibility, skip the bad-block scans). Kernel and base come from the CD (`/instmnt`, default archive). Skip device modules. Hostname `deb22`. Clock not GMT (86Box gives local time). LILO in the MBR. Eject the floppy, then reboot.
- base-config:
  - passwords: MD5 and shadow on; root password from `GUEST_ROOT_PASS`; no user yet (setup.sh creates it); remove PCMCIA; no PPP for the install;
  - apt: CD1, then CD2;
  - tasksel (simple): Dialup, GNOME Desktop, GNOME Apps, GNOME Net, X Window System Core;
  - anXious: S3 server, rxvt, Enlightenment, no xdm, PS/2 on `/dev/psaux`, 16 bpp at 800x600 (setup.sh replaces XF86Config anyway);
  - lynx homepage `http://www.retronet.test/`; esd: no sound hardware;
  - leafnode: `news.retronet.test`, via PPP, don't fetch groups now;
  - debconf: Dialog frontend, critical priority;
  - eximconfig: (2) smarthost, visible name `deb22.retronet.test` (not `retronet.test`, or mail to other members stays local), smarthost `smtp.retronet.test`;
  - wvdial: no; S3 as the default X server.
  - Swap discs when apt asks. The first apt pass leaves about 10 GNOME packages unconfigured (dependency order); answer Yes to base-config's retry, then check that `dpkg --audit` is empty.
- The console blanks after 10 idle minutes, so press Shift before screenshots. Ctrl+Alt+F1 from X needs the keys held with emulator steps between them (`key down` 0x1d, 0x38, 0x3b, each followed by `step 200 paced`).

## Red Hat 6.2
- Media: the owner's `red-hat-linux-6.2-cd1.iso` (install; CD2 is sources, CD3 docs). The BIOS has no CD-first order, so boot CD1's `images/boot.img` (extracted to `linux/redhat-6.2/images/`) with A,C.
- At `boot:` type `text`. English, us keyboard, local CD-ROM, **Install KDE Workstation**, Initialize the blank disk, automatic partitioning, hostname `rh62.retronet.test`. F12 moves to the next screen: in the hostname box Tab lands on Back.
- Mouse: Generic 3 Button PS/2 (detected). US/Eastern, hardware clock not GMT. Root password from `GUEST_ROOT_PASS`, no user. X probe: S3 Trio64, S3 server. No boot disk. Xconfigurator: Custom monitor, 800x600 @ 60 Hz range, 50-90 vertical, default mode, skip the X test. Eject the floppy, reboot to a console login.
- Red Hat's XFree86 checks console ownership through PAM (`/etc/pam.d/xserver`), so start X from a console login as dial (Alt+F2), not with `su` from root's shell. The desktop needs `~dial/.xinitrc` = `exec startkde`.

## Setup (all)
`cd load 0 ~/RetroLab/build/<name>-setup`, then as root: `mount -t iso9660 -o ro /dev/hdc /mnt/floppy && sh /mnt/floppy/setup.sh` (prints `RETRO-LINUX-SETUP-OK`). In the installed Slackware, floppy reads time out, so the setup folder goes on the virtual CD. The script:
- saves `*.pre-retro` copies;
- writes XF86Config. Slackware links `X` to the setuid `XF86_S3`; Debian's setuid wrapper (`/etc/X11/Xserver`) and Red Hat's `/etc/X11/X` link are left alone;
- writes `/etc/ppp/peers/retronet`, the chat script, chap-secrets and resolv.conf;
- installs `/usr/local/bin/dialup` and `hangup`;
- creates `dial` in the uucp, dialout and dip groups that exist on that distribution.

Inverse: restore the `*.pre-retro` files, `userdel -r dial`, and remove the two scripts and the peer files.

## Test (T11-5L)
Run the guest at wall-clock speed (`step N paced`), or the NAS's LCP echo drops the call.
1. `dialup` → `inet addr:10.64.1.10`.
2. `ping -c 4 www.retronet.test`, then `lynx -dump http://www.retronet.test/` shows "RetroNet Home Page".
3. Desktop as `dial`:
   - Slackware: `startx` with `/usr/X11R6/bin` on PATH, then `kfmclient openURL http://www.retronet.test/`. Netscape is installed but not used: Communicator 4.x asks for licence acceptance on first start, and the lab doesn't accept licences on the owner's behalf (not checked on this install).
   - Debian: `~/.xsession` = `exec gnome-session`, `startx`, then gnome-terminal running lynx.
   - Red Hat: console login as dial, `startx`, then `kfmclient openURL http://www.retronet.test/` (DISPLAY :0).
4. `hangup` → the NAS CDR shows `connected` for the dialtest account.

## Red Hat 6.2 server: ISP2's www.bluewave.test (Phase 11.11, D23)
1. Machine: `mkdir ~/RetroLab/machines/rh62-www`, then render `machines/templates/linux-server.cfg.tmpl` into it (@MACHINE_DIR@ = that folder, @CD@ = CD1). It has no network card at all. Setup folder: `mkdir -m 700 ~/RetroLab/build/rh62-www-setup` and copy `isp/gns3/isp2/www-rh62/setup.sh` and `isp/gns3/isp2/www/html/index.html` into it.
2. Boot CD1's `images/boot.img` with A,C. At `boot:` type `text`. English, us, **Install Server System**, Initialize, automatic partitioning, hostname `www.bluewave.test`, mouse as detected, US/Eastern **with** "Hardware clock set to GMT" (QEMU's RTC is UTC), root password `GUEST_ROOT_PASS`, no user. No package or network screens follow; LILO goes to the MBR in linear mode. No boot disk, eject the floppy, reboot.
3. As root: `mount -t iso9660 -o ro /dev/hdc /mnt/floppy && sh /mnt/floppy/setup.sh` prints `RETRO-RH62-WWW-SETUP-OK`. Then `halt`.
4. Image: copy `disk.vhd` into the VM (`/var/tmp`), then `sudo -u gns3 qemu-img convert -f vpc -O qcow2 /var/tmp/rh62-www.vhd /var/lib/gns3/images/QEMU/rh62-www.qcow2` (needs the Phase 11.11 install-window packages).
5. `python3 isp/gns3/build-isp1.py up` creates the QEMU `WWW2` node (RTL8139 NIC, IDE disk, linked clone). It answers HTTP about 50 s after start. Check with `exec 3<>/dev/tcp/10.67.0.80/80` from the VM (it has no curl), then run `labctl test t9`.
- Replacing the base image under a running linked clone breaks the overlay: stop the node, move its `project-files/qemu/<id>/hda_disk.qcow2` and the old base aside, convert, then start the node (GNS3 recreates the overlay).
- Console for debugging: the node has none. The QEMU monitor (127.0.0.1 inside the VM, port in `ss -lntp`) takes `screendump /tmp/x.ppm` and `sendkey`.

# Pinned versions (retrolab VM unless noted)

Recorded 2026-12-06 during the Phase 2 install window. Containers are referenced only by digest.

## Debian 13 packages
- busybox-static 1:1.37.0-6+b9 (replaced busybox: GNS3 Docker nodes need a static busybox; also serves retro-www httpd)
- containerd 1.7.24~ds1-6+deb13u1
- docker-cli 26.1.5+dfsg1-9+deb13u1+b1
- docker.io 26.1.5+dfsg1-9+deb13u1+b1
- nftables 1.1.3-1
- pipx 1.7.1-1
- ppp 2.5.2-1+1
- runc 1.1.15+ds1-2+deb13u1
- socat 1.8.0.3-1+deb13u1
- tcpdump 4.99.5-2

## Built or installed outside apt
- ubridge 1.3.3: GNS3/ubridge tag v1.3.3 = a0ceba278173a629f299fd48424310d2b27c51a3, built in the VM, `/usr/local/bin/ubridge` root:root 755, caps `cap_net_admin,cap_net_raw,cap_bpf=ep`
- dynamips 0.2.26 (Phase 11.4): GNS3/dynamips tag v0.2.26 = 240add2841957240133df4dfc06f6a30eb1d36b6, built in the VM with `DYNAMIPS_CODE=stable DYNAMIPS_ARCH=nojit`, `/usr/local/bin/dynamips` sha256 04f6ca5ce570a9e402de134c917cc45ea00836c439b25918bf764a8b4dc08812 (reports `0.2.26-nojit/Linux stable`). The arm64-JIT build that crashes is kept as `/usr/local/bin/dynamips-0.2.26-arm64jit` (sha256 6ca980ee45871d312ed32e6bc691d34a55ad8a96a89de6b7b38bed6cfddca61b) to reproduce the bug
- Cisco IOS (owner media, not in git): `c2600-adventerprisek9-mz.124-15.T14.image` md5 483e3a579a5144ec23f2f160d4b0c0e2 (matches the shipped .md5sum), in `/var/lib/gns3/images/IOS/`; Idle-PC 0x8028043c
- gns3-server 2.2.62: `pipx install gns3-server==2.2.62` as user `gns3` (`/var/lib/gns3/.local/bin/gns3server`)

## Container images (arm64)
- FRR 10.7.1: `quay.io/frrouting/frr@sha256:e995beaa50fdc9edb35eadcfefa29b7f062cc06f2b812613789b68fa541554d2`
- nginx 1.30.8: `nginx@sha256:8eb04fe3b385090e9aa02961f77398ad09b6bf33ab07f6669a5bb7acce22c0d3` (stable-alpine)
- Alpine 3.25.0: `alpine@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc`
- retro-dns:1 (unbound 1.26.2 on the Alpine digest above, `isp/services/dns/Dockerfile`): image id `sha256:b0b44f6a147d82b9f2c14ee5f266d2c608057aa0b484a20845dc836c9356b518` (local build, no registry digest)

- Debian trixie-slim: `debian@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0`
- Phase 6 local builds (`isp/services/*/Dockerfile`, tag `:1`): retro-www (nginx digest + vsftpd 3.0.5), retro-mail (Alpine digest + postfix 3.11.8 + dovecot 2.4.5), retro-irc (ngircd 28), retro-news (trixie-slim + inn2 2.7.3-1)
- Phase 10 local builds: retro-r1:1 (FRR digest + Alpine net-snmp, `isp/services/r1/`), retro-mail:2 (adds postfix-pgsql 3.11.8, dovecot-pgsql 2.4.5), retro-aaa:2 (NOC radtest client). Earlier tags (`retro-mail:1`, `retro-aaa:1`) stay as the inverse.

## NOC VM `noc` (Phase 10, Debian 13 arm64; `tests/evidence/T10-BUILD-20261207/noc-window.out`)
- nginx 1.26.3-3+deb13u12, fcgiwrap 1.1.0-16+b1, python3-django 4.2.30, python3-psycopg2 2.9.10, gunicorn 23.0.0
- nagios4 4.4.6-4.1+deb13u2 (+ monitoring-plugins-basic 2.4.0), mrtg 2.17.10, smokeping 2.8.2, snmp 5.9.4, rsyslog 8.2504.0, nfdump 1.7.5
- gitweb/git 2.47.3, postgresql-client 17, freeradius-utils 3.2.7
- NAS additions: snmpd 5.9.4, softflowd 1.1.1, rsyslog 8.2504.0
- Phase 7 NAS addition: lrzsz 0.12.21rc-0.2+deb13u1 (`sz`/`rz`, `tests/evidence/T7-20261207/window.log`)
- Phase 7 BBS: Synchronet 3.21e, git tag `sbbs321e` = d2a6dcb27169796c3931f81c22b90d656d32bd97 (gitlab.synchro.net/main/sbbs), built on arm64 in `/sbbs` (`tests/evidence/T7-SBBS-20261207/window.log`). The build deps are installed and then purged in the same window (`roles/nas_window`). The runtime libraries kept: libarchive13t64, libncursesw6, libnspr4, libcap2, libssl3t64, libsqlite3-0

## Host
- 86Box v6.0, UTM 4.5.3 (see research.md inventory)
- 86Box dev build b11402 (7.0.0.11402, master b0d8a70): `86Box-macOS-x86_64+arm64-b11402.zip` from ci.86box.net job 86Box #11402, sha256 `145baae00bf1039355b3f70316f56ea67df7bc5592c3fba6f72476b869c7b53a` (our hash; no published checksum). Notarized, Developer ID Application: Miran Grca (824AP7LZ7M), same team as v6.0, no App Sandbox entitlement. Installed at `~/RetroLab/apps/86Box-b11402/` (Phase 3 only)
- Phase 9: no new images or packages. T1 and R2 run `retro-r1:1`, ROOT and DNS2 `retro-dns:1`, WWW2 `retro-www:1`, SW3 the FRR digest (D16)
- Phase 11.3: retro-shell:1 (`isp/services/shell/`, Alpine digest above): alpine 2.26-r5, irssi 1.4.5-r9, lynx 2.9.3-r0, busybox-extras 1.38.0-r9 (`tests/evidence/T11-3-20261208/window.log`); local image id 15d493d6132f after two offline COPY-layer rebuilds
- 86Box local build `86Box-local-auto` (Phase 7): b0d8a70 + `tools/modem-sound/modem_sound.patch` + `tools/modem-busy/busy.patch` (patch sha256 95d4f831…edabf), `AUTOMATION=ON`, binary sha256 cb8692f3a18a53242389d44d26712402113aa37523c2b9fa74725c0f68775792. Previous build: `86Box-local-auto-p10`.

## Phase 11.6 period apps and 11.10 web cache
- Owner media (sha256, `../retro-net-media`, not committed): `Netscape Communicator 4.03 Standard (1997) (ISO).7z` d27e46245b3da104ac420bfa5ffb5f8232b99c2ac3bc942310237b80141b8a3d (setup build 4.03.1.97247, SETUP.INI); `Eudora Pro 2.1.2 for Windows (1995) (3.5-1.44mb).7z` d0ac2d1368e56f64daf37816fa7013c8af1d8f271fc9c01a4e9c0024a127b660 (EUDORA.EXE 706528 bytes, 1995-07-31 per SETUP.INF); `WS_FTP LE.7z` 443bbcaa87bb684b73335cd86555fab39d624d7afcfa064209fd290254ce118e (WS_FTP 5.06 per its About line; WHATSNEW.TXT covers 5.08); `mIRC 5.91.7z` 23ad1f90b8d2e7694056ec1483067f68a6dab7782dd3ec0cc7b18c4a935cfe51 (`T11-6-20261209/media-sha256.txt`)
- CACHE node: `nginx@sha256:8eb04fe3b385090e9aa02961f77398ad09b6bf33ab07f6669a5bb7acce22c0d3` (nginx 1.30.8, the pinned image WWW is built on; no new image). Harvest: Wayback Machine `id_` replay, nearest 1999-06-15, `T11-10-20261209/harvest.log`

## Phase 11.11 historic server (Red Hat 6.2 on QEMU)
- VM packages (install window 2026-12-08): qemu-system-x86 1:10.0.13+ds-0+deb13u1, qemu-utils 1:10.0.13+ds-0+deb13u1, ipxe-qemu 1.21.1+git20250501.dad20602+dfsg-1 (`T11-11-20261208/qemu-versions.txt`)
- Guest: Red Hat 6.2 Server class, kernel 2.2.14-5.0, apache 1.3.12-2 (Server header: `Apache/1.3.12 (Unix) (Red Hat/Linux) PHP/3.0.15 mod_perl/1.21`), inetd 0.16-4, sendmail 8.9.3-20 (`rpm -q` on the guest)
- `~/RetroLab/machines/rh62-www/disk.vhd` 7353064c9afea3b3550356bab305e3898a08f72a3541d64866ec924fb62bdda4 → `/var/lib/gns3/images/QEMU/rh62-www.qcow2` c12d9ea0968931c933422703b714fb2aa0c65ccb200e6d06a04bc42f1c91b044 (2147475456 bytes virtual). The first conversion, with the ne2k-pci alias, is kept as `rh62-www.qcow2.old-ne2k`

## Phase 11.5 subscriber media (sha256; owner folder `../retro-net-media`, not committed)
- `Microsoft MS-DOS 6.22 Plus Enhanced Tools (3.5).7z` 3e5916663284e39e793ef1dbec61c7893b20ece3a7a2847946f0b6624603d76f (owner)
- `Microsoft Windows 3.1 (3.10.103) (3.5).7z` 1669bd0a505024ed1b852c1d77a71fcbcbd6dcf4fddd78163e780c7778225cd5 (owner)
- `Trumpet Winsock 3.0 (5.25).7z` 7f67200b39df23c1511bb5db73d58e978631d4b5d08d00b095c9e03eac0601da (owner)
- `linux/debian-2.2/debian-2.2r0-i386-CD1.iso` 2b1d2b18a14ea1f62302aeb98caf1a7b9191a87c3591a42d8bbf0fe5ef1abf1f, `CD2.iso` a3d59eba4c2975507b86373445c064408c4032867d87e4892b24e3f09663a273: https://cdimage.debian.org/cdimage/archive/older-contrib/2.2/ (MD5 07a087e9…aa2e5 / 31c2a357…483985 match its MD5SUMS). Boot floppies: CD1 `dists/potato/main/disks-i386/2.2.16-2000-07-14/images-1.44/{rescue,root}.bin`
- `linux/slackware-7.1/tree/`: https://mirrors.slackware.com/slackware/slackware-7.1/ (redirects to mirror.slackbuilds.org); `slakware/` MD5s checked against the tree's lists; FILELIST.TXT 696279a365c7e3f67dc95818081555906c96ffed854cf5c9720242908d2a73cc; `bare-1440.img` f06eedd86980bf5e2a4bfecd9fb64c36a839036bd04ae779b8fa57c8cc7e3336, `color-1440.img` 9b76514fdd58be05ea4ce5855c81cf75f92d8fedde719e41342c25fdbe8d090d (bare.i and color.gz padded to 1474560 bytes)
- `red-hat-linux-6.2-cd1.iso` a7d818a5ec11540c8a1483f00e80d628f205f5a31d777607ced094eeeda7f749, `cd2.iso` fc620a9c287c5dbccd6da5514e5ea422f14a251bd359c011721bc343f59b2a5a, `cd3-docs.iso` f09066a3050e5b0f5586f71d03ff324b8383d65f39753b43ac8fe0fa24fbfcb2 (owner; volume sizes match file sizes; boot floppy CD1 `images/boot.img`)
- `redhat-6.2-alpha.iso` 09d87644ca47308814ccc54c07e75189eb84d6eb9df2e2539db3b5b4d8e50038 and `Red Hat Linux Release 6.2 - Install i386.iso` f4d0342b9ec4c8283482d427c79a0b30b49016f23467dc9002780bc784dcefc4 (owner; Alpha build / truncated, unused)
- Guests: Slackware 7.1 (kernel 2.2.16, XFree86 3.3.6, KDE 1.1.2; FILELIST.TXT lines 3631, 3687); Debian 2.2r0 (kernel 2.2.17 on the installed system per modprobe paths, XFree86 3.3.6-10, GNOME 1.0.55, Enlightenment 0.16.3, lynx 2.8.3rel.1, exim 3.12); Red Hat 6.2 (kernel 2.2.14-5.0, kdebase 1.1.2-33, ppp 2.3.11-4, XFree86-S3 3.3.6-20, netscape-communicator 4.72-6: `rpm -q` on the guest); Windows 3.1 3.10.103 on MS-DOS 6.22, Trumpet Winsock 3.0

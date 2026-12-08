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

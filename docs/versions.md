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
- gns3-server 2.2.62: `pipx install gns3-server==2.2.62` as user `gns3` (`/var/lib/gns3/.local/bin/gns3server`)

## Container images (arm64)
- FRR 10.7.1: `quay.io/frrouting/frr@sha256:e995beaa50fdc9edb35eadcfefa29b7f062cc06f2b812613789b68fa541554d2`
- nginx 1.30.8: `nginx@sha256:8eb04fe3b385090e9aa02961f77398ad09b6bf33ab07f6669a5bb7acce22c0d3` (stable-alpine)
- Alpine 3.25.0: `alpine@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc`
- retro-dns:1 (unbound 1.26.2 on the Alpine digest above, `isp/services/dns/Dockerfile`): image id `sha256:b0b44f6a147d82b9f2c14ee5f266d2c608057aa0b484a20845dc836c9356b518` (local build, no registry digest)

## Host
- 86Box v6.0, UTM 4.5.3 (see research.md inventory)

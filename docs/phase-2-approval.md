# Phase 2 approval list (draft, 2026-12-06)

Starting point: checkpoint `p1-final` (tag `p1-final`); both machines stopped. Each step lists its exact commands and its inverse. Nothing here runs until you approve it. **86Box stays off from step 1 until the T1-N re-run in step 6 passes.**

Package versions checked on packages.debian.org (trixie, arm64), 2026-12-06: `docker.io` 26.1.5+dfsg1-9+deb13u1, `pipx` 1.7.1-1, `libpcap-dev` 1.10.5-2. **ubridge is not in Debian**, so it's built from GNS3's tag v1.3.3. gns3-server v2.2.62 comes from PyPI via pipx (D6).

## 1. Free-space guard and pre-change snapshot (host + VM, read-only)
```
df -g / | awk 'NR==2 && $4<100 {print "BELOW FLOOR"; exit 1}'
```
After the VM boots (step 2), save its state for the E6 diffs to `tests/evidence/E6-20261207/before/`: `nft list ruleset`, `ip -d link`, `ip route`, `ip -6 route`, `ss -lntup`, `/usr/sbin/sysctl -a`.
Inverse: none (read-only).

## 2. VM changes while stopped (edit `~/RetroLab/vms/retrolab.utm/config.plist`)
- Memory 1536 → **3072 MB**. Docker + gns3server + 3 containers won't fit in the current 1.5 GB. Phase 1 measured 359 MB RSS. The host has 64 GB.
- Add port forwards bound to `127.0.0.1` only: **3080** (GNS3 API) and **5000–5009** (node consoles), on top of 2222 and 5401.
- **Isolate off** for the install window (D11).
- Do it with a small script, `infrastructure/host/edit-retrolab-utm.py --dry-run|apply` (Python `plistlib`, VM must be stopped). The same change goes into `make-retrolab-utm.py`.
- Check after boot: `lsof -nP -iTCP -sTCP:LISTEN | grep QEMU` must show 127.0.0.1 only.
- Inverse: restore `config.plist` from `p1-final` (the script also keeps a `.bak`).

## 3. Install window: packages (Isolate off, 86Box off)
Write the Docker config **before** installing, because the package starts dockerd straight away and would otherwise create docker0 and iptables rules:
```
sudo mkdir -p /etc/docker
echo '{"iptables":false,"ip6tables":false,"ip-forward":false,"bridge":"none","ipv6":false}' | sudo tee /etc/docker/daemon.json
sudo apt-get update
sudo apt-get install --no-install-recommends docker.io pipx git build-essential libpcap-dev libcap2-bin
```
Build ubridge with the version pinned:
```
git clone --depth 1 --branch v1.3.3 https://github.com/GNS3/ubridge /tmp/ubridge
make -C /tmp/ubridge && sudo make -C /tmp/ubridge install    # installs /usr/local/bin/ubridge with setcap cap_net_admin,cap_net_raw
```
Install gns3-server as its own user:
```
sudo useradd -r -m -d /var/lib/gns3 -s /usr/sbin/nologin -G docker gns3
sudo -u gns3 -H pipx install gns3-server==2.2.62
```
Pull the images. Record each digest in `docs/versions.md`, and from then on refer to images only `@sha256:…`:
```
sudo docker pull quay.io/frrouting/frr:10.7.1
sudo docker pull <nginx image>     # HTTP only; tag chosen and pinned at pull
sudo docker pull <unbound/nsd image>
dpkg -l docker.io pipx | tail -2 > versions; ubridge -v; gns3server --version
```
Inverse:
- `sudo apt-get purge docker.io pipx build-essential libpcap-dev && sudo apt-get autoremove`
- `sudo rm -rf /etc/docker /var/lib/docker /usr/local/bin/ubridge`
- `sudo userdel -r gns3`
- Or restore `p1-final`.

Note: anyone in the `docker` group is effectively root. Acceptable here because it's confined to the isolated VM, and only the `gns3` service user is in it.

## 4. Close the install window
Shut down the VM → **Isolate on** (the step 2 script, `--isolate`) → boot.
Inverse: none needed (this restores the safe state).

## 5. gns3server config and NAS firewall (repo files, deployed with `deploy-nas.sh`)
- `isp/gns3/gns3_server.conf`:
  - `host = 10.0.2.15` (the slirp address that the hostfwd reaches; never 0.0.0.0), `port = 3080`.
  - `console_start_port_range = 5000`, `console_end_port_range = 5009`.
  - `allow_remote_console = False`, `ubridge_path = /usr/local/bin/ubridge`.
  - Auth on, with a synthetic password in `local/secrets/`.
- `isp/gns3/gns3server.service`: runs as user `gns3`.
- `isp/nas/nftables.conf`:
  - input from `10.0.2.2` also allows TCP 3080 and 5000–5009.
  - Everything else is still dropped. That includes the UDP tunnel ports 20000–30000, which always bind 0.0.0.0 (research: GNS3 bind addresses).
- `deploy-nas.sh` gains these files in its list, so `rollback <ts>` undoes them.
- Inverse: `deploy-nas.sh rollback <ts>`.

## 6. Isolation and E6 evidence (mandatory, no waiver)
- Save the after-snapshot (same commands as step 1) **after install**, **after `systemctl restart docker gns3server`** and **after a VM reboot**, then diff each against before.
- Expected: no docker0, no new nft/iptables tables, ip_forward still 0, IPv6 still off.
- Then run the full T1-N suite with the guest (same dial list as the G1 run) and the Phase 1 regression (one CHAP call + IE page).
- Inverse: none (read-only). On any failure, stop: GNS3 and Docker stay disabled and 86Box stays off until it's fixed.

## 7. Topology (repo-defined, after step 6 passes)
- Build the project through the GNS3 API with a script in the repo (`isp/gns3/build-isp1.py --dry-run`): R1 FRR → switch → DNS + WWW.
- On the NAS side, `eth-uplink` = a veth into `br-isp1-up`, with no other uplink. A Cloud node attaches R1 to it.
- NAS `ip_forward=1`, with forward rules `ppp+ ↔ eth-uplink` only. pppd `ms-dns 10.65.0.53`.
- Both go out through `deploy-nas.sh` (new backup ts).
- Then T2-01..07 and the isolation re-run after the topology change (T2-N).
- Inverse: delete the GNS3 project through the API, then `deploy-nas.sh rollback <ts>`.

## 8. Optional: GNS3 GUI on the Mac
- GNS3 2.2.62 macOS DMG (Apple Silicon only) from the official GitHub release, checksum verified, into `~/RetroLab/apps/`. It connects only to `127.0.0.1:3080`.
- **Recommendation: skip for now.** Step 7's API script makes the topology reproducible without it.
- Inverse: delete the app copy.

## Storage
Expected growth: images about 0.5 GiB, Docker and packages about 0.5 GiB. The lab stays well under 20 GiB. Free-space floor 100 GiB (139 GiB now).

## Checkpoints
`p2-installed` after step 6 passes; `p2-final` at G2. Both machines stopped, per D8.

## Executed 2026-12-06 (steps 1–6, approved by owner)
Deviations from the draft above, each found during execution:
- `docker.io` only *recommends* the CLI, so `docker-cli` was added.
- `make install` left ubridge labadmin-owned and group-writable. It was fixed to root:root 755, and the capabilities were set again.
- GNS3 Docker nodes need a static busybox. `busybox-static` replaced `busybox` (owner's choice), in a second install window.
- gns3server writes `gns3_controller.conf` next to its config, so the config lives at `/var/lib/gns3/gns3_server.conf` (640 root:gns3), not `/etc/gns3`.
- `deploy-nas.sh` now restarts nftables and gns3server; `enable --now` didn't reload a running service.
- The gns3server unit waits for network-online and retries, because DHCP for 10.0.2.15 can arrive late at boot.
- UTM caches a registered VM's config, so the VM changes in steps 2 and 4 needed UTM quit and reopened (`make-retrolab-utm.py --update`).
- Evidence: E6-20261207, T1-N-P2-20261207 (INDEX.md). Steps 7–8 are not approved yet.

## Step 7 executed 2026-12-06 (approved by owner)
- GNS3 2.2's `ethernet_switch` is backed by Dynamips (the built-in one is a stub). SW1 is a Linux bridge in a Docker node instead, reusing the pinned FRR image, which ships iproute2.
- GNS3 fills a Docker node's `extra_volumes` from the image on first start, and the files stay root-owned while the node runs. `build-isp1.py` therefore runs: start, stop, write configs, start.
- The NAS routes only `10.65.0.0/16` via R1 and has no default route. Forwarding is `ppp+ ↔ br-isp1-up` for 10.64.1.0/24 only.
- GNS3 opens an unauthenticated aux shell per Docker node (10.0.2.15:5001–5004). It's reachable only through the 127.0.0.1 forwards, and the 86Box sandbox blocks the guest from it (T2-N).
- Evidence: T2-20261207 (INDEX.md).

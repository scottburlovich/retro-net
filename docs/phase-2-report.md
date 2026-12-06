# Phase 2 report: Gate G2 (2026-12-06)

Phase 2 is complete. The Win98 guest's genuine PPP session now reaches an ISP service LAN across real GNS3 links: NAS → GNS3 Cloud → **R1 (FRR 10.7.1)** → SW1 → DNS `10.65.0.53` (`retronet.test`) and WWW `10.65.0.80`. Isolation was re-proven after every change. Evidence: `tests/evidence/INDEX.md`. Changes from the approval list: `docs/phase-2-approval.md` ("Executed").

## Gate criteria
| Criterion | Tests | Result |
|---|---|---|
| Guest reaches DNS and the ISP site across the real router | T2-01, T2-02 (captures on NAS↔R1 and R1↔SW1) | passed |
| Return path, no NAT | T2-03: nginx sees 10.64.1.10 | passed |
| Router down breaks service | T2-04: R1 stopped, so homepage gets host-unreachable from the NAS | passed (NAS-page half not observed: IE served it from cache) |
| No bypass of isolation (mandatory) | T2-05, T2-06, T1-N/T2-N re-run after install and after topology; E6 diffs after install, restart, reboot and topology | passed |
| Phase 1 regression | T2-07: CHAP right and wrong, NAS page | passed |

## What Phase 2 established
- **E6:** Docker with `iptables/ip6tables/ip-forward:false, bridge:none, ipv6:false` (written before the package starts dockerd) leaves the firewall, bridges and forwarding untouched. GNS3 Docker nodes work through ubridge TAPs.
- **Requirements found:**
  - `docker-cli` (only recommended by docker.io).
  - `busybox-static`, which replaced `busybox` (GNS3 needs a static busybox).
  - A root-owned ubridge.
  - The gns3server config in the `gns3` user's home.
  - A unit that waits for DHCP.
- **GNS3 2.2 quirks:**
  - `ethernet_switch` needs Dynamips, so SW1 is a Linux bridge in a Docker node.
  - Docker volumes are filled from the image on first start, so configs are written after a start/stop cycle.
  - The project auto-opens and auto-starts: the topology came back by itself after a VM reboot.
- **NAS:**
  - The only route to the service LAN is `10.65.0.0/16` via R1. There is no default route.
  - Forwarding is `ppp+ ↔ br-isp1-up` for the subscriber pool only.
  - pppd hands out `ms-dns 10.65.0.53`.
- **Period detail:** IE 5 asked DNS for `www.msn.com` first; it was refused.

## Known exposure (accepted, loopback only)
GNS3 gives each Docker node an unauthenticated aux shell (10.0.2.15:5001–5004). Only the Mac's 127.0.0.1 forwards reach it, and the 86Box sandbox blocks the guest from it (T2-N).

## Storage
Host free space is 137 GiB (floor 100). Docker images are about 0.3 GB. `~/RetroLab` is about 12 GiB by `du`, with APFS clones counted in full.

## Next (after G2)
- Independent tracks: Modem (Phase 3), Subscribers (Phase 4, with the D10 pppd revisit), Services (Phase 6).
- Optional Phase 2b: IOS on Dynamips 0.2.26. That build would also give GNS3 its native switch.

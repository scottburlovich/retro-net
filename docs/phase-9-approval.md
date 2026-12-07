# Phase 9 approval list: second ISP, transit, miniature Internet (draft, 2026-12-06)

Starting point: the latest gate checkpoint. **Goal:** two independently routed ISPs and a transit backbone, using private ASNs and eBGP:
- ISP1 RetroNet (`retronet.test`);
- ISP2 BlueWave (`bluewave.test`);
- the backbone.

Each ISP has its own pool, number, credentials and services, and they reach each other only through BGP. Brief Branch A first. The exchange point and multihoming are Branch B, optional. Never peer with or announce to anything real.

## Plan (brief §6.1–6.2)
| | ISP1 (today) | ISP2 | Transit |
|---|---|---|---|
| ASN | 64601 | 64602 | 64600 |
| Block | 10.64.0.0/15 | 10.66.0.0/15 | 10.80.0.0/16 |
| NAS local / pool | 10.64.0.1 / 10.64.1.10–13 | 10.66.0.1 / 10.66.1.10–11 (2 lines) | — |
| Service LAN | 10.65.0.0/24 | 10.67.0.0/24 (DNS .53, WWW .80, MAIL .25) | root DNS `10.80.0.53` |
| Router | R1 FRR | R2 FRR, or IOS 2600 on Dynamips (Branch, needs E8) | T1 FRR |
| Number / port | 5550142 / 5401 | 5550150 / 5411 | — |

- **Links:** T1–R1 `10.80.255.0/30`, T1–R2 `10.80.255.4/30`.
- **What each AS announces:** R1 announces 10.64.0.0/15 and R2 announces 10.66.0.0/15, each with a prefix-list allowing only its own aggregate. T1 announces 10.80.0.0/16 and passes the other two on.

## Design
- **ISP2's NAS lives in network namespace `isp2` on `retrolab`** (review finding 6):
  - its own `nas0`, a veth to `br-isp2-up`, and its own routing table;
  - socat on 5411 runs `ip netns exec isp2 retro-lease --pool isp2` (the wrapper gains a pool argument), so pppd and its `ppp*` interfaces live in that namespace;
  - its own nftables table inside the namespace;
  - ISP1 stays in the root namespace, so nothing about today's ISP1 path changes.
  - shortcut: ISP1 isn't moved into its own namespace. Do that if a third ISP appears.
- **Accounts:** ISP2 has its own users (`bwtest`). If Phase 5 is done, it gets its own `retro-aaa` instance in AS64602's backend LAN `10.67.1.0/24`. Otherwise it uses a `chap-secrets` file inside the namespace.
- **DNS like the real thing:**
  - T1 hosts a `.test` root server (NSD) that delegates `retronet.test` and `bluewave.test`.
  - Each ISP's Unbound uses it as its root hint.
  - Still no forwarders and nothing outside the lab.
- **Historic link speeds** (only after routing works): GNS3's built-in link filters (delay, packet loss) on the T1 links, e.g. 40 ms with T1-line bandwidth emulated by `tc` in the router containers.
- **Branch: IOS.** The owner has a Cisco 2600 image. If E8 (Dynamips on arm64, Phase 2b) passes, R2 becomes IOS 12.4, which tests FRR ↔ IOS eBGP. Dynamips is built from source with approval (D7).
- **Branch B (optional):** exchange LAN `10.90.0.0/24` with direct R1–R2 peering preferred over transit, plus a failover test.

## Approval items (each with its inverse)
1. **Install window:** pull or build the images for T1, R2, ISP2 DNS/WWW/MAIL and the root NSD (`nsd` on the trixie digest), all pinned by digest. Raise `retrolab` memory 3072 → 4096 MB if T9-R measurements need it. Inverse: `docker image rm`, the previous memory value.
2. **Topology:** `build-isp2.py` and `build-transit.py`, or the Phase 8 `topology` role (Cloud `br-isp2-up`, T1, R2, SW3, ISP2 services, root DNS). Inverse: `… down`.
3. **NAS:** the `isp2` namespace, `br-isp2-up` bridge, veth, namespace nftables, `retro-line2.service` on 5411, the `retro-lease` pool argument, ISP2 peer file and secrets. Inverse: Ansible backups; `ip netns del isp2`.
4. **Forwards and sandbox:** 5411 in the VM forwards and the sandbox list. Shared with Phase 7 if that runs first. Then T1-N.
5. **Subscriber:** a BlueWave DUN connectoid on `win98-dialup-2`, set up by automation (Phase 8) or by the owner.

## Tests
| ID | Test | Pass |
|---|---|---|
| T9-N | Isolation after the window, topology and sandbox change; T6-07-style egress from every new container | passed (mandatory) |
| T9-01 | BGP | All sessions Established; each router sees exactly 10.64/15, 10.66/15 and 10.80/16 |
| T9-02 | Cross-ISP | ISP1 subscriber loads `www.bluewave.test`; ISP2 subscriber loads `www.retronet.test` |
| T9-03 | Withdraw | Shut R2's announcement: ISP1 → ISP2 fails within the BGP timers and recovers after `no shutdown` |
| T9-04 | Separate routing tables | `ip -n isp2 route` has no ISP1 routes except through the uplink; root-namespace pppd sessions can't see `isp2` interfaces |
| T9-05 | DNS delegation | Both zones resolve from both ISPs through the `.test` root; the root answers NXDOMAIN for anything else |
| T9-06 | No leaks | Only the three lab aggregates are in any BGP table; prefix-lists reject a test 192.0.2.0/24 announcement |
| T9-07 | Link filter | RTT rises by the configured delay |
| T9-R | Regression and resources | T4-01..04, T6-01; VM CPU and RAM recorded |

## Checkpoint
`p9-final` + signed tag.

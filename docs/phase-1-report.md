# Phase 1 report: Gate G1 (2026-12-06)

Phase 1 is complete. A Win98 SE guest in 86Box dials 5550142 through its modem and reaches a pppd NAS in the `retrolab` VM, authenticates with MD5-CHAP, gets 10.64.1.10 and loads a web page from 10.64.0.1. Isolation was proven before pppd was enabled and re-proven at the gate. Evidence for every row: `tests/evidence/INDEX.md`. Checkpoint `p1-final` + signed tag `p1-final`.

## Gate criteria (mandatory, no waiver)
| Criterion | Tests | Result |
|---|---|---|
| Isolation | T1-N00–N07, re-run after the NAS deploy and at the gate (after the CHAP redeploy) | passed |
| Genuine PPP | T1-02 LCP, T1-03/05 auth, T1-06 IPCP in the pppd log; T1-09 raw stream decoded, all FCS ok | passed |
| PAP and CHAP, valid and invalid | T1-03, T1-04, T1-05 (error 691 on a wrong password) | passed |
| HTTP over PPP | T1-08 (page + image), T1-10 (64 KiB all-byte file, hash match) | passed |
| Disconnected = no path | T1-15 | passed |

## Other Phase 1 tests
- Passed: T1-01, T1-07, T1-11, T1-R1, T1-L01, L02, L04–L11.
- Partial: T1-L03, measured at 115200 only (≈11.4 KB/s per direction). 57600/33600 need a cfg change and restart per rate: deferred to Track M (Phase 3).
- Not run: T1-D01 (diagnostic only, not needed once real PPP worked). E9 differencing VHDs: not needed yet, since APFS clones cover checkpoints; decide in Phase 4 when cloning subscribers.

## What Phase 1 established
- **E1:** 86Box runs normally under `sandbox-exec`. The profile also had to deny the mDNSResponder socket: hostname dials leaked DNS until then (research Discrepancy 16). The launcher refuses to start if DNS resolves.
- **E2:** the modem path is 8-bit clean both ways; `+++` needs guard time. HyperTerminal capture artefacts were the receiver, not the link.
- **E3:** socat `fork` + pppd `notty` cleans up in under 1 s on EOF, hang-up, auth failure and kill -9; 20 automated cycles leaked nothing. When its child exits, socat SIGTERMs pppd, which forwards it to a still-running `ip-down`. Harmless now, but the Phase 4 accounting script must finish fast or ignore SIGTERM.
- **E5:** Win98 asks for CBCP and MS-DNS/WINS (both rejected), ACCM 0x000a0000, and VJ compression. It answers pings only up to ~512 B payload.
- **E7:** 86Box takes about 65 % of one core whether busy or idle, with 537 MB RSS. The VM idles at 4 % CPU (38 % under load) with 359 MB RSS. That leaves room for several subscribers in Phase 4.
- **Defaults now:** MD5-CHAP (`require-chap`), DUN "Require encrypted password" ticked. Debian 13 ships no `pppdump`, so `tests/ppp_record_decode.py` replaces it.

## Storage
`~/RetroLab` is 5.8 GiB by `du` (clones counted in full), within the 20 GiB budget. The host has 139 GiB free, above the 100 GiB floor. Checkpoints: p1-baseline, win98-clean, win98-modem, p1-final (retention: last 3 + gate checkpoints, so nothing to prune).

## Open before Phase 2
- D10: pppd 2.5.2 has open remote CVEs. Still acceptable while one isolated guest is the only peer; revisit before Phase 4.
- Both machines are stopped. The next VM start needs a T1-N re-run before any dial.
- G2 approval list: install gns3server 2.2.x and Docker in `retrolab` (approval of the exact commands needed), Docker restricted (E6), FRR R1, DNS/WWW containers.

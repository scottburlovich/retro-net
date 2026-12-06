# Test evidence index (artifacts themselves are git-ignored)

| Test | Status | Artifact | Note |
|---|---|---|---|
| T1-N00 (launcher part) | passed 2026-12-04 | T1-N00-launcher-selftest.txt | Real profile passes; missing, permissive (`allow default` only) and corrupt profiles all refuse with exit 1. Re-run with 86Box itself in E1. |
| T1-N06 (partial, pre-install) | observed 2026-12-04 | T1-N06-host-listeners-preinstall.txt | UTM forwards bound to 127.0.0.1:2222 and 127.0.0.1:5401 only. Full test re-runs after isolation is on. |
| T1-N06 (VM forwards) | passed 2026-12-04 | T1-N06-host-listeners-isolated.txt | Only 127.0.0.1:2222 and 127.0.0.1:5401; QEMU `-netdev user,…,restrict=on`. 86Box dial-in listener part re-checked in E1. |
| T1-N07 / E4 | passed 2026-12-04 (in-VM probes) | T1-N07-vm-egress.txt | DHCP gives no gateway. With a temporary default route, slirp still RSTs TCP to 1.1.1.1, 192.168.1.1 and 151.101.2.132; ICMP out blocked; UDP DNS (10.0.2.3, 8.8.8.8) no answer; IPv6 TCP RST. Note: ICMP to 10.0.2.2 is answered by slirp's virtual gateway itself (no host/outside path). Host-side en0 capture not done (needs sudo; slirp drops before any host socket). IPv6 gets disabled in-VM with 99-retro.conf at NAS config. |
| E3 pre-check (no listener) | observed 2026-12-06 | E3-hostfwd-no-listener.txt | No 5401 listener in VM (`ss -ltn`: only :22). Host connect to 127.0.0.1:5401 is accepted by QEMU, then RST in 0.02 s. 86Box v6.0 net_modem.c@4fef696a#L1456-1471 then sends NO CARRIER and drops DCD (&C1), yet Win98 DUN still waited its 30 s PPP timeout (error 650). Followed up in T1-L11. |
| T1-N01 | passed 2026-12-06 | T1-N-20261206/run2/SUMMARY.txt (run1/ for the failure) | `ATDT192.168.1.1:80` → NO CARRIER; kernel `Sandbox: 86Box deny(1) network-outbound remote:*:80`; en0 capture 0 packets to target |
| T1-N02 | passed 2026-12-06 | T1-N-20261206/run2/SUMMARY.txt (run1/ for the failure) | `ATDT1.1.1.1:80` → NO CARRIER; sandbox deny :80; en0 0 packets |
| T1-N03 | passed 2026-12-06 | T1-N-20261206/run2/SUMMARY.txt (run1/ for the failure) | `ATDT0.0.0.0` → CONNECT (built-in SLIP, null driver); typed text got no reply; no en0/lo0 traffic |
| T1-N04 | passed (run 2); run 1 FAILED 2026-12-06 | T1-N-20261206/run2/SUMMARY.txt (run1/ for the failure) | Unlisted `5551234` (parsed as IP, :23), `127.0.0.1:5402`: NO CARRIER + sandbox deny, no lo0 SYN. Hostname dial leaked a DNS query in run 1; fixed (D3, Discrepancy 16); run 2: sandbox deny on mDNSResponder socket, 0 DNS packets for the name |
| T1-N05 | passed 2026-12-06 | T1-N-20261206/run2/SUMMARY.txt (run1/ for the failure) | `127.0.0.1:2222` (VM SSH forward) and `10.0.2.15:22`: NO CARRIER, sandbox deny :2222 / :22, no lo0 SYN from 86Box |
| T1-N00 (DNS check) | passed 2026-12-06 | T1-N-20261206/run2/SUMMARY.txt (run1/ for the failure) | Launcher self-test now includes DNS; HEAD-1 profile is refused (`DNS resolution not blocked`), new profile passes |
| T1-N06 | passed 2026-12-06 | T1-N-20261206/run2/SUMMARY.txt (run1/ for the failure) | Host listeners: QEMU on 127.0.0.1:2222 and 127.0.0.1:5401 only; 86Box listens on nothing |
| Positive control | passed 2026-12-06 | T1-N-20261206/run2/SUMMARY.txt (run1/ for the failure) | `ATDT5550142` → CONNECT; VM probe on 10.0.2.15:5401 sent 2051 B (sha256 8918b88b…), guest displayed the pattern; probe received the guest's 3 B `+++` |
| T1-N07 (host-side capture) | passed 2026-12-06 (IPv4 routeless and via slirp, IPv6) | T1-N-20261206/n07/SUMMARY.txt | VM has no IPv4 default route: TCP/UDP/ICMP to 203.0.113.7, 192.168.1.250, 9.9.9.9 fail locally, en0 0 packets. IPv6 has an RA default via slirp fe80::2: TCP to 2001:db8::7 and 2606:4700:4700::1111 refused by slirp restrict=on, en0 0 packets to them. With a temporary `default via 10.0.2.2` (owner-approved, removed after): TCP refused by slirp restrict=on, UDP DNS no reply, ICMP 100% loss, en0 0 packets to targets. |
| E2 / T1-L01 guest→NAS | passed 2026-12-06 | E2-20261206/SUMMARY.txt | 1024 B, all 256 values, byte-identical twice (sha256 785b0751…) |
| T1-L02 (+++ guard) | passed 2026-12-06 | E2-20261206/SUMMARY.txt | `x+++y` without guard stays data; guarded `+++` → OK |
| E2 / T1-L01 NAS→guest | passed 2026-12-06 (via PPP) | E2-20261206/SUMMARY.txt, T1-first-ppp-20261206/ | HyperTerminal capture dropped 0x00 / doubled 0x19 (receiver artefact). Over PPP with Win98 ACCM 0x000a0000 (0x00/0x19 sent raw), 64 KiB allbytes.dat: 0 TCP retransmits, 0 ppp0 errors, guest copy byte-identical |
| T1-L03 (pacing) | not tested | — | Measured in the PPP throughput test instead (byte probe transfers too small) |
| NAS deploy + T1-N06/N07 re-run | passed 2026-12-06 | NAS-deploy-20261206/vm-state.txt | deploy-nas.sh apply (backup 20261206T212153Z): nftables/retro-www/retro-line1 active; VM listens on 10.0.2.15:5401, 10.64.0.1:80, :22 only; ip_forward 0, IPv6 off; no default route; egress probes fail; host listeners unchanged (QEMU 127.0.0.1:2222/5401) |
| T1-01 | passed 2026-12-06 | T1-first-ppp-20261206/nas-side.txt | DUN dial 5550142 → CONNECT 115200; socat accepted, pppd started |
| T1-02 | passed 2026-12-06 | T1-first-ppp-20261206/nas-side.txt | LCP ConfReq/Ack both ways; CBCP rejected; peer ACCM 0x000a0000, ours 0; pcomp/accomp |
| T1-03 | passed 2026-12-06 | T1-first-ppp-20261206/nas-side.txt | PAP AuthAck "Login ok", peer dialtest |
| T1-04 | passed 2026-12-06 | T1-first-ppp-20261206/T1-04-pap-wrong.txt | Wrong password (guest Caps Lock on): PAP AuthNak, LCP TermReq, Win98 error 691, pppd exit 11 (peer auth failed), socat child gone, listener back |
| T1-06 | passed 2026-12-06 | T1-first-ppp-20261206/nas-side.txt + winipcfg screenshot (session) | IPCP: guest 10.64.1.10, peer 10.64.0.1, VJ 0f 01; MS-DNS/WINS rejected (no DNS in Phase 1) |
| T1-07 | passed 2026-12-06 | session screenshot | ping 10.64.0.1: 4/4, 13–19 ms |
| T1-08 | passed 2026-12-06 | T1-first-ppp-20261206/nas-side.txt | IE loaded http://10.64.0.1/ with led.gif; busybox httpd 2× response:200 from 10.64.1.10 |
| T1-10 | passed 2026-12-06 | T1-first-ppp-20261206/allbytes-download.txt, guest-ALLBYTES.DAT | 64 KiB all-byte file over HTTP; guest copy (via floppy) sha256 7daca209… = server; 0 retransmits |

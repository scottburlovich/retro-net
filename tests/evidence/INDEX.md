# Test evidence index (artifacts themselves are git-ignored)

| Test | Status | Artifact | Note |
|---|---|---|---|
| T1-N00 (launcher part) | passed 2026-12-04 | T1-N00-launcher-selftest.txt | Real profile passes; missing, permissive (`allow default` only) and corrupt profiles all refuse with exit 1. Re-run with 86Box itself in E1. |
| T1-N06 (partial, pre-install) | observed 2026-12-04 | T1-N06-host-listeners-preinstall.txt | UTM forwards bound to 127.0.0.1:2222 and 127.0.0.1:5401 only. Full test re-runs after isolation is on. |
| T1-N06 (VM forwards) | passed 2026-12-04 | T1-N06-host-listeners-isolated.txt | Only 127.0.0.1:2222 and 127.0.0.1:5401; QEMU `-netdev user,…,restrict=on`. 86Box dial-in listener part re-checked in E1. |
| T1-N07 / E4 | passed 2026-12-04 (in-VM probes) | T1-N07-vm-egress.txt | DHCP gives no gateway. With a temporary default route, slirp still RSTs TCP to 1.1.1.1, 192.168.1.1 and 151.101.2.132; ICMP out blocked; UDP DNS (10.0.2.3, 8.8.8.8) no answer; IPv6 TCP RST. Note: ICMP to 10.0.2.2 is answered by slirp's virtual gateway itself (no host/outside path). Host-side en0 capture not done (needs sudo; slirp drops before any host socket). IPv6 gets disabled in-VM with 99-retro.conf at NAS config. |
| E3 pre-check (no listener) | observed 2026-12-06 | E3-hostfwd-no-listener.txt | No 5401 listener in VM (`ss -ltn`: only :22). Host connect to 127.0.0.1:5401 is accepted by QEMU, then RST in 0.02 s. 86Box v6.0 net_modem.c@4fef696a#L1456-1471 then sends NO CARRIER and drops DCD (&C1), yet Win98 DUN still waited its 30 s PPP timeout (error 650). Followed up in T1-L11. |

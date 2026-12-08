# Phase 9 report: a second ISP and a transit over eBGP (2026-12-07/08)

Ran from `p7-sbbs` under `phase-9-approval.md` (owner: "All phases including 11's additional ideas approved", then "Start Phase 9"). Evidence: `tests/evidence/INDEX.md` (T9-*). Decision: D16.

| Test | Result |
|---|---|
| T9-N isolation | **passed**: paced T1-N on win98-e2e, 13/13 dials, sandbox denied 5402, 5404, 5500 and every older target, 0 packets out; VM egress blocked, 0 default routes; QEMU listeners 127.0.0.1 only; T1, R2, ROOT, DNS2 and WWW2 reach none of 1.1.1.1:80/53, 10.0.2.2:22, 10.0.2.3:53, 10.99.0.30:22 |
| T9-01 BGP | passed: R1–T1 and T1–R2 Established; R1, T1 and R2 each hold exactly 10.64.0.0/15, 10.66.0.0/15, 10.80.0.0/16 |
| T9-02 cross-ISP | passed: a RetroNet subscriber (t4c2, 10.64.1.10) resolves `www.bluewave.test` → 10.67.0.80 and loads "BlueWave Internet"; a BlueWave subscriber (t4b1, 10.66.1.10) resolves `www.retronet.test` → 10.65.0.80 and loads "RetroNet Home" |
| T9-03 withdraw | passed: `no network 10.66.0.0/15` on R2 breaks ISP1 → ISP2 in 2 s (hold time 30 s); re-announcing restores it in 1 s |
| T9-04 separate tables | passed: every non-connected route in `isp2` goes via 10.66.255.2; no ISP2 peers in the root namespace, no ISP1 peers in `isp2`; `isp2-up` exists only in `isp2` |
| T9-05 DNS delegation | passed: the root at 10.80.0.53 refers `bluewave.test` to `dns.bluewave.test`; root and resolvers answer NXDOMAIN for `www.example.com` |
| T9-06 no leaks | passed: R2 announces 192.0.2.0/24; its own out filter stops it; with a permit-all out list T1 receives it but keeps it out of its table (R1 never sees it); restored, nothing left in R2's config |
| T9-07 link filter | passed: T1→R2 RTT 0.84 ms → 86.8 ms with a 40 ms delay (applied in each direction); T1→R1 unchanged (1.48 → 0.88 ms) |
| T9-R regression | passed: T4-01..04, T7-04s/05/06/07, T6-01..06 (mail delivered and fetched). VM: 1019 of 2965 MB used, load 0.31 on 2 vCPU; the new containers use 1.5–57 MB each, so memory stays at 3072 MB. NAS play second run changed=0; topology `up` second run "no change" |

Runner: `labctl test t9` (in the VM: `tests/t9.sh`, which uses the t4 client helpers; ISP2 calls set `T4_PORT=5411 T4_USER=t4b T4_REMOTE=bluewave`).

## What changed
- **Topology** (`isp/gns3/build-isp1.py`, one project): T1 transit AS64600 (10.80.0.0/16), ROOT `.test` DNS 10.80.0.53, R2 AS64602, SW3, DNS2 10.67.0.53, WWW2 10.67.0.80 (`www.bluewave.test`, FTP, `~user`), Cloud-NAS2 on `br-isp2-up`. R1 gets eth3 10.80.255.2/30 and bgpd. Links T1–R1 10.80.255.0/30, T1–R2 10.80.255.4/30.
- **DNS:** both ISP resolvers use `root.hints` → 10.80.0.53 (`local-zone: "test." nodefault`, `qname-minimisation: no`). The peer resolver may read only local data (`refuse_non_local`).
- **NAS:** netns `isp2` (`retro-isp2-ns up|down`, `retro-isp2-ns.service`), `br-isp2-up`, nftables table `inet retro2`, `retro-line2.service` on 5411 (number 5550150), `retro-lease isp2` (lines 5–6), peer file `retro-line-isp2`. Root-namespace routes to 10.66.0.0/15 and 10.80.0.0/16 go via R1.
- **Accounts:** `tools/isp2-seed.py` writes `local/secrets/isp2.env` and `chap-secrets-nas` (bwtest, t4b1..3). The NAS play installs it as `/etc/ppp/chap-secrets`.
- `tests/t4_lines.sh` takes `T4_USER` and `T4_REMOTE`; `labctl test t9`.

## Deviations from the approval
- One shared GNS3 project and a reconciling `up`, not `build-isp2.py`/`build-transit.py` (D16).
- No install window: existing pinned images; the root is Unbound `auth-zone`, not NSD. No ISP2 MAIL node.
- ISP2 accounts are local CHAP, not a second `retro-aaa`.
- T9-03 withdraws with `no network` instead of a shutdown; T9-06 opens R2's filter with a permit-all list (RFC 8212, below).
- Approval item 5 (a BlueWave DUN connectoid in Win98) was not done; ISP2 was tested with scripted subscribers. Not tested: an 86Box call to 5550150.

## Findings
- **An adapter-count change breaks a GNS3 node's existing links.** After R1 went from 3 to 4 adapters, eth0–2 were dead and deleting them gave HTTP 409 "Adapter N is not connected". The reconcile now closes and reopens the project after resizing.
- **GNS3 node files:** a missing file is HTTP 404; a root-owned file in a running container is 403. The reconcile reads those with `docker exec cat` to compare.
- **Unbound's default `test.` local zone** answers NXDOMAIN for every `.test` name, even on the root. Needs `local-zone: "test." nodefault` everywhere.
- **`ifup` doesn't re-apply routes** on an interface that is already up; the new root-namespace routes needed `ip route replace` once (the play's handler covers new installs).
- **FRR enforces RFC 8212:** removing a peer's only out policy sends nothing at all.
- **The MAIL node's `dovecot.conf` had drifted** from the repo; the reconcile rewrote it to the repo version, so mail was re-checked in T9-R.
- **Test hygiene:** `t9.sh` must not reuse the helpers' variable names (`P` is the password file) or start clients inside `$(...)` (the background socat holds the pipe open). It now cleans up clients a killed run left behind.

## Inverse
Restore checkpoint `p7-sbbs`; or remove the new nodes in GNS3, `systemctl disable --now retro-line2 retro-isp2-ns`, `retro-isp2-ns down`, and restore the NAS files from the Ansible backups.

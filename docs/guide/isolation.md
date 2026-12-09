# Isolation and safety

A lab full of 1999 operating systems, unpatched servers and deliberately old software must never touch the real
Internet or the Mac's home network. RetroNet treats that as the first requirement: **isolation comes before
connectivity**. Nothing is allowed to dial until the isolation tests pass, and they run again after every change
to the environment. They are never skipped.

## The threat

The obvious boundary, the modem's phone book, is not a boundary at all. Inside the guest you can type
`ATDT10.0.0.1:22` and 86Box will happily try to connect to it. Dialling `0.0.0.0` reaches 86Box's built-in
SLIP/PPP server, which would bridge the guest onto the Mac's own network. Real controls have to sit below the
guest.

## Layer 1: the 86Box sandbox

[`infrastructure/host/run-86box.sh`](../../infrastructure/host/run-86box.sh) is the only way 86Box is started. It
runs 86Box under the macOS sandbox with the profile
[`86box-sandbox.sb`](../../infrastructure/host/86box-sandbox.sb), which:

- denies all networking by default;
- allows outbound TCP only to `localhost` ports 5401, 5403, 5411, 5471 and 5499 (the phone book's numbers);
- allows the automation socket only inside its own run directory;
- blocks the macOS name resolver, so the guest cannot even look up a real host name.

The launcher is fail-closed: it checks the profile with a self-test first and refuses to start 86Box if the sandbox
is unavailable.

## Layer 2: isolated VMs

The `retrolab` and `noc` VMs run with UTM's *Isolate from host* setting. They accept the forwarded phone ports
(and SSH from the Mac's loopback for management) but cannot open connections to the Mac, the home network or the
Internet. `./labctl test vm-egress` proves it from inside the VM: no default route, and attempts to reach the
Mac's SSH port and a Debian mirror are blocked.

Software is installed only during an explicit, temporary **install window** (`./labctl window open NAME`), which
lifts isolation, installs pinned packages, and closes again. Daily operation never needs the Internet.

## Layer 3: inside the ISP

- Subscribers can reach the service network and the other ISP, but the NAS firewall blocks the back-office network
  (RADIUS, PostgreSQL) and the management network.
- The shell server and the web cache are tested to have no route out of the lab.
- The GNS3 API, router consoles and 86Box automation listen only on loopback or the private management network.
- The BGP routers only peer with each other; every AS number and domain name is private or reserved.
- The web cache's pages were fetched once from the Internet Archive on the Mac, outside the lab, and are replayed
  from local files.

## The tests

| Test | What it proves |
|---|---|
| **T1-N**, `./labctl test isolation MACHINE_DIR EVIDENCE_DIR` | Boots a clone of a subscriber, runs a batch inside the guest that dials 13 numbers, including `0.0.0.0`, raw IPs and blocked ports, and judges only from evidence collected on the host: the sandbox's deny log (all 9 expected denials present), a packet capture on the Mac's network interface (0 packets to any target), and a loopback capture (no connection attempts to blocked ports). |
| `./labctl test vm-egress` | No default route in the VM; outside addresses unreachable. |
| Per-service egress checks | The shell server and web cache cannot reach the Mac, the VM's gateway or public addresses. |

Results and their evidence (packet captures, logs and screenshots) are kept under `tests/evidence/` on the Mac,
and each run is recorded in [`tests/evidence/INDEX.md`](../../tests/evidence/INDEX.md).

Next: [Operating the lab](operating.md). Installation is in the [README](../../README.md#installation).

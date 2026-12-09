# Operating the lab

Installation and everyday use (starting the VMs, dialling, shutting down) are in the
[README](../../README.md#installation). This page covers the rest: checkpoints, the test suite and where things
live in the repository. Everything is driven by [`labctl`](../../labctl); commands that change state accept
`--dry-run`.

> [!WARNING]
> Don't use `./labctl topology down` to pause the lab. It deletes the GNS3 project together with its volumes,
> including the RADIUS and NOC database. Stopping the VM is enough; the project starts again with it.

## Checkpoints

```bash
./labctl checkpoint before-my-change    # APFS clones of every VM and machine (all must be stopped)
./labctl restore before-my-change       # live copies move to checkpoints/displaced/, never deleted
```

Checkpoints are copy-on-write clones, so they are fast and take almost no space until things change. After a
restore, run the isolation tests again.

## Tests

| Command | What it checks |
|---|---|
| `./labctl test isolation MACHINE_DIR EVIDENCE_DIR` | T1-N: the guest cannot reach anything but the phone book ports |
| `./labctl test vm-egress` | the VM has no way out |
| `./labctl test t4` | the four-line hunt group: four calls at once, a fifth gets BUSY, lines freed after crashes |
| `./labctl test t7` | phone numbers, the BBS, the noisy line and call records |
| `./labctl test t9` | BlueWave: BGP sessions, each ISP's subscribers reaching the other's web site, route withdrawal, namespace separation |
| `./labctl test t11` | modem speed per plan |
| `./labctl test t11-signup`, `t11-shell`, `t11-abuse` | online signup, shell accounts, the abuse desk |
| `./labctl drill all EVIDENCE_DIR` | outage drills: Nagios alerts and recovery times |
| `tests/t10_web.py pages` | every NOC page answers behind the staff login |

The scripted tests run PPP clients inside the VM, so they need no Windows machine. Each test's definition is in
[`docs/tests.md`](../tests.md).

## Repository layout

| Path | What |
|---|---|
| [`labctl`](../../labctl) | the lab command line |
| [`infrastructure/host/`](../../infrastructure/host/) | the 86Box launcher and sandbox profile, the UTM bundle builder, the preseeded installer |
| [`infrastructure/ansible/`](../../infrastructure/ansible/) | NAS and NOC configuration |
| [`isp/ppp/`](../../isp/ppp/), [`isp/nas/`](../../isp/nas/) | pppd, the hunt group, call records, shaping, firewall and `ispctl` |
| [`isp/gns3/`](../../isp/gns3/) | the GNS3 topology builder and every node's configuration |
| [`isp/services/`](../../isp/services/) | container builds for the ISP services |
| [`isp/noc/`](../../isp/noc/) | the NOC: Django app, Nagios, MRTG, SmokePing, backups |
| [`isp/bbs/`](../../isp/bbs/) | the Synchronet BBS setup |
| [`isp/archive/`](../../isp/archive/) | the web cache's site list |
| [`machines/templates/`](../../machines/templates/) | 86Box machine configs, the phone book, Windows setup templates |
| [`tools/`](../../tools/) | machine builders, seeding scripts, the 86Box patches and automation client |
| [`tests/`](../../tests/) | isolation, line, service and NOC tests; `tests/guest/` runs inside Windows |
| [`docs/`](../) | this guide, plus the project records (plans, decisions, research, phase reports, runbooks) |

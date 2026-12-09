# Building and operating the lab

Everything is driven by one command, [`labctl`](../../labctl), plus a few build scripts under
[`tools/`](../../tools/). Commands that change state accept `--dry-run`, which prints what they would do.

## Requirements

- **Hardware:** an Apple Silicon Mac with at least 100 GiB free. The tooling refuses to create disk images or
  checkpoints below that. The VMs and machines take about 22 GiB.
- **Software on the Mac:**
  - [UTM](https://mac.getutm.app/) 4.5 for the two Debian VMs;
  - [86Box](https://86box.net/). Stock v6.0 works for basic dialling. The full experience uses a local build with
    two patches from this repository, [`tools/modem-sound/`](../../tools/modem-sound/) (handshake audio) and
    [`tools/modem-busy/`](../../tools/modem-busy/) (true BUSY), compiled with `-DAUTOMATION=ON` for unattended
    installs;
  - Ansible (ansible-core with the `ansible.posix`, `community.general` and `community.docker` collections).
- **Your own media.** Nothing proprietary is downloaded or included in this repository. You need at least:
  - Windows 98 SE and an MS-DOS 6.22 boot disk;
  - the 86Box ROM set;
  - the Debian 13 arm64 netinst ISO (free).

  Optional extras: Windows 3.1 and Trumpet Winsock, the Red Hat 6.2, Debian 2.2 and Slackware 7.1 CDs, the period
  apps (Netscape 4.03, Eudora Pro, WS_FTP LE, mIRC), and a Cisco 2600 IOS image you are licensed to use.
- **Synthetic secrets** in `local/secrets/` (git-ignored). Copy each `*.example` file and fill in made-up values.

## Building from scratch

Each step is idempotent or refuses to overwrite something that exists.

```bash
# 1. The access server VM: preseeded Debian install (~2 min), then packages during a short install window
./labctl vm build retrolab-new
./labctl window open retrolab-new && ./labctl window-setup --host retrolab-new && ./labctl window close retrolab-new

# 2. Seed synthetic accounts, configure the NAS and build the GNS3 network
tools/bbs-seed.py                       # BBS system and sysop passwords
tools/isp2-seed.py                      # BlueWave dial-up accounts
./labctl nas --host retrolab-new        # Ansible: pppd, hunt group, firewall, RADIUS client
./labctl topology up                    # create or update the GNS3 project (ISP1, ISP2, transit, cache)

# 3. A Windows 98 subscriber from your CD (~8 min, no input), then prove isolation before it dials
tools/win98-build.py win98-new tests/evidence/W98-$(date +%Y%m%d)
./labctl test isolation ~/RetroLab/machines/win98-new tests/evidence/T1N-$(date +%Y%m%d)
tools/win98-dun.py ~/RetroLab/machines/win98-new tests/evidence/DUN-$(date +%Y%m%d)

# 4. The NOC VM
tools/noc-seed.py && tools/radius-seed.py
./labctl vm build noc && ./labctl window-setup --host noc && ./labctl window close noc
./labctl nas && ./labctl nas --host noc
```

Optional builds:

- period apps: [`tools/win98-apps.py`](../../tools/win98-apps.py);
- Windows 3.1: [`tools/win31-build.py`](../../tools/win31-build.py);
- Linux subscribers: [`tools/linux-build.py`](../../tools/linux-build.py);
- web cache: [`tools/archive.py`](../../tools/archive.py), with the runbook in
  [`docs/runbooks/period-apps-and-cache.md`](../runbooks/period-apps-and-cache.md).

## Daily use

```bash
./labctl status                         # VMs, isolation flags, running 86Box machines, free space
./labctl vm start                       # boot the access server; the GNS3 project starts with it
./labctl vm start noc                   # boot the NOC; portal at http://127.0.0.1:8098/
infrastructure/host/run-86box.sh ~/RetroLab/machines/win98-e2e   # start a subscriber (the only way)
```

In Windows 98, open Dial-Up Networking, double-click **RetroNet**, and connect. Then browse
`http://www.retronet.test/`. For the BBS, dial `5550171` in HyperTerminal. For BlueWave, dial `5550150`.

To shut down, close 86Box, then `./labctl vm stop noc` and `./labctl vm stop`.

> **Don't use `./labctl topology down` to pause the lab.** It deletes the GNS3 project together with its volumes,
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

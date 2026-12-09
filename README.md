# RetroNet: a 1999 dial-up ISP in a box

RetroNet recreates what it was like to get online around 1999. Emulated Windows 98, Windows 3.1 and early Linux
PCs dial a phone number through an emulated modem, make a **real PPP call** to a Linux access server, and land on
a small private Internet run by two fictional ISPs. That Internet has web, FTP, e-mail, Usenet news, IRC, a BBS,
shell accounts and a proxy cache of real 1999 web pages. Behind the scenes is a working NOC with RADIUS
accounting, billing, Nagios and MRTG graphs.

Everything runs on one Apple Silicon Mac. **Nothing in the lab can reach the real Internet**, and the lab proves
that with tests before it lets any machine dial.

<p align="center">
  <img src="docs/images/win98-dial.png" width="400" alt="Windows 98 Dial-Up Networking dialling RetroNet at 555-0142">
  <img src="docs/images/win98-netscape-portal.png" width="400" alt="Netscape Communicator 4.03 showing the RetroNet home page">
</p>
<p align="center">
  <img src="docs/images/cache-yahoo-1999.png" width="400" alt="Yahoo! as it looked in May 1999, served by the RetroNet Web Cache">
  <img src="docs/images/noc-wallboard.jpg" width="400" alt="The NOC wallboard: modem lines in use, calls today and service status">
</p>

**Contents:** [What you can do](#what-you-can-do) · [How it fits together](#how-it-fits-together) ·
[Installation](#installation) · [Using the lab](#using-the-lab) · [The guide](#the-guide) · [Status](#status)

## What you can do

- **Dial up.** Open Dial-Up Networking in Windows 98, dial `555-0142`, hear the modem handshake, and get an
  address from the access server over PPP with CHAP authentication.
- **Use the period software.** Netscape Communicator 4.03, Eudora Pro, WS_FTP and mIRC talk to RetroNet's own
  web, mail, FTP and IRC servers.
- **Browse 1999.** Point Netscape at the RetroNet Web Cache and visit Yahoo, CNN, Slashdot, Space Jam and others,
  harvested once from the Internet Archive and replayed offline.
- **Call the BBS.** Dial `555-0171` in HyperTerminal for a Synchronet BBS with message boards and ZMODEM downloads.
- **Hit the edge cases.** `555-0199` is always busy, `555-0143` is a noisy line, and when all four modem lines are
  in use the fifth caller is turned away.
- **Switch ISPs.** `555-0150` is BlueWave, a second ISP that reaches RetroNet over BGP through a transit
  provider, with a Cisco IOS router and a Red Hat 6.2 web server.
- **Run the ISP.** Sign up a customer, watch them come online, bill them, and get alerted when a service goes down.

## How it fits together

```mermaid
flowchart LR
  subgraph Mac["Apple Silicon Mac"]
    direction LR
    subgraph Sandbox["86Box in a network sandbox"]
      W98["Windows 98 SE<br/>Hayes modem"]
    end
    subgraph NASVM["retrolab VM (Debian, isolated)"]
      direction TB
      Hunt["4-line hunt group"] --> PPPD["pppd + RADIUS"]
      subgraph GNS3["GNS3 network"]
        R1["R1 router (FRR)"] --> SVC["DNS · Web · FTP · Mail<br/>News · IRC · Shell · Cache"]
        R1 --> AAA["FreeRADIUS + PostgreSQL"]
        R1 --- T1["T1 transit (BGP)"] --- R2["BlueWave R2<br/>(Cisco IOS)"]
      end
      PPPD --> R1
    end
    NOC["noc VM<br/>Nagios · MRTG · staff app"]
  end
  W98 -- "ATDT5550142<br/>TCP to 127.0.0.1" --> Hunt
  NOC -. "management link" .- NASVM
```

The modem is emulated by [86Box](https://86box.net/): dialling a number opens a TCP connection to a port on the
Mac's loopback interface. That port forwards into an isolated Debian VM, where a hunt group hands the call to
`pppd`. From there the subscriber's packets enter a [GNS3](https://www.gns3.com/) network of routers and service
containers. The full walkthrough is in **[How a call works](docs/guide/how-a-call-works.md)**.

## Installation

Building the lab takes an afternoon, most of it unattended. Each step below is safe to re-run: it skips work that is
already done or refuses to overwrite it. Commands that change something accept `--dry-run` to show what they would
do first.

> [!NOTE]
> These steps are how each piece was built and tested, in order. They have not yet been run end to end on a clean
> Mac, so expect to adapt a path or two.

### What you need

- **An Apple Silicon Mac** with at least 100 GiB free. The VMs and machines use about 22 GiB, but the tooling
  refuses to create disk images or checkpoints below 100 GiB free.
- **[UTM](https://mac.getutm.app/) 4.5**, installed in `/Applications`.
- **[Homebrew](https://brew.sh/)** for Python, Ansible and the tools that build 86Box.
- **Your own copies of the period software.** This project never downloads proprietary media and none is in this
  repository. Required: Windows 98 SE (CD image) and MS-DOS 6.22 (floppy images). Optional: Windows 3.1, Trumpet
  Winsock, Red Hat 6.2, Debian 2.2, Slackware 7.1, the period apps, and a Cisco 2600 IOS image you are licensed to use.

### Folder layout

The scripts expect three folders:

| Folder | What goes there |
|---|---|
| `~/development/retro-net` | this repository |
| `~/development/retro-net-media` | your installation media (file names below) |
| `~/RetroLab` | the lab itself: `apps/` (86Box), `roms/`, `vms/`, `machines/`, `build/`, `checkpoints/`. Created as you go. |

### 1. Install the Mac-side tools

```bash
git clone <this repository> ~/development/retro-net
cd ~/development/retro-net

brew install python ansible cabextract
ansible-galaxy collection install ansible.posix community.general community.docker

# pppd 2.5.5 source, built inside the VM; the install step checks this SHA-256
mkdir -p ~/RetroLab/downloads/ppp-2.5.5
curl -L -o ~/RetroLab/downloads/ppp-2.5.5/ppp-2.5.5.tar.gz https://download.samba.org/pub/ppp/ppp-2.5.5.tar.gz
shasum -a 256 ~/RetroLab/downloads/ppp-2.5.5/ppp-2.5.5.tar.gz   # 0ebbcfef906d16cfbb9cbdd19c0d92aa3df2fd8fdd29731f614c58d16a279aa5
```

`sandbox-exec`, `bsdtar` and `hdiutil` come with macOS.

### 2. Put your media in place

Copy your files into `~/development/retro-net-media` with these names. The scripts look for these exact names:

| File | Used for |
|---|---|
| `Windows 98 SE (101 - Retail Full).iso` | the Windows 98 subscriber |
| `Microsoft MS-DOS 6.22 Plus Enhanced Tools (3.5).7z` | the boot floppy (and Windows 3.1) |
| `debian/debian-13.8.0-arm64-netinst.iso` | the access server and NOC VMs ([free download](https://www.debian.org/distrib/netinst)) |
| `Netscape Communicator 4.03 Standard (1997) (ISO).7z`, `Eudora Pro 2.1.2 for Windows (1995) (3.5-1.44mb).7z`, `WS_FTP LE.7z`, `mIRC 5.91.7z` | optional: the period apps |
| `Microsoft Windows 3.1 (3.10.103) (3.5).7z`, `Trumpet Winsock 3.0 (5.25).7z` | optional: the Windows 3.1 subscriber |

Media for the Linux subscribers and the Cisco router is described in
[`docs/runbooks/linux-subscribers.md`](docs/runbooks/linux-subscribers.md) and [`docs/versions.md`](docs/versions.md).

### 3. Install 86Box

The lab uses a locally built 86Box with three additions: modem handshake sounds, a real BUSY signal, and an
automation socket that lets scripts install Windows and run the isolation tests without you.

```bash
brew install cmake ninja pkg-config qt@5 sdl2 freetype libpng openal-soft libslirp libsndfile mpg123 libarchive vulkan-headers

git clone https://github.com/86Box/86Box.git ~/RetroLab/src/86Box
cd ~/RetroLab/src/86Box
git checkout b0d8a70
git apply ~/development/retro-net/tools/modem-sound/modem_sound.patch
git apply ~/development/retro-net/tools/modem-busy/busy.patch
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DAUTOMATION=ON \
  -DRTMIDI=OFF -DFLUIDSYNTH=OFF -DDISCORD=OFF -DMUNT=OFF -DSOUNDCANVAS=OFF
ninja -C build
mkdir -p ~/RetroLab/apps/86Box-local-auto && cp -R build/src/86Box.app ~/RetroLab/apps/86Box-local-auto/
cd ~/development/retro-net
```

Then get the matching ROM set from the official [86Box ROM repository](https://github.com/86Box/roms) (release
v6.0) and unpack it to `~/RetroLab/roms/v6.0`.

When starting 86Box by hand, point the launcher at this build:

```bash
export RETRO_86BOX=~/RetroLab/apps/86Box-local-auto/86Box.app/Contents/MacOS/86Box
```

### 4. Create the lab's secrets

All passwords in the lab are synthetic and live in `local/secrets/` (`mkdir -p local/secrets && chmod 700
local/secrets`), which git ignores. Use made-up values, never a real password. First create these by hand:

| File | Contents |
|---|---|
| `ppp.env` | `PPP_USER=dialtest` and `PPP_PASS=...`: the Windows 98 subscriber's dial-up login |
| `chap-secrets`, `pap-secrets` | copied from [`isp/ppp/*.example`](isp/ppp/), with the same password as `ppp.env` |
| `services-users` | copied from [`isp/gns3/isp1/services-users.example`](isp/gns3/isp1/services-users.example): mail and FTP logins |
| `gns3.env` and `gns3_server.conf` | `GNS3_USER=admin`, `GNS3_PASSWORD=...`, and [`isp/gns3/gns3_server.conf.example`](isp/gns3/gns3_server.conf.example) with the same password |
| `retrolab.env` | `RETROLAB_USER=labadmin` and `RETROLAB_PASS=...`: the VM's admin account |
| `retrolab_ed25519` | an SSH key: `ssh-keygen -t ed25519 -N '' -f local/secrets/retrolab_ed25519` |
| `win98.env` | `WIN98_PRODUCT_KEY=...` from your Windows 98 SE licence |
| `signup.env` | `SIGNUP_PASS=...`: the guest login for the online signup number |
| `linux-guests.env`, `win31-trumpet.env` | optional: logins for the Linux and Windows 3.1 subscribers |

Then let the seed scripts generate everything else (RADIUS, NOC, BBS and BlueWave secrets and keys). They keep any
password that already exists and never print one:

```bash
tools/radius-seed.py && tools/noc-seed.py && tools/bbs-seed.py && tools/isp2-seed.py
```

Finally, create `local/ssh_config` so the scripts can reach the VMs over the Mac's loopback:

```
Host retrolab
  HostName 127.0.0.1
  Port 2222
  User labadmin
  IdentityFile local/secrets/retrolab_ed25519
  IdentitiesOnly yes
  UserKnownHostsFile local/ssh_known_hosts_retrolab
  StrictHostKeyChecking yes
  PasswordAuthentication no

Host noc
  HostName 127.0.0.1
  Port 2223
  User labadmin
  IdentityFile local/secrets/retrolab_ed25519
  IdentitiesOnly yes
  UserKnownHostsFile local/ssh_known_hosts_noc
  StrictHostKeyChecking yes
  PasswordAuthentication no
```

### 5. Build the access server and the ISP network

```bash
./labctl vm build retrolab              # unattended Debian install in UTM, about 2 minutes
./labctl window open retrolab           # temporarily allow the VM online to install packages
./labctl window-setup --host retrolab   # Docker, GNS3 server, pppd from source, Dynamips, service images
./labctl window close retrolab          # isolate the VM again
./labctl test vm-egress                 # must show no way out

./labctl nas                            # configure pppd, the hunt group, firewall and RADIUS (Ansible)
./labctl topology up                    # create the GNS3 network: both ISPs, transit, services, cache
./labctl test t4                        # four scripted calls through the modem bank
```

The install window is the only time the VM touches the Internet. Day to day it runs isolated.

### 6. Build a Windows 98 subscriber

First make the boot floppy: Windows 98 SE images are often not bootable, so the machine boots MS-DOS 6.22 with a
CD-ROM driver added. Step 2 of [`docs/runbooks/win98-dun-setup.md`](docs/runbooks/win98-dun-setup.md) has the
commands; save the result as `~/RetroLab/build/dos622-cdboot.img`. Then:

```bash
tools/win98-build.py win98 tests/evidence/W98-$(date +%Y%m%d)                       # Windows setup, ~8 min, no input
./labctl test isolation ~/RetroLab/machines/win98 tests/evidence/T1N-$(date +%Y%m%d)  # must pass before any call
tools/win98-dun.py ~/RetroLab/machines/win98 tests/evidence/DUN-$(date +%Y%m%d)      # Dial-Up Networking + first call
```

The isolation test boots a copy of the machine and tries to dial its way out to everything it shouldn't reach.
See [Isolation and safety](docs/guide/isolation.md).

Optional extras, each with its own script:

- the period apps: `tools/win98-apps.py`
  ([runbook](docs/runbooks/period-apps-and-cache.md));
- a Windows 3.1 subscriber: `tools/win31-build.py`;
- Linux subscribers: `tools/linux-build.py`
  ([runbook](docs/runbooks/linux-subscribers.md));
- more Windows 98 subscribers: `./labctl subscriber add NAME --from ~/RetroLab/machines/win98`.

### 7. Build the NOC (optional)

```bash
./labctl vm build noc
./labctl window open noc && ./labctl window-setup --host noc && ./labctl window close noc
./labctl nas && ./labctl nas --host noc
```

The NOC portal is then at `http://127.0.0.1:8098/`. Staff logins are in `local/secrets/noc.env`.

## Using the lab

```bash
./labctl status                     # VMs, isolation, running machines, free space
./labctl vm start                   # boot the access server; the ISP network starts with it
./labctl vm start noc               # optional: the NOC
infrastructure/host/run-86box.sh ~/RetroLab/machines/win98   # start a subscriber (always through this launcher)
```

In Windows 98, open **Dial-Up Networking**, double-click **RetroNet** and connect. Then try:

| To do this | Do this |
|---|---|
| Browse RetroNet | `http://www.retronet.test/` |
| Browse 1999 | set Netscape's HTTP proxy to `cache.retronet.test` port `8080`, then visit `http://www.yahoo.com/` |
| Read and send mail | `mail.retronet.test`, SMTP and POP3, your dial-up user name and password |
| Chat | `irc.retronet.test` port 6667, channel `#retronet` |
| Call the BBS | dial `5550171` in HyperTerminal, then type `NEW` |
| Sign up as a new customer | dial `5550144` as user `signup`, then open `http://10.64.0.1/signup.html` |
| Visit the other ISP | `http://www.bluewave.test/`, or dial `5550150` to be a BlueWave customer |

To shut down, close 86Box, then run `./labctl vm stop noc` and `./labctl vm stop`.

> [!WARNING]
> Don't use `./labctl topology down` to pause the lab. It deletes the GNS3 project together with its volumes,
> including the customer and RADIUS database. Stopping the VM is enough.

Checkpoints, the full test suite, outage drills and the repository layout are covered in
[Operating the lab](docs/guide/operating.md).

## The guide

| Page | What it covers |
|---|---|
| [How a call works](docs/guide/how-a-call-works.md) | From `ATDT` to a web page: modem, sandbox, hunt group, PPP, RADIUS, routing |
| [The ISPs and their services](docs/guide/isps-and-services.md) | RetroNet, BlueWave, the transit network, phone numbers, every service and the web cache |
| [Subscriber machines](docs/guide/subscribers.md) | Windows 98, the period apps, Windows 3.1 with Trumpet Winsock, Red Hat, Debian and Slackware |
| [Running the ISP: the NOC](docs/guide/noc.md) | Customers, plans, billing, monitoring, logs and call records |
| [Isolation and safety](docs/guide/isolation.md) | Why nothing can leak to the real Internet, and the tests that prove it |
| [Operating the lab](docs/guide/operating.md) | Checkpoints, tests, outage drills and the repository layout |

## Status

All planned phases are complete: genuine PPP, both ISPs with BGP, RADIUS, the NOC, the BBS, period subscribers,
the period apps and the web cache. The one item left open is period game servers (Quake), set aside for now.
[`docs/plan.md`](docs/plan.md) and the phase reports record how each piece was built and tested.

## About the names

RetroNet, BlueWave and Lab City are made up. Domains end in `.test`, phone numbers are in the 555-01xx range,
and the networks use private addresses and private AS numbers, so nothing here can collide with the real world.
This is a personal project. The project records in [`docs/`](docs/) (plans, decisions, research notes and test
reports) are working notes rather than polished documentation; [`docs/README.md`](docs/README.md) says what is where.

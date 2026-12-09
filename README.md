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

## The guide

| Page | What it covers |
|---|---|
| [How a call works](docs/guide/how-a-call-works.md) | From `ATDT` to a web page: modem, sandbox, hunt group, PPP, RADIUS, routing |
| [The ISPs and their services](docs/guide/isps-and-services.md) | RetroNet, BlueWave, the transit network, phone numbers, every service and the web cache |
| [Subscriber machines](docs/guide/subscribers.md) | Windows 98, the period apps, Windows 3.1 with Trumpet Winsock, Red Hat, Debian and Slackware |
| [Running the ISP: the NOC](docs/guide/noc.md) | Customers, plans, billing, monitoring, logs and call records |
| [Isolation and safety](docs/guide/isolation.md) | Why nothing can leak to the real Internet, and the tests that prove it |
| [Building and operating the lab](docs/guide/operating.md) | Requirements, building from scratch, daily use, checkpoints and tests |

## Status

All planned phases are complete: genuine PPP, both ISPs with BGP, RADIUS, the NOC, the BBS, period subscribers,
the period apps and the web cache. The one item left open is period game servers (Quake), set aside for now.
[`docs/plan.md`](docs/plan.md) and the phase reports record how each piece was built and tested.

## Requirements in brief

- An Apple Silicon Mac with at least 100 GiB free.
- [UTM](https://mac.getutm.app/) 4.5, [86Box](https://86box.net/) (a locally built version adds modem sounds
  and a true BUSY signal), a GNS3 server (it runs inside the VM) and Ansible.
- **Your own copies** of Windows 98 SE and any other period software. The project never downloads proprietary
  media, and none of it is in this repository.

See [Building and operating the lab](docs/guide/operating.md) for the details.

## About the names

RetroNet, BlueWave and Lab City are made up. Domains end in `.test`, phone numbers are in the 555-01xx range,
and the networks use private addresses and private AS numbers, so nothing here can collide with the real world.
This is a personal project. The project records in [`docs/`](docs/) (plans, decisions, research notes and test
reports) are working notes rather than polished documentation; [`docs/README.md`](docs/README.md) says what is where.

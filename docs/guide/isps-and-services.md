# The ISPs and their services

The lab's private Internet has two fictional ISPs and a transit provider between them, all running as nodes in one
GNS3 project inside the `retrolab` VM.

```mermaid
flowchart TB
  subgraph RetroNet["RetroNet (ISP1, AS 64601)"]
    NAS1["Modem bank<br/>555-0142 / 0143 / 0144<br/>subscribers 10.64.1.10–13"] --> R1["R1 (FRR)"]
    R1 --> SW1["Service network 10.65.0.0/24"]
    SW1 --- DNS["DNS .53<br/>Unbound"]
    SW1 --- WWW["WWW + FTP .80<br/>nginx, vsftpd"]
    SW1 --- MAIL["MAIL .25<br/>Postfix, Dovecot"]
    SW1 --- NEWS["NEWS .119<br/>INN"]
    SW1 --- IRC["IRC .66<br/>ngIRCd"]
    SW1 --- SHELL["SHELL .23<br/>telnet"]
    SW1 --- CACHE["CACHE .8<br/>web cache"]
    R1 --> SW2["Back office 10.65.1.0/24"]
    SW2 --- AAA["AAA .12<br/>FreeRADIUS"]
    SW2 --- DB["DB .54<br/>PostgreSQL"]
  end
  subgraph Transit["Transit (AS 64600)"]
    T1["T1 (FRR)"] --- ROOT["Root DNS for .test<br/>10.80.0.53"]
  end
  subgraph BlueWave["BlueWave (ISP2, AS 64602)"]
    NAS2["Modem bank<br/>555-0150<br/>subscribers 10.66.1.10–11"] --> R2["R2: Cisco 2621XM<br/>IOS 12.4 (Dynamips)"]
    R2 --> SW3["10.67.0.0/24"]
    SW3 --- DNS2["DNS2 .53"]
    SW3 --- WWW2["WWW2 .80<br/>Red Hat 6.2, Apache 1.3"]
  end
  R1 <-- "eBGP" --> T1
  T1 <-- "eBGP" --> R2
```

## RetroNet

RetroNet is the main ISP, "your gateway to the RetroNet". Every service is a small container (or a QEMU VM) in
GNS3, configured from files in [`isp/gns3/isp1/`](../../isp/gns3/isp1/) and built from
[`isp/services/`](../../isp/services/).

| Service | Address | What a subscriber can do |
|---|---|---|
| Web | `www.retronet.test` | the portal, RetroSearch, member pages at `~username` |
| FTP | `ftp.retronet.test` | upload a personal home page (2 MB per member) |
| Mail | `mail.retronet.test` | send by SMTP and fetch by POP3 with Eudora or Netscape Messenger |
| News | `news.retronet.test` | read and post in the local `retronet.*` newsgroups |
| IRC | `irc.retronet.test` port 6667 | chat in `#retronet`, the members lounge |
| Shell | `shell.retronet.test` | telnet in for a Unix account with Pine, Lynx and irssi |
| DNS | `10.65.0.53` | resolves `retronet.test` and, through the root server, every other `.test` name |
| Web cache | `cache.retronet.test` port 8080 | browse 1999-era sites (below) |

The mail, FTP and shell accounts use the same user name and password as the dial-up account. When a customer is
created in the NOC, a provisioning job sets up their mailbox and web space within a minute.

<p>
  <img src="../images/win98-mirc.png" width="400" alt="mIRC 5.91 in #retronet, the RetroNet members lounge">
  <img src="../images/win98-wsftp.png" width="400" alt="WS_FTP LE connected to ftp.retronet.test, listing public_html">
</p>

### Online signup

Calling `555-0144` and logging in as `signup` puts you on a restricted guest connection: the firewall only lets
you reach the signup form at `http://10.64.0.1/signup.html`. Fill it in, pick a plan, and the new account works on
your next call.

### The abuse desk

Spam happens. If a customer posts "MAKE MONEY FAST" to the newsgroups and someone complains to
`abuse@retronet.test`, a script reads the complaint, traces the posting address back through RADIUS accounting to
the customer who had it at that moment, and opens a ticket in the NOC.

## The RetroNet Web Cache

Real ISPs ran proxy caches to save bandwidth. RetroNet's cache serves 1999–2000 copies of real websites instead,
so period browsers have somewhere to go.

<p>
  <img src="../images/cache-index.png" width="400" alt="The RetroNet Web Cache index page listing archived sites with their capture dates">
  <img src="../images/cache-yahoo-1999.png" width="400" alt="Yahoo! from May 1999 in Netscape 4.03, through the cache">
</p>

The pages come from the [Internet Archive's Wayback Machine](https://web.archive.org/). They were harvested
**once**, on the Mac, by [`tools/archive.py`](../../tools/archive.py), at a polite rate: about 270 requests for
10 sites (Yahoo, CNN, Slashdot, Netscape, AltaVista, Microsoft, Apple, eBay, Space Jam and NASA). The harvested
files are kept locally and never committed. The lab itself never contacts the archive.

To use it, set Netscape's HTTP proxy to `cache.retronet.test` port `8080`. The Win98 period apps CD includes a
`PROXY.BAT` that does it for you. Lab sites (`*.test`) pass straight through the proxy. A page that was never
archived gets a "Not in the RetroNet Web Cache" page; a missing picture or script gets an empty reply, so the rest
of the page still loads.

## The RetroNet BBS

`555-0171` is not an ISP line. It answers with a [Synchronet](https://www.synchro.net/) bulletin board system,
the way many people got online before the Internet. Dial it from HyperTerminal and type `NEW` to sign up. It has
message areas, a file area with ZMODEM downloads, and one node: a second caller gets a busy signal.

<img src="../images/bbs-synchronet.png" width="480" alt="The Synchronet main menu of the RetroNet BBS in HyperTerminal">

## BlueWave

BlueWave ("ride the wave") is a smaller second ISP on `555-0150`. It shares the NAS VM with RetroNet but keeps
its modem lines, addresses and firewall in a separate Linux network namespace. Its router is a Cisco 2621XM
running IOS 12.4 in Dynamips, and its web server is a period-correct **Red Hat 6.2 with Apache 1.3.12**, running
in QEMU inside GNS3.

<img src="../images/bluewave-portal.png" width="480" alt="The BlueWave Internet home page in Netscape">

## Transit and DNS

The transit router **T1** (AS 64600) sits between the two ISPs and exchanges routes with both over eBGP, so a
RetroNet customer can reach `www.bluewave.test` and a BlueWave customer can reach `www.retronet.test`. T1 also
hosts the root DNS server for the private `.test` top-level domain. Each ISP's resolver starts there, as real
resolvers start at the root servers.

None of these routers peers with anything real. All AS numbers are from the private range.

Next: [Subscriber machines](subscribers.md).

# How a call works

This page follows one call from the moment a Windows 98 PC dials RetroNet until a web page appears in Netscape.
Every hop below is real software doing what it did in 1999. Nothing is mocked except the telephone wire.

```mermaid
sequenceDiagram
  autonumber
  participant PC as Win98 PC (86Box)
  participant SB as macOS sandbox
  participant HG as Hunt group (socat + retro-lease)
  participant P as pppd on the NAS
  participant R as FreeRADIUS + PostgreSQL
  participant N as GNS3 network (R1, DNS, WWW)
  PC->>PC: ATDT5550142, phonebook gives 127.0.0.1:5401
  PC->>SB: TCP connect to 127.0.0.1:5401
  SB-->>PC: allowed (a phonebook port), anything else denied
  SB->>HG: UTM forwards the port into the isolated VM
  HG->>HG: take the first free line (1 to 4), else hang up
  HG->>P: start pppd on line N with address 10.64.1.1N
  PC->>P: LCP (link options), then CHAP login
  P->>R: Access-Request for the user
  R-->>P: Access-Accept + plan (time limits, speed profile)
  P-->>PC: IPCP: your address 10.64.1.1N, DNS 10.65.0.53
  P->>R: Accounting-Start (and an update every few minutes)
  PC->>N: DNS lookup and HTTP request, routed by R1
  N-->>PC: the RetroNet home page
  PC->>P: hang up
  P->>R: Accounting-Stop, then one call record in cdr.log
```

## 1. The modem and the phone book

The subscriber PCs are emulated by [86Box](https://86box.net/), a cycle-accurate PC emulator. Each machine has a
serial port with an emulated Hayes-compatible modem. Windows 98 sees a normal "Standard 56000 bps V90 Modem" and
uses ordinary Dial-Up Networking.

<img src="../images/win98-dial.png" width="480" alt="Windows 98 Connect To dialog for RetroNet, phone number 5550142, user dialtest">

When Windows sends `ATDT5550142`, 86Box looks the number up in a phone book file and opens a TCP connection to
the address listed there. Every number points at a port on the Mac's own loopback interface:

| Number | Goes to | What answers |
|---|---|---|
| 555-0142 | `127.0.0.1:5401` | RetroNet's four-line modem bank (PPP) |
| 555-0144 | `127.0.0.1:5401` | the same modem bank; log in as `signup` for the online signup |
| 555-0143 | `127.0.0.1:5403` | RetroNet over a noisy line |
| 555-0150 | `127.0.0.1:5411` | BlueWave, the second ISP |
| 555-0171 | `127.0.0.1:5471` | the RetroNet BBS (terminal, no PPP) |
| 555-0199 | `127.0.0.1:5499` | always busy |

The locally built 86Box adds two things the stock version lacks. It plays a modem handshake rebuilt from the ITU
V.34 and V.90 specifications, so you hear the screech while the call connects. And it reports `BUSY` when the far
end hangs up before answering, which is how `555-0199` and a full modem bank sound busy instead of just failing.

## 2. The sandbox

The phone book is a convenience, not a security boundary: a guest could type any `ATDT` string, including a raw IP
address. So 86Box only ever starts through a launcher that wraps it in a macOS `sandbox-exec` profile. The
profile denies all networking except outbound connections to exactly the five phone book ports on localhost. If
the profile cannot be applied, the launcher refuses to start 86Box at all. See [Isolation and
safety](isolation.md) for the details and the tests.

## 3. Into the access server VM

The access server (the "NAS", network access server) is a Debian VM called `retrolab`, run by
[UTM](https://mac.getutm.app/). UTM forwards the five phone ports from the Mac's loopback into the VM. The VM
runs with UTM's isolation setting on, so it can accept those forwarded connections but cannot open any connection
out to the Mac's network or the Internet.

## 4. The hunt group

A real ISP had a bank of modems behind one phone number: the phone company's "hunt group" rang the next free
line. RetroNet does the same with `socat` listening on port 5401. For each call it runs `retro-lease`, which locks
the first free line (1 to 4), gives that line its fixed subscriber address (`10.64.1.10` to `10.64.1.13`), and
starts `pppd` on it. If all four lines are taken, the call is hung up and the caller's modem reports `BUSY`.

Wrapped around every call is `retro-cdr`, which writes one call-detail record when the call ends: number, start
and end time, duration, outcome (connected, busy, auth failure, dropped), line and user.

The noisy line (`555-0143`) puts `retro-noise` in the middle, which flips bits at a fixed error rate. PPP's
checksums throw the damaged frames away and TCP retransmits them, so pages load slowly, just as on a bad line.

## 5. PPP and RADIUS

`pppd` speaks the real protocol to Windows' dial-up stack:

1. **LCP** agrees on link options such as the maximum frame size and the authentication method.
2. **CHAP** checks the user name and password. `pppd` does not know any passwords itself. It asks the ISP's
   FreeRADIUS server, which looks the user up in PostgreSQL and answers with Accept or Reject.
3. The Accept carries the customer's **plan**. The *unlimited* plan (US$19.95) gets V.90 speed (48 kbit/s down,
   31.2 kbit/s up) and a 20-minute idle timeout. The *hobbyist* plan (US$9.95) gets V.34 speed (33.6 kbit/s),
   20 hours a month and a 2-hour session limit. A script on the NAS applies the speed with Linux traffic shaping.
4. **IPCP** hands Windows its IP address and RetroNet's DNS server.

While the call is up, `pppd` sends RADIUS accounting updates (bytes in and out, session time). That is what feeds
"who's online", usage and billing in the [NOC](noc.md).

## 6. Onto the ISP's network

Each `pppd` gets a point-to-point interface on the NAS. The NAS routes subscriber traffic through a bridge into the
[GNS3](https://www.gns3.com/) network running in the same VM. Its firewall (nftables) only lets subscribers reach
what a customer should: the service network and the other ISP, never RetroNet's back-office network or the
management network.

In GNS3, router **R1** (FRR) connects three things:

- the service network `10.65.0.0/24`: DNS, web and FTP, mail, news, IRC, shell and the web cache;
- the back-office network `10.65.1.0/24`: FreeRADIUS and PostgreSQL, unreachable for subscribers;
- the transit router **T1**, which carries BGP routes between RetroNet (AS 64601) and BlueWave (AS 64602).

Windows looks up `www.retronet.test` at `10.65.0.53`, sends the HTTP request through R1 to the web server at
`10.65.0.80`, and Netscape draws the page.

<img src="../images/win98-netscape-portal.png" width="480" alt="Netscape Communicator 4.03 showing the RetroNet Home Page">

## 7. Hanging up

When the subscriber disconnects, `pppd` sends a final accounting record to RADIUS, the line's lock is released
for the next caller, and `retro-cdr` writes the call record. The NOC wallboard's "modem lines in use" lamp goes
dark again.

## Second ISP: the same path, separated

BlueWave (`555-0150`) uses the same NAS VM, but its lines run in a separate Linux network namespace with their
own `pppd`, addresses (`10.66.1.x`) and firewall. BlueWave's router is a Cisco 2621XM running IOS 12.4 under
Dynamips. A BlueWave subscriber can still visit `www.retronet.test`, because the two ISPs exchange routes over BGP
through T1, just as two real ISPs would through a transit provider.

Next: [The ISPs and their services](isps-and-services.md).

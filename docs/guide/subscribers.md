# Subscriber machines

The customers' computers are 86Box machines: a 233 MHz Pentium MMX on an Intel 430TX board, an S3 Trio64V+
video card, a Sound Blaster 16 and an emulated modem on COM1. They have no network card. The modem is their only
way out, so everything a subscriber does goes through a dial-up call.

Every machine is built from your own installation media by a script, with no clicking. Each build runs
unattended through the 86Box automation socket and finishes with an isolation test before the machine may dial.

## Windows 98 SE

The main subscriber. [`tools/win98-build.py`](../../tools/win98-build.py) installs Windows 98 SE from your CD
in about eight minutes using a generated `MSBATCH.INF`. [`tools/win98-dun.py`](../../tools/win98-dun.py) then
creates the "RetroNet" Dial-Up Networking entry with period-correct settings (PPP, TCP/IP only, server-assigned
address and DNS) and makes a first call.

<p>
  <img src="../images/win98-dial.png" width="400" alt="Dial-Up Networking Connect To dialog for RetroNet">
  <img src="../images/win98-busy.png" width="400" alt="HyperTerminal reporting Busy when dialling 555-0199">
</p>

### The period apps

[`tools/win98-apps.py`](../../tools/win98-apps.py) builds a small CD from your own copies of four classic
Internet programs and installs them unattended. Each one is pre-configured for RetroNet's servers. None of them
stores a password; each asks when it connects.

| Program | Configured for |
|---|---|
| Netscape Communicator 4.03 | home page `www.retronet.test`, mail and news servers |
| Eudora Pro 2.1.2 | `mail.retronet.test` (SMTP and POP3) |
| WS_FTP LE | a saved profile for `ftp.retronet.test` |
| mIRC 5.91 | `irc.retronet.test`, joins `#retronet` |

<p>
  <img src="../images/win98-netscape-portal.png" width="400" alt="Netscape Communicator 4.03 on the RetroNet home page">
  <img src="../images/win98-eudora.png" width="400" alt="Eudora Pro announcing new mail">
</p>
<p>
  <img src="../images/win98-mirc.png" width="400" alt="mIRC in #retronet">
  <img src="../images/win98-wsftp.png" width="400" alt="WS_FTP LE listing the member's public_html on ftp.retronet.test">
</p>

The apps CD also carries `PROXY.BAT`, which points Netscape at the [web cache](isps-and-services.md#the-retronet-web-cache).

## Windows 3.1 with Trumpet Winsock

Before Windows 95, getting a PC online meant adding a TCP/IP stack yourself. The Windows 3.1 subscriber
([`tools/win31-build.py`](../../tools/win31-build.py)) runs Trumpet Winsock 3.0, which dials with its own login
script, negotiates PPP with CHAP, and then lets Winsock programs use the connection.

<img src="../images/win31-trumpet-ping.png" width="480" alt="Trumpet Winsock on Windows 3.1, pinging www.retronet.test at 10.65.0.80 after a CHAP login">

## Linux subscribers

Three Linux distributions from 1999–2000, each installed from its original CDs by
[`tools/linux-build.py`](../../tools/linux-build.py) and dialling with `pppd` and `chat`, as Linux users did then:

| Distribution | Desktop | Browser in the screenshots |
|---|---|---|
| Red Hat 6.2 | KDE 1 | Konqueror's predecessor, kfm |
| Debian 2.2 "potato" | GNOME 1.0 with Enlightenment | Lynx in a terminal |
| Slackware 7.1 | KDE 1 | kfm |

<p>
  <img src="../images/redhat62-kde.png" width="400" alt="Red Hat 6.2 with KDE 1 showing the RetroNet home page in kfm">
  <img src="../images/debian22-gnome.png" width="400" alt="Debian 2.2 with GNOME showing the RetroNet home page in Lynx">
</p>

The step-by-step notes are in [`docs/runbooks/linux-subscribers.md`](../runbooks/linux-subscribers.md).

## Adding more subscribers

`./labctl subscriber add NAME --from MACHINE_DIR --baud 33600` makes an APFS clone of an existing machine
(instant and almost free on disk) with its own phone book and serial speed. Run the isolation test on it before
its first call (see [Isolation and safety](isolation.md)). Four
subscribers can be online at once on RetroNet, matching the four lines in the modem bank, plus two on BlueWave.

Next: [Running the ISP: the NOC](noc.md).

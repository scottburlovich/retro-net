# Phase 6 approval list: ISP services (draft, 2026-12-06)

Starting point: checkpoint `p2-final`. Goal (brief Phase 6, Branch A, fully offline): Win98 over PPP can browse a portal and personal pages, publish its own page by FTP, send and receive internal mail, read news and chat on IRC. Nothing can relay or leak out. Each step lists its commands and inverse; nothing runs until approved. **86Box stays off during install windows, and T1-N/T2-N re-run before any dial.**

Package availability checked 2026-12-06: Alpine v3.25 aarch64 has postfix 3.11.8, dovecot 2.4.5 (+ pop3d), vsftpd 3.0.5 and ngircd 28. **Alpine has no INN or leafnode**, so news uses Debian 13 `inn2` 2.7.3 on `debian:trixie-slim`.

## Service plan (ISP1 service LAN 10.65.0.0/24, brief §6.1)
| Node | Address | Image (built from pinned base) | Serves | Win98 client |
|---|---|---|---|---|
| WWW | .80 | `retro-www:1` = nginx stable-alpine digest + vsftpd | portal `www`, directory/search page, personal pages `/~user/`, FTP upload into `~/public_html` | IE 5, `ftp.exe` |
| MAIL | .25 | `retro-mail:1` = Alpine digest + postfix + dovecot | SMTP 25 (retronet.test only, never relays), POP3 110, IMAP 143 (plaintext, lab only) | Outlook Express |
| NEWS | .119 | `retro-news:1` = trixie-slim digest + inn2 | NNTP 119, local groups `retronet.*` | Outlook Express (News) |
| IRC | .66 | `retro-irc:1` = Alpine digest + ngircd | IRC 6667, `irc.retronet.test`, `#retronet` | `telnet` (no IRC client in Win98; mIRC only if you have a copy) |
| DNS | .53 | retro-dns:1 (existing) | adds A/MX/PTR for the names above | |

- WWW and FTP share one container, because personal pages need FTP uploads to land where nginx serves them. GNS3 volumes are per node.
- SW1 grows from 4 to 8 ports. R1 is unchanged.
- No NAS firewall change is needed: forwarding already allows `ppp+ ↔ br-isp1-up` for 10.64.1.0/24 both ways, so passive and active FTP both work (there's no NAT to break them).
- Lab users are synthetic: `dialtest` plus a second user `retrouser`, so mail can go between two people. Passwords are generated into `local/secrets/services.env`, and only `*.example` is committed.

## 1. Repo work (no host or VM change)
- Add these to the repo:
  - Dockerfiles: `isp/services/{www,mail,news,irc}/Dockerfile`.
  - Configs: `isp/gns3/isp1/{www,mail,news,irc}/…`.
  - Period HTML 3.2 pages: portal, a "RetroSearch" directory and a `~dialtest` sample page.
- Extend `build-isp1.py`: the 4 new nodes and SW1 with 8 ports. Mail and FTP users are created at container start from an env file written into the node, never baked into the image.
- Extend `unbound.conf`: `mail`, `pop`, `smtp`, `news`, `irc` and `ftp` (CNAME `www`), MX `mail.retronet.test`, plus PTRs.
- Inverse: git revert.

## 2. Install window: build images (Isolate off, 86Box off)
```
infrastructure/host/make-retrolab-utm.py --update ~/RetroLab/vms/retrolab.utm      # isolate off; quit/reopen UTM; boot
sudo docker pull debian:trixie-slim            # record digest in docs/versions.md
for s in www mail news irc; do sudo docker build --network host \
    --build-arg BASE=<pinned digest> -t retro-$s:1 /tmp/ctx-$s; done   # Dockerfiles copied from the repo
infrastructure/host/make-retrolab-utm.py --isolate --update …           # close the window; quit/reopen UTM; boot
```
- Check after closing: QEMU `restrict=on`, VM egress blocked, forwards 127.0.0.1 only.
- Inverse: `sudo docker rmi retro-{www,mail,news,irc}:1 debian:trixie-slim`, or restore `p2-final`.

## 3. Rebuild the topology
`build-isp1.py down && build-isp1.py up`. The GNS3 project is rebuilt from the repo; nothing in it is hand-edited.
Inverse: `down`, then `up` from the `p2-final` tag.

## 4. Tests (proposed T6 catalogue, added to `docs/tests.md`)
| ID | Test | Pass |
|---|---|---|
| T6-01 | IE: portal, directory page and `~dialtest` by name | pages + images load; nginx logs 10.64.1.10 |
| T6-02 | `ftp ftp.retronet.test` as dialtest, `put` an HTML file into `public_html` | file appears at `http://www.retronet.test/~dialtest/` |
| T6-03 | Outlook Express: dialtest → retrouser@retronet.test, then fetch as retrouser (POP3) | delivered; headers show the internal path only |
| T6-04 | No relay: mail to `someone@example.com`, plus an SMTP `RCPT` probe from the NAS | rejected at RCPT ("Relay access denied"); nothing queued; no DNS query leaves the LAN |
| T6-05 | OE News: list `retronet.*`, post and read back | article visible |
| T6-06 | IRC via `telnet irc.retronet.test 6667` (NICK/USER/JOIN #retronet), plus a second client from the NAS | messages exchanged |
| T6-07 | Egress: every new container cannot reach 1.1.1.1, the LAN or slirp; Mac cannot reach 10.65/16 | blocked (as T2-05) |
| T6-N | Full T1-N/T2-N dial list after the window closes and after the topology rebuild; E6 diff | passed; no new host listeners |
| T6-R | Regression: CHAP call, NAS page, T2-01/02 | passed |

## 5. Checkpoint
`p6-final` (both machines stopped) + signed tag, after the Phase 6 report.

## Not in this phase
- Branch B/C proxies to the real web: never without a new decision.
- Historical server OSes (Branch D).
- Game servers.
- Period clients beyond what ships with Win98 SE.

## Storage
4 images on Alpine about 60 MB together, trixie-slim + inn2 about 150 MB. Well within budget (137 GiB free, floor 100).

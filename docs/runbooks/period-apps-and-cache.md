# Period apps (11.6) and the RetroNet Web Cache (11.10)

## Win98 subscriber with Netscape, Eudora, WS_FTP and mIRC (D24)
1. `python3 tools/win98-apps.py stage` builds `~/RetroLab/build/win98-apps.iso` from the owner's four archives in `../retro-net-media` (refuses if the staging folder exists; move it aside to rebuild).
2. `./labctl subscriber add win98-apps --from ~/RetroLab/machines/win98-e2e` (any Phase 8 machine with the RetroNet connectoid and saved password).
3. `python3 tools/win98-apps.py --copied install ~/RetroLab/machines/win98-apps tests/evidence/<dir>` runs offline, fast-forward, about 10 min, and fails unless COM1 reports all four apps, Netscape's lab home page and the WS_FTP profile.
4. Online check: `python3 tests/t11_6_online.py ~/RetroLab/machines/win98-apps tests/evidence/<dir>`. The guest runs unheld (normal speed) for the whole call. Don't test dial-up on a held guest: it only runs while it is being stepped, so pppd's LCP echo times out while it is paused, and tight stepping can run its clock ahead of the wall clock.
   Server side: `docker logs GNS3.WWW.<pid>` (portal from 10.64.x), `GNS3.IRC.<pid>` (retro98), `GNS3.MAIL.<pid>` (postfix + dovecot login for dialtest), vsftpd in WWW.

The apps ask for the dialtest password themselves (Eudora at Check Mail, WS_FTP at Connect); nothing stores it.

## RetroNet Web Cache (D25)
1. Harvest once, on the host: `python3 tools/archive.py harvest` (sites in `isp/archive/sites.txt`; about one request per 6 s; about an hour for 12 sites). It skips sites whose WARC already exists, so an interrupted run resumes per site (a `.part` file is the unfinished one; move it aside).
2. `python3 tools/archive.py tree` writes `~/RetroLab/build/archive-tree/` (refuses if it exists).
3. `python3 isp/gns3/build-isp1.py up` uploads the tree to the CACHE node (10.65.0.8) and restarts it.
4. Subscribers: machines built with `win98-apps.py` already have the proxy (`POST.BAT` calls `D:\PROXY.BAT`); run `D:\PROXY.BAT` with Netscape closed on older ones, or set it by hand in Netscape Edit → Preferences → Advanced → Proxies → Manual: HTTP proxy `cache.retronet.test` port `8080`. `http://cache.retronet.test/` lists the cached sites. Lab sites keep working through the proxy.
5. Check over dial-up: `python3 tests/t11_10_online.py ~/RetroLab/machines/win98-apps tests/evidence/<dir> [url ...]`.

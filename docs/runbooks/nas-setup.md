# retrolab NAS setup (Phase 1 steps 4–7, 15)

## VM (bundle built by script, not the UTM GUI)
UTM 4.5.3 scripting can't add a display or set port forwards, and its own container blocks file access. So the bundle lives at `~/RetroLab/vms/retrolab.utm`, which also lets checkpoints be APFS clones (D8).
```
infrastructure/host/make-retrolab-utm.py ~/RetroLab/vms/retrolab.utm ~/development/retro-net-media/debian/debian-13.8.0-arm64-netinst.iso
open -a UTM ~/RetroLab/vms/retrolab.utm
/Applications/UTM.app/Contents/MacOS/utmctl start retrolab
lsof -nP -iTCP -sTCP:LISTEN | grep -i qemu    # must show only 127.0.0.1:2222 and 127.0.0.1:5401
```
- Result: QEMU + HVF, 2 vCPU, 1536 MB, 16 GiB qcow2, virtio-ramfb display, ptty serial console, Emulated VLAN.
- Isolate is off for the install window (D11). Rebuild with `--isolate`, or set `IsolateFromHost` true in `config.plist` (VM stopped).

## Debian install
Minimal: no desktop, "SSH server" + "standard system utilities". Hostname `retrolab`. Synthetic admin user; add an SSH key afterwards and disable password SSH.

## Packages (install window)
`apt-get install --no-install-recommends ppp socat busybox nftables tcpdump python3`
Record versions: `dpkg -l ppp socat busybox nftables | tail -4 > /root/versions.txt`.

## Close the install window
Shut down → UTM Isolate Guest from Host **on** → boot. Then run E4 / T1-N06 / T1-N07 before anything else.
Checkpoint `p1-baseline` (VM stopped): `cp -c -R "<retrolab.utm>" ~/RetroLab/checkpoints/p1-baseline/` and `git tag p1-baseline`.

## NAS config (after T1-N01..N07 pass)
From the repo (scp via `-P 2222 localhost`), as root:
```
install -m 644 isp/ppp/peers/retro-line /etc/ppp/peers/retro-line
install -m 600 <generated pap-secrets> /etc/ppp/pap-secrets      # from local/secrets, never the .example
install -m 755 isp/ppp/retro-session /etc/ppp/ip-up.d/retro-session
install -m 755 isp/ppp/retro-session /etc/ppp/ip-down.d/retro-session
install -m 644 isp/nas/nas0.interfaces /etc/network/interfaces.d/nas0 && ifup nas0
install -m 644 isp/nas/99-retro.conf /etc/sysctl.d/99-retro.conf && sysctl --system
install -m 644 isp/nas/nftables.conf /etc/nftables.conf && nft -c -f /etc/nftables.conf && systemctl enable --now nftables
mkdir -p /srv/www-test && cp isp/services/www-test/* /srv/www-test/
python3 -c "import sys; sys.stdout.buffer.write(bytes(range(256))*512)" > /srv/www-test/allbytes.dat
install -m 644 isp/ppp/systemd/*.service /etc/systemd/system/ && systemctl daemon-reload
systemctl enable --now retro-www retro-line1
```
Rollback: `systemctl disable --now retro-line1 retro-www nftables`, remove the files above, or restore `p1-baseline` (move live bundle aside first).

#!/bin/sh
# retro-shell start (Phase 11.3). Site rules come from the node file /etc/retro/rules.sh (no image rebuild to change).
echo "nameserver 10.65.0.53" > /etc/resolv.conf   # RetroNet DNS (GNS3 Docker nodes get none)
echo "search retronet.test" >> /etc/resolv.conf
[ -f /etc/retro/rules.sh ] && . /etc/retro/rules.sh
[ -f /etc/retro/motd ] && cp /etc/retro/motd /etc/motd
echo "shell.retronet.test" > /etc/hostname; hostname shell
exec /usr/sbin/telnetd -F -p 23 -l /bin/login   # busybox-extras: its own binary, not a busybox applet

#!/bin/sh
# Retro Internet Lab Phase 11.5: configure a period Linux subscriber from the folder floppy (run as root).
# Writes X, PPP, DNS and a "dial" user. Inverse: restore the files saved as *.pre-retro.
set -e
F=/mnt/floppy
for f in /etc/X11/XF86Config /etc/XF86Config /etc/resolv.conf /etc/ppp/chap-secrets; do
  [ -f $f ] && [ ! -f $f.pre-retro ] && cp -p $f $f.pre-retro
done
if [ -d /etc/X11 ]; then tr -d '\r' < $F/xf86conf > /etc/X11/XF86Config; ln -sf /etc/X11/XF86Config /etc/XF86Config
else tr -d '\r' < $F/xf86conf > /etc/XF86Config; fi
# Debian's X is a setuid wrapper (/etc/X11/Xserver), Red Hat's points at /etc/X11/X; only Slackware links X to the server itself
[ ! -f /etc/X11/Xserver ] && [ ! -L /etc/X11/X ] && [ -x /usr/X11R6/bin/XF86_S3 ] && ln -sf /usr/X11R6/bin/XF86_S3 /usr/X11R6/bin/X && chmod 4711 /usr/X11R6/bin/XF86_S3 || true  # 3.3.6 servers ran setuid root
mkdir -p /etc/ppp/peers
tr -d '\r' < $F/peer > /etc/ppp/peers/retronet
tr -d '\r' < $F/chat > /etc/ppp/chat-retronet
tr -d '\r' < $F/secrets > /etc/ppp/chap-secrets; chmod 600 /etc/ppp/chap-secrets
printf 'search retronet.test\nnameserver 10.65.0.53\n' > /etc/resolv.conf
for s in dialup hangup; do tr -d '\r' < $F/$s > /usr/local/bin/$s; chmod 755 /usr/local/bin/$s; done
U=$(sed -n 's/^GUEST_USER=//p' $F/user | tr -d '\r'); P=$(sed -n 's/^GUEST_USER_PASS=//p' $F/user | tr -d '\r')
G=$(for g in uucp dialout dip; do grep -q "^$g:" /etc/group && printf '%s,' $g; done); G=${G%,}  # Debian: dip runs pppd, dialout owns ttyS
id $U >/dev/null 2>&1 || useradd -m -s /bin/bash -G $G $U
echo "$U:$P" | chpasswd
[ -f /usr/sbin/pppd ] && chmod u+s /usr/sbin/pppd
echo RETRO-LINUX-SETUP-OK

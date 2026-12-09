#!/bin/sh
# Retro Internet Lab Phase 11.11: make a fresh Red Hat 6.2 Server install ISP2's www.bluewave.test (10.67.0.80).
# Run as root from the setup CD in 86Box (no NIC there); the disk then boots on a GNS3 QEMU node with an RTL8139 NIC (the 2.2.14 ne2k-pci and pcnet32 drivers drop the unpadded short frames QEMU delivers).
# Inverse: restore the files saved as *.pre-retro.
set -e
F=/mnt/floppy
N=/etc/sysconfig/network-scripts/ifcfg-eth0
C=/etc/httpd/conf/httpd.conf
for f in /etc/sysconfig/network $N /etc/conf.modules /etc/resolv.conf /etc/hosts /home/httpd/html/index.html $C /etc/lilo.conf; do
  [ -f $f ] && [ ! -f $f.pre-retro ] && cp -p $f $f.pre-retro
done
printf 'NETWORKING=yes\nHOSTNAME=www.bluewave.test\nGATEWAY=10.67.0.1\nGATEWAYDEV=eth0\n' > /etc/sysconfig/network
printf 'DEVICE=eth0\nBOOTPROTO=static\nIPADDR=10.67.0.80\nNETMASK=255.255.255.0\nNETWORK=10.67.0.0\nBROADCAST=10.67.0.255\nONBOOT=yes\n' > $N
{ grep -v '^alias eth0' /etc/conf.modules.pre-retro; echo 'alias eth0 rtl8139'; } > /etc/conf.modules
printf 'search bluewave.test\nnameserver 10.67.0.53\n' > /etc/resolv.conf
printf '127.0.0.1\tlocalhost.localdomain localhost\n10.67.0.80\twww.bluewave.test www\n' > /etc/hosts
tr -d '\r' < $F/index.html > /home/httpd/html/index.html
# RH 6.2's sed has no -i
sed 's/^#ServerName .*/ServerName www.bluewave.test/' $C.pre-retro > $C
/sbin/chkconfig httpd on
# QEMU's BIOS may report another CHS geometry than 86Box did; LILO's linear sector addresses don't depend on it
grep -q '^linear' /etc/lilo.conf || { (echo linear; cat /etc/lilo.conf.pre-retro) > /etc/lilo.conf; /sbin/lilo; }
echo RETRO-RH62-WWW-SETUP-OK

#!/bin/bash
# E6: save the VM's network state for before/after diffs. Read-only.
# Usage: tests/vm_net_snapshot.sh <evidence-dir> [host]   (run from the repo root; host default retrolab)
set -euo pipefail
out=${1:?evidence dir}; host=${2:-retrolab}; mkdir -p "$out"
ssh -F local/ssh_config -o BatchMode=yes "$host" 'bash -s' > "$out/net-state.txt" 2>&1 <<'R'
s(){ echo "### $*"; sudo -n "$@" 2>&1 || true; }
s nft list ruleset
s ip -br link
s ip -br addr
s ip route
s ip -6 route
s ip netns list
s bridge link
s ss -lntup
s /usr/sbin/sysctl net.ipv4.ip_forward net.ipv4.conf.all.forwarding net.ipv6.conf.all.disable_ipv6 net.ipv6.conf.all.forwarding net.bridge.bridge-nf-call-iptables
s systemctl is-active nftables docker gns3server retro-line1 retro-www
R
# stable form for diffing: drop socket inodes/pids/ephemeral ports noise
sed -E 's/users:\(\(.*\)\)//; s/ +$//' "$out/net-state.txt" > "$out/net-state.norm"
echo "saved $out/net-state.txt"
# T8-03: hashes of the files the NAS role manages (plus units and local binaries)
ssh -F local/ssh_config -o BatchMode=yes "$host" 'sudo -n find /etc/ppp /etc/nftables.conf /etc/network /etc/sysctl.d /etc/systemd/system /etc/docker /etc/retro-isp /var/lib/gns3/gns3_server.conf /usr/local/sbin /usr/local/bin -xdev -type f 2>/dev/null | grep -v "\.[0-9]*\.[0-9-]*@\|~$" | sort | sudo -n xargs sha256sum' > "$out/managed-hashes.txt" 2>&1 || true

#!/bin/bash
# E6: save the VM's network state for before/after diffs. Read-only.
# Usage: tests/vm_net_snapshot.sh <evidence-dir>   (run from the repo root)
set -euo pipefail
out=${1:?evidence dir}; mkdir -p "$out"
ssh -F local/ssh_config -o BatchMode=yes retrolab 'bash -s' > "$out/net-state.txt" 2>&1 <<'R'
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

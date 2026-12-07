#!/bin/bash
# Deploy the Phase 1 NAS config (isp/) into the retrolab VM over SSH, or roll it back.
# Usage: deploy-nas.sh [--dry-run] apply | [--dry-run] rollback <backup-ts>
# apply: backs up every file it replaces to /var/backups/retro-isp/<ts>/ in the VM, prints <ts>.
# rollback: restores that backup, removes the files apply added, stops/disables the services.
set -euo pipefail
cd "$(dirname "$0")/../.."
SSH=(ssh -F local/ssh_config -o BatchMode=yes retrolab)
dry=0; [[ ${1:-} == --dry-run ]] && { dry=1; shift; }
mode=${1:-}; ts=${2:-$(date -u +%Y%m%dT%H%M%SZ)}
[[ $mode == apply || ($mode == rollback && -n ${2:-}) ]] || { echo "usage: $0 [--dry-run] apply | [--dry-run] rollback <ts>" >&2; exit 2; }

# repo source -> VM destination, mode[, group]
FILES="isp/ppp/peers/retro-line:/etc/ppp/peers/retro-line:644
local/secrets/pap-secrets:/etc/ppp/pap-secrets:600
local/secrets/chap-secrets:/etc/ppp/chap-secrets:600
isp/ppp/retro-lease:/usr/local/sbin/retro-lease:755
isp/ppp/retro-session:/etc/ppp/ip-up.d/retro-session:755
isp/ppp/retro-session:/etc/ppp/ip-down.d/retro-session:755
isp/ppp/systemd/retro-line1.service:/etc/systemd/system/retro-line1.service:644
isp/ppp/systemd/retro-www.service:/etc/systemd/system/retro-www.service:644
isp/nas/99-retro.conf:/etc/sysctl.d/99-retro.conf:644
isp/nas/nas0.interfaces:/etc/network/interfaces.d/nas0:644
isp/nas/br-isp1-up.interfaces:/etc/network/interfaces.d/br-isp1-up:644
isp/nas/nftables.conf:/etc/nftables.conf:644
isp/services/www-test/index.html:/srv/www-test/index.html:644
isp/services/www-test/led.gif:/srv/www-test/led.gif:644
local/secrets/gns3_server.conf:/var/lib/gns3/gns3_server.conf:640:gns3
isp/gns3/gns3server.service:/etc/systemd/system/gns3server.service:644"

B=/var/backups/retro-isp/$ts
if [[ $mode == apply ]]; then
  while IFS=: read -r src dst m g; do [[ -r $src ]] || { echo "missing $src" >&2; exit 1; }; done <<<"$FILES"
  grep -q 'CHANGE-ME' local/secrets/pap-secrets local/secrets/chap-secrets local/secrets/gns3_server.conf && { echo "secrets still placeholders" >&2; exit 1; }
  remote="set -eu; B=$B; sudo mkdir -p \$B; : > /tmp/retro-added"
  while IFS=: read -r src dst m g; do
    remote+="; if [ -e $dst ]; then sudo mkdir -p \$B\$(dirname $dst) && sudo cp -a $dst \$B$dst; else echo $dst >> /tmp/retro-added; fi"
    remote+="; sudo install -D -m $m -o root -g ${g:-root} /tmp/retro-stage/$(echo "$src" | tr / _) $dst"
  done <<<"$FILES"
  # T1-10 transparency file: bytes 0..255 x256 (64 KiB), generated, not committed
  remote+="; [ -e /srv/www-test/allbytes.dat ] || echo /srv/www-test/allbytes.dat >> /tmp/retro-added"
  remote+="; python3 -I -c 'import sys; sys.stdout.buffer.write(bytes(range(256))*256)' | sudo tee /srv/www-test/allbytes.dat >/dev/null"
  remote+="; sudo cp /tmp/retro-added \$B/ADDED; sudo systemctl is-enabled nftables > /dev/null 2>&1 && echo enabled | sudo tee \$B/NFT_WAS >/dev/null || echo disabled | sudo tee \$B/NFT_WAS >/dev/null"
  remote+="; sudo nft -c -f /etc/nftables.conf"
  # safety net: flush the ruleset in 120 s unless cancelled after SSH is verified
  remote+="; sudo systemd-run --unit=retro-nft-guard --on-active=120 /usr/sbin/nft flush ruleset"
  remote+="; sudo systemctl enable nftables; sudo systemctl restart nftables; sudo /usr/sbin/sysctl -q --system; sudo ifup nas0; sudo ifup br-isp1-up"
  remote+="; sudo systemctl daemon-reload; sudo systemctl enable --now retro-www retro-line1 gns3server; sudo systemctl restart gns3server; echo BACKUP=$ts"
  if [[ $dry == 1 ]]; then echo "stage: $(cut -d: -f1 <<<"$FILES" | tr '\n' ' ')"; tr ';' '\n' <<<"$remote"; exit 0; fi
  stage=$(mktemp -d); trap 'rm -rf "${stage:?}"' EXIT
  while IFS=: read -r src dst m g; do cp "$src" "$stage/$(echo "$src" | tr / _)"; done <<<"$FILES"
  "${SSH[@]}" 'rm -rf /tmp/retro-stage && mkdir -m 700 /tmp/retro-stage'
  scp -q -F local/ssh_config "$stage"/* retrolab:/tmp/retro-stage/
  "${SSH[@]}" "$remote; rm -rf /tmp/retro-stage"
  # SSH still works after the firewall came up: cancel the guard
  "${SSH[@]}" 'sudo systemctl stop retro-nft-guard.timer; echo "ssh ok after nftables; guard cancelled"'
else
  remote="set -eu; B=$B; [ -d \$B ]"
  remote+="; sudo systemctl disable --now gns3server retro-line1 retro-www || true; sudo ifdown br-isp1-up || true; sudo ifdown nas0 || true"
  remote+="; for f in \$(cat \$B/ADDED); do sudo rm -f \$f; done"
  remote+="; (cd \$B && sudo find . -type f ! -name ADDED ! -name NFT_WAS) | while read f; do sudo cp -a \$B/\${f#./} /\${f#./}; done"
  remote+="; sudo systemctl daemon-reload; sudo nft flush ruleset"
  remote+="; [ \$(cat \$B/NFT_WAS) = enabled ] || sudo systemctl disable --now nftables"
  remote+="; sudo /usr/sbin/sysctl -q -w net.ipv4.ip_forward=0 net.ipv6.conf.all.disable_ipv6=0 net.ipv6.conf.default.disable_ipv6=0; echo ROLLED-BACK=$ts"
  if [[ $dry == 1 ]]; then tr ';' '\n' <<<"$remote"; exit 0; fi
  "${SSH[@]}" "$remote"
fi

#!/bin/bash
# Build a preseeded installer initrd: the ISO's install.a64/initrd.gz + an appended cpio with preseed.cfg,
# the admin's authorized key and a pre-generated SSH host key (so ssh can pin it before first boot).
# Usage: make-preseed-initrd.sh [--dry-run] <iso> <hostname> <out-initrd.gz>
#   Secrets: local/secrets/retrolab.env (RETROLAB_USER/PASS), local/secrets/retrolab_ed25519.pub.
#   Host key: local/secrets/<hostname>_host_ed25519{,.pub} (created if missing); known_hosts: local/ssh_known_hosts_<hostname>
set -euo pipefail
cd "$(dirname "$0")/../.."
dry=0; [[ ${1:-} == --dry-run ]] && { dry=1; shift; }
[[ $# -eq 3 ]] || { sed -n 2,6p "$0"; exit 2; }
iso=$1; host=$2; out=$3; S=local/secrets
. $S/retrolab.env
hk=$S/${host}_host_ed25519
echo "initrd: $iso:install.a64/initrd.gz + preseed($host, user $RETROLAB_USER) -> $out; host key $hk"
[[ $dry == 1 ]] && exit 0
[[ -f $hk ]] || ssh-keygen -q -t ed25519 -N '' -C "$host" -f "$hk"
echo "[127.0.0.1]:${SSH_PORT:-2222} $(cut -d' ' -f1,2 "$hk.pub")" > "local/ssh_known_hosts_$host"  # SSH_PORT: the VM's 127.0.0.1 forward to :22
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
hash=$(/opt/homebrew/opt/openssl@3/bin/openssl passwd -6 -stdin <<<"$RETROLAB_PASS")  # macOS LibreSSL has no -6
[[ $hash == '$6$'* ]] || { echo "password hash failed" >&2; exit 1; }
sed -e "s|@HOSTNAME@|$host|g" -e "s|@USER@|$RETROLAB_USER|g" -e "s|@HASH@|$hash|" \
    infrastructure/host/preseed/preseed.cfg.tmpl > "$w/preseed.cfg"
cp $S/retrolab_ed25519.pub "$w/authorized_keys"; cp "$hk" "$w/ssh_host_ed25519_key"; cp "$hk.pub" "$w/ssh_host_ed25519_key.pub"
bsdtar -xOf "$iso" install.a64/initrd.gz > "$out"
(cd "$w" && printf '%s\n' preseed.cfg authorized_keys ssh_host_ed25519_key ssh_host_ed25519_key.pub | cpio -o -H newc 2>/dev/null | gzip -9) >> "$out"
echo "wrote $out ($(wc -c < "$out") bytes)"

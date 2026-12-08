# /etc/retro/rules.sh on shell.retronet.test (sourced as root by retro-start; Phase 11.3).
# Shell users sit on the service LAN: close the backend LAN (AAA, DB) that subscribers can't reach either. Routes need
# root, which shell users don't have. The NOC LAN needs no rule here: the NAS forwards only replies towards 10.99.0.30,
# and a prohibit route would also block this host's replies to Nagios.
ip route replace prohibit 10.65.1.0/24

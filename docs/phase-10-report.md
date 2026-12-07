# Phase 10 report: NOC VM and staff apps (2026-12-07)

Ran from `p5-final` under `phase-10-approval.md` (owner: "All phases including 11's additional ideas approved"). Evidence: `tests/evidence/INDEX.md` (T10-*).

| Test | Result |
|---|---|
| T10-N isolation | **passed**: `noc` and `retrolab` have no egress or default route; every VM listener on the Mac is 127.0.0.1 (TCP 2222, 2223, 3080, 5000–5009, 5401, 8098; UDP 5600/5601); paced T1-N 11/11 dials, 290 s batch |
| T10-01 Nagios | passed: 19 services OK; WWW stopped → HTTP CRITICAL in 51 s (HARD 112 s), OK 51 s after restart; alerts in `/var/mail/noc` |
| T10-02 MRTG | passed: lines-in-use reached 4 during four held calls; subscriber traffic graphed |
| T10-03 syslog | passed: CHAP and `retro-lease` lines from a call on `noc` 3 s after dialling |
| T10-04 new customer | passed: `lee42` created through the web app only, dialled in over RADIUS, received mail over POP3, has `~lee42` |
| T10-05 disable / kick | passed: disabled login refused; Kick ended the call, lease and pppd freed |
| T10-06 who's online | passed: 4 rows, RADIUS and NAS leases agree |
| T10-07 billing | passed (after a fix, see Findings): page hours equal `sum(radacct.acctsessiontime)` for all 6 users; invoice renders |
| T10-08 config backup | passed: an R1 description change shows as a git diff; reverted |
| T10-09 subscriber → NOC/backend | passed: 10.99.0.0/24 and 10.65.1.0/24 blocked, drop counters rose, service LAN reachable |
| T10-10 flows | passed: the subscriber is the top talker |

Runners: `tests/t10.py EVIDENCE_DIR [IDs]` (host) and `tests/t10_web.py pages`. The final run is `T10-FINAL-20261207`. Its T10-07 line was re-run in the same directory after the fix.

## What changed
- **`noc` VM**, built by `labctl vm build noc`: preseeded Debian 13, 2 GiB, 12 GiB disk.
  - Install window: the approval's package list plus `fcgiwrap`, because nginx needs it for the CGIs. apache2 wasn't installed.
  - Isolated afterwards.
  - Web: `http://127.0.0.1:8098/`.
- **Management LAN 10.99.0.0/24.** A second virtio NIC on each VM (`enp0s8`) over a QEMU UDP socket pair on 127.0.0.1:5600/5601.
  - `make-retrolab-utm.py` has per-VM profiles: memory, disk, forwards, mgmt NIC. A preseed install gets one NIC only; `--clear-boot` adds the mgmt NIC.
  - `noc` routes only 10.64.255.0/30 and 10.65.0.0/23 via 10.99.0.10.
  - R1 has a static route back.
- **NAS**:
  - nftables: the NOC may reach the ISP1 LANs (listed ports only), replies only come back, `ppp*` → 10.99.0.0/24 is dropped, and drops are logged at a rate limit.
  - Named counters `ppp_down` and `ppp_up`.
  - `snmpd` (mgmt address only, NOC only) with extends `lines`, `pppbytes`, `leases`, `line1` through `retro-stat`.
  - rsyslog forwards to `noc`. Docker now uses the journald log driver, so container logs go along.
  - `retro-softflowd` exports NetFlow v5 from `br-isp1-up`.
  - User `noc` has a forced-command key (`retro-noc`: `kick USER`, `leases`, `config`).
  - `retro-provision.timer` runs every minute.
- **Images**:
  - `retro-r1:1` is FRR plus net-snmp.
  - `retro-mail:2`: Postfix and Dovecot look NOC mailboxes up in retro-db, delivering through `virtual(8)` to `/var/vmail`.
  - `retro-aaa:2` adds the NOC radtest client.
  - Old tags are kept as the inverse.
- **NOC apps**:
  - Nagios 4: 19 services. `retro-check` adds DNS, lines, `retro-line1`, RADIUS (probe user `nocprobe`, plan t60) and PostgreSQL checks.
  - MRTG (5-minute polls): lines, subscriber bytes, NAS uplink, R1 eth0–2.
  - SmokePing to every ISP1 host.
  - rsyslog writes `/var/log/retro/net.log`.
  - nfcapd.
  - gitweb over `retro-backup`: nightly and on demand (`systemctl start retro-backup`); it carries no secrets (checked against every secret value).
  - Nightly `pg_dump`, keeping 14.
- **Django 4.2 app** (`isp/noc/app`, gunicorn behind nginx):
  - Staff login also guards Nagios, MRTG, SmokePing and gitweb through `auth_request`.
  - Customers, accounts and tickets in the admin, which logs every change.
  - Accounts write `radcheck`/`radusergroup` (disabled means `Auth-Type := Reject`) and queue web-space jobs.
  - Pages: status, who's online with Kick, billing with invoices, log search, top talkers.
  - `manage.py bootstrap` runs migrations and creates staff before each start.
- **Secrets**: `tools/noc-seed.py` creates `noc.env` (SNMP community, Django key, staff, probe password), the kick key, and R1's `snmpd.conf`. `radius-seed.py` seeds `nocprobe`.
- **`labctl`**:
  - SSH port per VM (`SSH_PORTS`).
  - `vm build` fails if the VM stopped without installing.
  - `utm_reload` powers other running VMs off cleanly and restarts them afterwards. Before this, quitting UTM killed them.

## Deviations from the approval
- **Web port 8098, not 8080.** Docker Desktop holds 127.0.0.1:8080 on this host. QEMU then refuses to start, and the first build "finished" with an empty disk; `labctl` now catches that.
- **Mgmt link uses UDP socket netdevs, not TCP `listen`/`connect`.** Either VM can start first. The host listeners are UDP 5600/5601 on 127.0.0.1 (D14 amended).
- **MRTG polls every 5 minutes.** Shorter needs rrdtool.
- **T10-04 used a scripted POP3 client inside a real PPP session, not Outlook Express in Win98.** The mailbox, password and delivery path are the same. Driving OE by automation is left for later.
- **unbound and INN admit 10.99.0.30.** DNS queries; NNTP read-only. Nagios needs both.

## Findings
- **`inet::text` in PostgreSQL gives `10.64.1.10/32`.** Who's online matched no lease until it used `host()`.
- **Python's float `round()` disagreed with PostgreSQL** on 0.615 h. Billing hours now use `Decimal` half-up (T10-07 caught it).
- **The scripted clients' own pppd runs `/etc/ppp/ip-up.d` on the NAS too.** The session hook now acts only for `ipparam isp1-line*`. The older `sessions.jsonl` keeps both sides, as before.
- **Alpine's postfix and dovecot packages already create `vmail`** (uid 101, no vmail group). Dovecot's default `first_valid_uid` is 500, which refused the mailbox.
- **Debian's `mrtg.service` runs `--fhs`, which reads `/etc/mrtg/mrtg.cfg`**, not `/etc/mrtg.cfg`.
- **Nagios object files need braces on their own lines.** Nagios suppresses service alerts while the host is DOWN, so the host alert is the one that reaches the mailbox.
- **A failed Ansible task drops pending handlers** (seen in Phase 5 too). The roles now flush handlers before services start, so interfaces come up before `snmpd` binds.
- **Topology rebuilds still reset retro-db** (Phase 5). `noc-web` re-runs migrations and staff on start, and NOC customers survive only in the nightly dump. shortcut: restore `/var/backups/retro-noc/radius-*.sql.gz` by hand after a rebuild; automate if rebuilds become routine.

## Not done
- RANCID: no IOS router yet (Phase 9).
- Ticket creation from mail to `support@` (optional in the approval).

## State
- Checkpoint `p10-final` (tag `p10-final`): all VMs and machines stopped.
- Test customers `pat99` and `lee42` remain in retro-db. Their password is in `local/secrets/t10-customer.pass`.

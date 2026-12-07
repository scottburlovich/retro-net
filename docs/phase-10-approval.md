# Phase 10 approval list: NOC and staff operations apps (draft, 2026-12-06)

Starting point: `p5-final`. It needs Phase 5's database and is easiest after Phase 8, which builds the new VM. **Goal:** everything ISP staff would use to run the network and the business, reached from a browser on the Mac (`http://127.0.0.1:8080/`):
- monitoring, graphs, logs and flows;
- config backups;
- customers, provisioning, billing and tickets.

## Stack decision
- **Tools.** Use the tools ISPs of 1998–2001 really ran, in their current Debian 13 versions (all present for arm64, `tooling-packages.txt`):
  - Nagios 4.4.6 (NetSaint, 1999)
  - MRTG 2.17 (1995)
  - SmokePing 2.8 (2001)
  - net-snmp 5.9
  - rsyslog 8.2504
  - nfdump 1.7.5 / softflowd 1.1.1 (NetFlow v5, 1996)
  - RANCID 3.14 (1997), for the IOS router if Phase 9 adds one
- **In-house software.** Customers, billing and tickets get a **modern** Django 4.2 LTS app (Debian `python3-django`, behind `gunicorn` + nginx). Real ISPs wrote these in Perl CGI; we keep the era look (plain tables, grey intranet styling) and skip the 1999 security.
  - Django's admin gives create/edit screens for nothing; custom code is only the provisioning and billing views.
- **Not chosen:**
  - LibreNMS, NetBox, Grafana and Oxidized aren't in Debian 13 (`tooling-packages.txt`), so they'd need third-party repositories or binaries.
  - Prometheus is in Debian but isn't period.
  - Perl CGI + MySQL would be authentic but costly to keep safe.

## Where it runs
- **New UTM VM `noc`.** Debian 13 arm64, 2 vCPU, 2 GiB RAM, 12 GiB qcow2.
  - Built by `labctl` (Phase 8): preseed, then an install window, then Isolate on (QEMU `restrict=on`, no egress).
  - Host forwards on `127.0.0.1` only: 8080 → 80 (web), 2223 → 22.
- **Management network `10.99.0.0/24`** (brief §6.1): `retrolab` gets a second NIC at `.10` and `noc` sits at `.30`.
  - The link is a **QEMU socket netdev over loopback**: `-netdev socket,listen=127.0.0.1:5600` on `retrolab`, `connect=` on `noc`. That makes an L2 point-to-point link that never touches a host interface (experiment E10-1).
  - Fallback: run the NOC apps as containers inside `retrolab`.
- **The NAS stays the policy point**, as in Phase 5:
  - Forward rules allow `10.99.0.30` → `10.64.255.0/30`, `10.65.0.0/24` and `10.65.1.0/24` for SNMP, SSH, syslog, PostgreSQL and service checks only.
  - Routers return traffic through a static `10.99.0.0/24 via 10.64.255.1` on R1, not redistributed.
  - Nothing from `ppp*` may reach `10.99.0.0/24`.
  - shortcut: in-band management through the NAS rather than true out-of-band ports on every device. Upgrade if Phase 9 needs multi-ISP management.

## Apps
1. **NOC portal** (nginx `/`): links, a "network status" summary from Nagios, modem-bank lines in use.
2. **Monitoring**, Nagios checks:
   - NAS: SSH, `retro-line1`, lease count, free lines.
   - R1 and BGP state through SSH `vtysh` (Phase 9).
   - DNS query, HTTP, SMTP/POP3, NNTP, IRC.
   - RADIUS through `radtest` (`freeradius-utils` on `noc`).
   - PostgreSQL.
   - Alerts go to a local `noc` mailbox and the web UI.
3. **Graphs**:
   - MRTG over SNMP: NAS uplink, total `ppp*` traffic, a "modem lines in use" gauge (snmpd `extend`), R1 interfaces.
   - SmokePing to every ISP host.
   - R1's FRR image is rebuilt with net-snmp (Alpine `net-snmp`) on the same digest.
4. **Logs**:
   - rsyslog on `noc` receives from the NAS (pppd, retro-lease, socat, nftables drops), FreeRADIUS and the containers.
   - A Django page searches them by user, IP or time.
5. **Flows**: softflowd on the NAS exports `ppp*` flows to `nfcapd` on `noc`; a "top talkers" page sits on nfdump.
6. **Config backup**:
   - Nightly and on demand, the NAS `/etc` files and `vtysh show running-config` for every FRR router go into a git repo on `noc`, viewed through `gitweb`.
   - RANCID only if an IOS router appears.
   - Config *changes* are still pushed by Ansible from the host.
7. **Subscriber manager** (Django, on Phase 5's PostgreSQL):
   - Customers: name, fictional address, 555-01xx phone, status.
   - Accounts write RADIUS `radcheck` / `radusergroup` directly.
   - Plans map to Phase 5 groups.
   - Service flags: mailbox, personal web space, FTP.
   - Mail needs no provisioning job: the `retro-mail` image is rebuilt with `postfix-pgsql` / `dovecot-pgsql`, so it looks users up in the database.
   - Web and FTP directories: a small `retro-provision` timer on the NAS reads a queue table and runs `docker exec` in `retro-www`.
   - Disabling an account blocks the next login.
   - "Kick" runs a forced-command SSH key to the NAS: `retro-kick <user>` kills only that user's pppd, which frees the lease. pppd's radius plugin can't take RADIUS Disconnect messages [VERIFY at execution].
8. **Who's online**: open `radacct` rows next to live leases from the NAS (snmpd `extend`), flagging any disagreement.
9. **Billing**:
   - Monthly usage from `radacct` (hours, sessions, octets).
   - Fictional prices ($19.95 unlimited, $9.95 + $1.50/h over 20 h).
   - A printable HTML invoice.
   - No real payment handling, ever.
10. **Trouble tickets**: customer, subject, status, notes, assigned staff. Optionally, mail to `support@retronet.test` sent from Outlook Express in Win98 becomes a ticket through a POP3 poll.
11. **Staff accounts and audit**: Django auth with synthetic staff users in `local/secrets`. Django's admin log records each change.
12. **Backups**: nightly `pg_dump` and the config git repo live in `noc`, so checkpoints include them.

## Approval items (each with its inverse)
1. **Create `noc`** (bundle `~/RetroLab/vms/noc.utm`, about 4 GiB at first) through `labctl`. Inverse: move it to `displaced/`.
2. **Install window on `noc`:**
   ```
   apt-get install --no-install-recommends nginx python3-django python3-psycopg2 gunicorn nagios4 mrtg smokeping snmp rsyslog nfdump gitweb git postgresql-client freeradius-utils
   ```
   Then close the window (Isolate on, T10-N). Inverse: `apt purge`, or rebuild.
3. **Install window on `retrolab`:**
   - `apt-get install --no-install-recommends snmpd softflowd`
   - Rebuild the R1 FRR image with net-snmp, and `retro-mail` with the pgsql drivers.
   - Inverse: `apt purge`, previous image tags.
4. **`retrolab` second NIC** (socket netdev, VM restart) and **`noc` NIC**. Inverse: `make-utm.py --update` without it.
5. **NAS config:** the mgmt forward rules; rsyslog forwarding; snmpd restricted to `10.99.0.30` (read-only community from `local/secrets`); softflowd export; `retro-kick` and `retro-provision`. **R1:** static route. Inverse: Ansible backups, `git revert`.

## Tests
| ID | Test | Pass |
|---|---|---|
| T10-N | Isolation: `noc` has no egress; host listeners only on `127.0.0.1` (8080, 2223, 5600); T1-N on subscribers | passed (mandatory) |
| T10-01 | Nagios steady state; stop `retro-www`, then start it | All checks OK; HTTP goes CRITICAL within 2 check intervals, then recovers |
| T10-02 | MRTG during `t4_lines.sh` | "Lines in use" reaches 4; traffic graph shows the transfers |
| T10-03 | Syslog | CHAP and retro-lease lines from a call show up on `noc` within 10 s |
| T10-04 | Create a customer in the app | Dials in (RADIUS), receives mail in Outlook Express, has a `~user` page. No manual steps |
| T10-05 | Disable or kick | Next login rejected; kick ends the call and frees the lease |
| T10-06 | Who's online during 4 scripted calls | Matches pppd sessions and leases |
| T10-07 | Billing | Usage hours equal the sum of `radacct` sessions; invoice renders |
| T10-08 | Config backup after an R1 change | The change shows up as a git diff |
| T10-09 | Subscriber (t4 netns) to `10.99.0.30` and `10.65.1.0/24` | Blocked |
| T10-10 | Flows after a download | The subscriber's IP is the top talker |

## Checkpoint
`p10-final` (all VMs and subscribers stopped) + signed tag.

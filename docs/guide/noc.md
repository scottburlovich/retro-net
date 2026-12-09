# Running the ISP: the NOC

An ISP is more than modems and servers: someone has to sign up customers, bill them, and notice when the mail
server falls over. RetroNet's network operations centre runs on its own VM, `noc`, connected to the access server
by a private management link. Its web portal is at `http://127.0.0.1:8098/` on the Mac and needs a staff login.

The NOC tools are modern (Django, Nagios 4, MRTG), but they do the same jobs an ISP's NOC did in 1999.

## Status and the wallboard

The status page and the big-screen wallboard pull together the modem lines in use, who is online according to
RADIUS, today's calls and traffic, new signups and any Nagios problems. The wallboard reloads every 30 seconds.

<img src="../images/noc-wallboard.jpg" width="640" alt="The NOC wallboard: modem lines in use with four line lamps, online sessions, calls today, MB today, signups, problems, a tile per monitored service and two MRTG graphs">

<img src="../images/noc-status.jpg" width="640" alt="The NOC status page: modem lines in use, open RADIUS sessions, Nagios services all OK, and graphs">

## Customers, accounts and plans

Staff manage customers and their dial-up accounts in the portal. An account belongs to a plan:

| Plan | Price | Limits | Speed |
|---|---|---|---|
| Unlimited | US$19.95/month | 20-minute idle timeout, one call at a time | V.90: 48 kbit/s down, 31.2 kbit/s up |
| Hobbyist | US$9.95/month | 20 hours a month, 2 hours per call, one call at a time | V.34: 33.6 kbit/s |

Saving an account writes it to the RADIUS database, so the change applies on the customer's next call. Creating
one also queues a provisioning job that sets up the mailbox, FTP web space and shell login. Unticking *Active*
suspends the customer, and **Kick** on the *Who's online* page hangs up a live call.

The same data is available on the access server's command line through `ispctl`:

```bash
ssh -F local/ssh_config retrolab sudo ispctl sessions        # who is online now
ssh -F local/ssh_config retrolab sudo ispctl usage dialtest  # this month's calls, hours and bytes
```

## Billing

Billing comes straight from RADIUS accounting: every call's session time and byte counts, summed per account and
month, priced by plan, with a printable invoice per customer.

<img src="../images/noc-billing.jpg" width="640" alt="The NOC billing page for December 2026: calls, hours, octets in and out and amount per user, with invoice links">

## Monitoring

- **Nagios** checks every service the way a customer would use it: a RADIUS login, a DNS lookup of
  `www.retronet.test`, an HTTP fetch, POP3, SMTP, NNTP, IRC, telnet, plus the modem bank's free lines.
- **MRTG** graphs modem lines in use, subscriber traffic and every router interface, polled over SNMP.
- **SmokePing** tracks latency to the servers.

<img src="../images/noc-nagios.jpg" width="640" alt="Nagios service status: RADIUS, PostgreSQL, DNS, IRC, POP3, SMTP and the modem lines all OK">

<img src="../images/noc-mrtg.jpg" width="640" alt="MRTG graphs: modem bank lines in use, subscriber traffic, NAS uplink and R1 interfaces">

### Outage drills

`./labctl drill r1|dns|www|radius|modems|all EVIDENCE_DIR` breaks one thing on purpose (stops the router, the
DNS or web server, the RADIUS server, or fills all four modem lines), then records how long Nagios took to raise
the alert, what a subscriber saw, and how long recovery took after the fix.

## Logs, flows, call records and configs

- **Logs:** the access server forwards everything (pppd, the hunt group, firewall drops, and the GNS3 containers'
  logs) to the NOC over syslog, searchable from the portal.
- **Flows:** `softflowd` on the access server exports NetFlow to `nfcapd` on the NOC, which shows who talked to what.
- **Call records:** the access server writes one JSON line per call to `/var/log/retro-isp/cdr.log`: number dialled,
  start, end, duration, outcome (connected, busy, auth failure, dropped), line and user.
- **Config backups:** every night the access server's configuration and every FRR router's running config are
  committed to a git repository on the NOC, browsable in gitweb.

```bash
ssh -F local/ssh_config retrolab sudo tail -3 /var/log/retro-isp/cdr.log
```

## Tickets and the abuse desk

Tickets track customer problems. Complaints mailed to `abuse@retronet.test` become tickets automatically, linked
to the customer whose dial-up address sent the offending message (see [the abuse
desk](isps-and-services.md#the-abuse-desk)).

Next: [Isolation and safety](isolation.md).

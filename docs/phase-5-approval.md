# Phase 5 approval list: RADIUS AAA, accounting, service plans (draft, 2026-12-06)

Starting point: `p8-final`, or `p4-final` if Phase 8 hasn't run (then the steps below are done with today's scripts). **Goal:** subscriber credentials move out of `/etc/ppp/chap-secrets` into RADIUS. Every call is accounted (start, interim, stop). Plans set session limits. A CLI shows live state. Brief Branch A: modern FreeRADIUS with period authentication (CHAP-MD5).

## Design
- **Where AAA lives.** A new ISP1 backend LAN, `10.65.1.0/24`, sits behind R1 (`eth2` → SW2). Subscribers must never reach it.
  - `retro-aaa` at `.12`: FreeRADIUS 3.2.7 + `freeradius-postgresql`, from the Debian trixie digest (packages in `tooling-packages.txt`).
  - `retro-db` at `.54`: PostgreSQL 17 (Debian `postgresql` 17+278). It's the ISP's shared database, and Phase 10 adds its own schema.
  - Why PostgreSQL rather than files or SQLite (the brief asks for a reason): accounting writes from FreeRADIUS and the Phase 10 customer manager write to the same tables at the same time.
- **Enforcement point is the NAS.**
  - All subscriber traffic already passes the NAS forward chain. A new rule `iifname "ppp*" ip daddr 10.65.1.0/24 drop` goes before the existing accept.
  - FreeRADIUS `clients.conf` lists only the NAS (`10.64.255.1`). `pg_hba.conf` lists only `retro-aaa` (and the NOC host in Phase 10).
- **pppd side.**
  - The `radius.so` plugin is already built with our pppd 2.5.5 (`/usr/local/lib/pppd/2.5.5/radius.so`, `T4-20261207/ppp-2.5.5-install.log`).
  - The peer file `retro-line` gains `plugin radius.so` and `radius-config-file /etc/ppp/radius/radiusclient.conf`. In 2.5.4+ these are privileged options, which is fine because they're in the root-owned peer file. Exact file locations: [VERIFY] against the 2.5.5 source at execution.
  - `chap-secrets` becomes empty.
- **Addresses stay with the hunt group.**
  - `retro-lease` still picks the pool address before pppd starts (review finding 2). RADIUS returns no `Framed-IP-Address`.
  - shortcut: no static-IP customers. Adding them would mean `retro-lease` reserving the RADIUS-assigned address instead.
- **Accounting.**
  - The plugin sends Start, Stop and Interim updates. `Acct-Interim-Interval` (300 s) comes in the reply.
  - FreeRADIUS writes `radacct`.
  - When the NAS boots, a oneshot unit sends `Acct-Status-Type = Accounting-On` with `radclient` (`freeradius-utils` on the NAS). FreeRADIUS's `accounting_onoff_query` then closes sessions left open by a crash.
- **Plans** (`radusergroup` → `radgroupreply` / `radgroupcheck`):
  - `hobbyist`: 20 h/month via `rlm_sqlcounter`, `Session-Timeout` 2 h.
  - `unlimited`: `Idle-Timeout` 20 min.
  - `Simultaneous-Use := 1` on both.
  - A `speed-profile` reply attribute is captured by `radattr.so` for the optional V.90 shaping (Phase 11).
- **CLI `ispctl`** (on the NAS, `psql` in `retro-db` through `docker exec`):
  - `users`, `add <user> <plan>`, `passwd`, `disable`, `sessions`, `usage <user> [month]`.
  - Comes before any dashboard, as the brief asks.

## Approval items (each with its inverse)
1. **Install window** (Isolate off, 86Box off):
   - Build the `retro-aaa` and `retro-db` images on the pinned trixie-slim digest.
   - `apt-get install --no-install-recommends freeradius-utils` on the NAS for `radclient`.
   - Close: Isolate on, E4/T1-N07, E6 diff.
   - Inverse: `apt purge freeradius-utils`, `docker image rm`, or restore the checkpoint.
2. **Topology**: add SW2, `retro-aaa`, `retro-db` and R1 `eth2` (`10.65.1.1/24`) in `build-isp1.py` (Ansible role `topology` after Phase 8). Inverse: the previous `build-isp1.py up`.
3. **NAS**:
   - peer file with the plugin;
   - `/etc/ppp/radius/*` (client config, `servers` with the synthetic secret from `local/secrets/radius.env`, dictionary);
   - empty `chap-secrets`;
   - nftables backend-drop rule;
   - Accounting-On unit.
   - Inverse: Ansible's backups (`backup: yes`, a timestamped copy next to each file).
4. **Seed users**: `dialtest` (unlimited) and `dialtest2` (hobbyist). Passwords come from `local/secrets`. They're stored as `Cleartext-Password`, because CHAP-MD5 needs it, synthetic only. Inverse: drop the rows.

## Tests
| ID | Test | Pass |
|---|---|---|
| T5-N | Isolation after the window and the deploy | passed (mandatory) |
| T5-01 | `radtest` and a Win98 CHAP call for `dialtest` | Access-Accept; call gets a pool address |
| T5-02 | Wrong password; unknown user | Access-Reject; DUN error 691; lease freed |
| T5-03 | Accounting | One `radacct` row per call: Start → Interims → Stop. IP, duration and octets match the pppd log (±1 interim) |
| T5-04 | `kill -9` pppd, then NAS reboot | Stale row closed by Accounting-On; no open sessions left |
| T5-05 | Same user twice (`Simultaneous-Use 1`) | Second call rejected; first call unaffected |
| T5-06 | RADIUS container stopped | Calls rejected cleanly; leases freed; recover when it's back |
| T5-07 | Scripted client (t4 netns) to `10.65.1.12:1812/udp` and `10.65.1.54:5432` | Blocked; NAS drop counter rises |
| T5-08 | `Session-Timeout` (test plan set to 60 s) | pppd ends the call at 60 s ±5; Stop cause Session-Timeout |
| T5-09 | `ispctl sessions` during 4 scripted calls | Agrees with live pppd sessions and leases |
| T5-R | Regression: T4-01..04, T6-01 | passed |

## Checkpoint
`p5-final` + signed tag.

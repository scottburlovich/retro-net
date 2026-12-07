# Phase 11+ roadmap: more ideas (draft, 2026-12-06)

These are roadmap-level only. Each idea gets its own approval list when you pick it. Items marked "owner media" need installers or game data you supply, because nothing proprietary comes from unofficial sources.

| # | Idea | Value | Depends on | Notes |
|---|---|---|---|---|
| 11.1 | **V.90 asymmetric speeds per plan** (T3-04..06) | Realistic 44–50 kbit/s down / 31.2 up per customer | Phase 5 (`speed-profile` via `radattr.so`) | `tc` on `pppN` plus an IFB device for upload; documented as throughput simulation |
| 11.2 | **Online signup number** 5550144 | The classic "install CD → sign up → redial" flow | 5, 10 | Guest account limited to a signup page (nftables set per session); signup creates the customer in the Phase 10 app |
| 11.3 | **Unix shell accounts** (`shell.retronet.test`) | Telnet from Win98; pine/alpine, lynx, irssi, a `~/public_html` shell | 6 | Container with `telnetd`. Plaintext inside the lab only |
| 11.4 | **Phase 2b: IOS on Dynamips** | Real Cisco 2600 IOS 12.4 as an ISP router | E8 build approval | Owner image in `retro-net-media`; feeds the Phase 9 Branch |
| 11.5 | **More subscriber OSes** | Win95 + DUN 1.3, Win2000, NT4 | owner media | Phase 8 templates make each one a profile. Win 3.1 (owner has it) needs a third-party Winsock dialer (owner media) |
| 11.6 | **Period browsers and apps** | Netscape Communicator 4.x, Eudora, WS_FTP, mIRC | owner media | Installed by the Phase 8 RunOnce mechanism |
| 11.7 | **Game servers** | Quake / QuakeWorld / Quake 2 dedicated servers on the ISP, played over dial-up (86Box Voodoo) | owner media for game data | Engines are GPL source, built from the official repositories |
| 11.8 | **Outage drills ("game days")** | Scripted failures with NOC detection and recovery checks: R1 down, DNS down, RADIUS down, full modem bank, noisy line | 10 (and 7) | `labctl drill <name>`; pass = Nagios alerts and recovery within set times |
| 11.9 | **Abuse desk and spam** | Generated spam to `abuse@`, a Usenet traffic generator, tickets | 6, 10 | All synthetic, inside the lab |
| 11.10 | **Archive proxy (brief Phase 6 Branch B)** | Curated period websites served offline | owner-supplied WARC files | Offline replay only, no egress, no fetching from archive sites |
| 11.11 | **Historic server OS** (brief Branch D) | e.g. a period Linux distribution as ISP2's web server | owner media; x86 emulation (QEMU TCG) | Isolated service segment |
| 11.12 | **NOC wallboard** | A big-screen status view: lines, alerts, traffic | 10 | One page on the Phase 10 portal |

**Suggested picks after Phases 5–10:** 11.1, 11.2 and 11.8 add the most realism for the least new software. 11.4 is cheap if E8 passes.

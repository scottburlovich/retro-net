# Phase 3 and Phase 6 report (2026-12-06)

Both tracks ran from `p2-final` under the approved lists (`phase-3-approval.md`, `phase-6-approval.md`). Evidence: `tests/evidence/INDEX.md` (T3-N-20261207, T6-20261207).

## Phase 6: ISP services (complete, server side fully tested)
| Test | Result |
|---|---|
| T6-01 web | passed from the NAS and from Win98 (IE 5 at 10.64.1.10: portal, search, help, ~dialtest, ~retrouser) |
| T6-02..06 FTP, mail, no-relay, news, IRC | passed from the NAS; from Win98 not tested (owner skipped the client checks) |
| T6-07 service egress | passed (16/16 blocked) |
| T6-N isolation after install and rebuild | passed (the b11402 T1-N run) |
| T6-R regression | passed (CHAP, DNS, homepage via R1); NAS page not tested |

Services are WWW+FTP `.80`, MAIL `.25`, NEWS `.119`, IRC `.66` and DNS `.53` on 10.65.0.0/24, built by `isp/gns3/build-isp1.py`. Postfix accepts `retronet.test` only and rejects relaying at RCPT.

## Phase 3: modem authenticity on 86Box b11402 (steps 1–4; step 3 speed deferred)
| Test | Result |
|---|---|
| T1-N on the new build, plus `0000` and `000000000000` | **passed**: every direct dial was sandbox-denied, en0 shows 0 packets to the targets. The zero aliases CONNECT to the new built-in PPP server, but a DUN call to `0000` never completes logon (no IP, no host traffic) |
| T3-01 audio | **partial**: dial tone → DTMF → ringback → handshake in the right order; the V.34/V.90 ranging and echo-canceller training segments don't sound like a real modem (upstream synthesis in `modem_sound.c`) |
| T3-02 CONNECT before PPP | **passed**: guest LCP starts after the handshake; CHAP and IPCP unchanged |
| T3-03 per-machine 33600 | not tested (owner deferred); T1-L03 stays deferred |
| Step 5 V.90 shaping | not started (optional) |

### Findings
- **Error 629 with full handshake sounds.** The new build opens TCP at dial time and sends CONNECT only after dial tone, ringback and handshake: 34 s at a 115200 DTE. pppd's default LCP budget (10 × 3 s) ran out first. Fix: `lcp-max-configure 30` in `isp/ppp/peers/retro-line` (90 s). This is a NAS change not on the Phase 3 list ("no NAS change"); owner approved the deploy.
- **DUN's post-dial terminal never shows CONNECT.** DUN reads CONNECT itself and opens the window afterwards, so the window shows the NAS's PPP frames. T3-02 is judged from NAS timing instead.
- **Launcher deviation:** refuses any `= modem` line other than `net_0N_card`, but not `connection_type`, which the build writes itself and which has no backend with `net_type none`.
- **Built-in PPP server (new in 7.0)** answers the zero aliases with LCP. Isolation rests on the card having no network backend and on the sandbox; T1-N must keep `0000` in its dial list for every new build.

## State
- 86Box v6.0 and `win98-dialup` untouched. b11402 at `~/RetroLab/apps/86Box-b11402`, machine `win98-dialup-p3`.
- NAS deploy backup `20261206T235623Z` (inverse of the LCP change).
- Checkpoint: `p3-p6-final` (both machines stopped) + signed tag, after this report.

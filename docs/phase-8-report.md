# Phase 8 report: rebuild the lab from scratch (2026-12-07)

Ran under `phase-8-approval.md` (owner: "All phases including 11's additional ideas approved"). Evidence: `tests/evidence/INDEX.md` (T8-*).

| Test | Result |
|---|---|
| T8-N / T8-06 automated T1-N | **corrected 2026-12-07**: the first runs dialled without the 20 s dwell (no CHOICE.COM in Win98 SE; found by the owner). Re-run paced to wall clock with a duration guard: see `tests/evidence/INDEX.md` T1N-paced rows |
| T8-01 `--dry-run` | passed: `nas` changed=0, nothing on the VM or host changed; `window-setup` lists actions until the first network task (window closed) |
| T8-02 from-scratch VM | passed: retrolab-rebuild passes E4/T1-N07, T2-01/02, T4-01..04, T6-01..07 |
| T8-03 parity | passed: only noise against the hand-built VM (see `T8-03-20261207/SUMMARY.txt`) |
| T8-04 Win98 from media | passed: zero input, RETRO-DONE at 6.5 min; with first logon and the Monitor wizard scripted, desktop and shutdown at 7.9 min |
| T8-05 DUN provisioning | passed: password saved by script, CHAP ok, 10.64.1.10, no TAPI Location dialog |
| T8-07 idempotence | passed: second `labctl nas` changed=0 |
| T8-08 `subscriber add` | passed: clone at 33600 got 10.64.1.11 while the source held .10 |
| T8-09 `restore` | passed: live copies displaced, nothing deleted, T1-N re-run passed |

## What changed
- `labctl` drives everything: VM build (preseed through direct kernel boot), install window, Ansible plays `nas`/`window`, GNS3 topology, subscribers, checkpoints, tests.
- `infrastructure/vm/deploy-nas.sh` retired after parity (approval item 5). Old inverses: `git show 08190bb:infrastructure/vm/deploy-nas.sh`.
- `tools/win98-build.py`: BIOS boot order, FDISK, FORMAT, unattended setup, RunOnce `SETUP2.BAT` (modem, DUN connectoid, TAPI location), first logon with an empty password, PnP Monitor wizard.
- `tools/win98-dun.py`: saves the PPP password and dials (`--saved` to just dial). `guest.hold()` keeps a guest online in wall-clock time.

## Findings
- **Automated T1-N had no dial dwell.** `DIAL.BAT` waited with CHOICE, which Win98 SE doesn't install, and an unpaced batch runs 2.6× real time. Waits are now PING, the batch is paced to wall clock, and `t1n_auto.py` fails a batch shorter than 264 s. Also: COMMAND.COM applies `<`/`>` even inside `REM`.
- **UTM bookmarks follow a moved bundle.** `labctl restore` now keeps each `.utm` directory in place and swaps its contents (old ones to `displaced/`). Otherwise UTM would quietly boot the displaced copy.
- **A held 86Box `step` can outrun real time** even with ff off. A "45 s" online wait lasted 3 s at the NAS. Wall-clock waits use `guest.hold()`.
- **The VM journal is in local time (UTC−5).** `journalctl --since` takes relative times (`-15min`) in the test scripts.
- **Debian preseed:** no `\n` in `late_command`. Hold the UTM serial pty raw, or its echo types into d-i.
- **DOS:** keep the boot floppy in until setup is graphical (COMMAND.COM reloads from A:). FDISK writes the MBR only after the restart key.
- **Win98:** an empty first-logon password removes the later prompt and creates the PWL that "Save password" needs. The Monitor wizard and TAPI Location dialog come up on first use unless handled.

## State
- Checkpoint `p8-final` (all VMs and machines; tag `p8-final`). Restore test displaced copy: `checkpoints/displaced/20261206T235710`.
- VMs: `retrolab` (hand-built, primary) and `retrolab-rebuild` (parity proof). Both isolated. Not promoted: no gain, and promotion means renaming a UTM VM.
- New machines: `win98-e2e`, `win98-sub3` (plus `-t1n` test clones) in `p8-final`; `win98-e2e2` (wizard re-run) was built after it.
- Free disk: 125 GiB, above the 100 GiB floor.

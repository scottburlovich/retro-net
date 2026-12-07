# Phase 8 approval list: rebuild the whole lab from scratch (draft, 2026-12-06)

Starting point: checkpoint `p4-final`. **Goal:** one command builds the entire lab from the owner's media and `local/secrets`, with no hand steps:
- the NAS VM;
- the GNS3 ISP and its service containers;
- every Win98 subscriber with Dial-Up Networking configured;
- the isolation suite.

The same tooling then adds subscribers, takes checkpoints and restores them. Nothing runs until approved, and every step has an inverse. Evidence for the claims below is in `tests/evidence/DRAFT-P5-11-20261207/`.

## Tool choices
| Need | Choice | Why |
|---|---|---|
| Orchestration (host and VM) | **Ansible**: ansible-core 2.21.6 plus `ansible.posix` 2.2.2, `community.general` 13.5.1 and `community.docker` 5.4.0, all already installed (`tooling-packages.txt`) | Idempotent. `--check --diff` is the `--dry-run` CLAUDE.md asks for. Covers both host-side files and the VM over SSH. Nothing new to install. |
| VM creation | Existing `make-retrolab-utm.py`, generalized to `make-utm.py <name>` (forwards, memory, disk, isolate from a YAML) | UTM 4.5.3 scripting can't add a display or set port forwards (runbook `nas-setup.md`). No Terraform UTM provider turned up in the registry (`tooling-packages.txt`). |
| Terraform / Packer | **Not used** | No UTM provider. GNS3 is already built through its own API (`build-isp1.py`), and Terraform state would only duplicate GNS3's. Packer would need a host QEMU install. Revisit if a UTM provider is verified. |
| Debian install | Preseed through **direct kernel boot**: extract `vmlinuz`/`initrd.gz` from the netinst ISO with `bsdtar`, append `preseed.cfg` to the initrd (`cpio`, `gzip`; both ship with macOS), pass `-kernel/-initrd/-append "auto=true priority=critical"` via UTM's QEMU additional arguments | Avoids remastering the ISO (no xorriso on the host). Experiment E8-1. |
| Win98 install | The owner's DOS 6.22 boot floppy (as today) plus an `MSBATCH.INF` unattended setup, driven by the **86Box automation socket** | The local 86Box source has `--automation unix:path` with `key`, `wait text`, `fdd load/eject`, `screenshot`, `ff` (fast-forward), `serial read` and `quit` (`automation-cmds.txt`). This replaces the hand-driven FDISK/FORMAT/eject steps in `win98-dun-setup.md`. Experiments E8-2..4. |
| Wrapper | `labctl`, a thin Python CLI over `ansible-playbook` and the existing scripts | One entry point, with `--dry-run` on every state change. |

## What gets automated (today's manual step → automated)
1. **Media prep** (host, play `media`): unpack the owner's 7z files; build the DOS 6.22 + OAKCDROM boot floppy with `hdiutil` (as in the runbook, now scripted); render `MSBATCH.INF` from `machines/templates/msbatch.inf.tmpl` with the product key from `local/secrets/win98.env`. The rendered file stays in `~/RetroLab/build/`, never in git.
2. **NAS VM** (play `vm`):
   - `make-utm.py retrolab` with Isolate off. Preseeded Debian, synthetic admin user, SSH key from `local/`, password login off.
   - **Install window** (play `nas-window`): apt packages pinned to `versions.md`; Docker; ubridge 1.3.3 and pppd 2.5.5 built from the verified local copies in `~/RetroLab/downloads/` (signature and SHA-256 checked before copying in); `pipx install gns3-server==2.2.62`; container base images pulled by digest; service images built.
   - **Close the window**: `make-utm.py --update --isolate`, restart, then the automated E4/T1-N06/T1-N07 checks. The run stops unless they pass.
   - **Offline config** (play `nas`): roles `base`, `ppp`, `hunt-group`, `gns3`, `services`, with the same files `deploy-nas.sh` installs today. Ansible's `backup: yes` replaces its backup directory. The ISP1 topology comes from `build-isp1.py`.
3. **Subscribers** (play `subscribers`, from an inventory list `{name, os, baud, user, numbers}`):
   - **Clone tier** (seconds): APFS-clone a golden machine, render `86box.cfg` and the phonebook from templates.
   - **From-media tier**, which builds the golden machine in four stages:
     1. Boot the floppy with `--automation-hold`. `wait text` on FDISK's prompts, then `key` the menu choices. `reset`, then `FORMAT`.
     2. `SETUP C:\MSBATCH.INF` (copied to C: first, so the floppy can be ejected). `fdd eject` as soon as setup reaches its GUI stage. `ff on` during file copy.
     3. A RunOnce batch from MSBATCH installs the Standard 56000 bps V90 modem on COM2 and imports the RetroNet connectoid (`.reg` exported from today's working guest).
     4. The batch writes `RETRO-DONE` to COM1, and `serial read` sees it.
   - **DUN password**: Win98 keeps it in the user's `.pwl`, which can't be pre-seeded. Automation runs `rundll32 rnaui.dll,RnaDial RetroNet`, types the synthetic password, ticks Save password and dials. `wait serial` sees `ATDT5550142`, and the NAS log shows CHAP OK. That's a one-time step per machine.
4. **Isolation suite** (play `isolation`):
   - Launches each subscriber through `run-86box.sh`, with captures started.
   - Uses automation to run `C:\RETRO\T1N.BAT` in the guest. It sends `ATDT<target>` to COM2 for the whole T1-N list, `0000`/`000000000000` included.
   - Checks the sandbox-deny log, en0 and lo0 the same way as `T4-N-20261207`.
   - The owner still reads the result. Automation runs the suite and waives nothing.
5. **Day-2 commands**:
   - `labctl subscriber add <name> --baud 33600 --user dialtest3`
   - `labctl checkpoint <name>` / `labctl restore <name>` (D8 rules: move aside, never delete)
   - `labctl test isolation|t4|all`
   - `labctl status`

## Approval items (each with its inverse)
1. **Rebuild 86Box-local with `-DAUTOMATION=ON`.** Same source `b0d8a70` + `modem_sound.patch`, no new Homebrew packages, into `~/RetroLab/apps/86Box-local-auto/`. Inverse: keep using `86Box-local`, which is saved in `p4-final`.
2. **Sandbox profile and launcher.**
   - The profile allows binding and connecting a Unix socket only at `~/RetroLab/run/<machine>.sock`.
   - The launcher gets `--automation`, which it allows only with the `-auto` app and never with a TCP endpoint.
   - The full T1-N suite re-runs afterwards.
   - Inverse: `git revert`.
3. **Prove the from-scratch build on a second bundle** `~/RetroLab/vms/retrolab-rebuild.utm`.
   - It uses the same forwards, so `retrolab` is stopped during the proof.
   - If it passes, it becomes `retrolab`, and the hand-built bundle moves to `checkpoints/displaced/`.
   - Inverse: move the bundles back.
   - Needs about 10 GiB. The run stops below 100 GiB free (see Storage).
4. **Build a golden Win98 from media** into `~/RetroLab/machines/win98-golden/` (about 1 GiB). Inverse: move to `displaced/`.
5. **Ansible becomes the deploy path.** `deploy-nas.sh` stays until parity is shown (T8-03), then it's retired with `git rm`. Inverse: `git revert`.
6. **Write `local/secrets/win98.env`** (product key; owner supplies it). It's git-ignored, and only `win98.env.example` is committed.

## Experiments
| ID | Question | Decides |
|---|---|---|
| E8-1 | Does UTM 4.5.3 pass `-kernel/-initrd/-append` through QEMU additional arguments and boot the preseeded installer? | The Debian path. Fallback: remaster the ISO with `mkisofs` from cdrtools (installed) |
| E8-2 | Can automation `key` drive DOS 6.22 FDISK/FORMAT, with `wait text` matching its prompts? | The from-media tier. Fallback: owner presses keys for FDISK once per golden build |
| E8-3 | Does Win98 SE setup run unattended from `MSBATCH.INF` on 86Box with the floppy ejected after the first stage? | Same |
| E8-4 | Can a RunOnce `.reg` plus modem INF give a working DUN connectoid, and does the automated password-save dial work? | The DUN path. Fallback: owner sets the password once per golden machine |
| E8-5 | Does a second `labctl up` report 0 changes? | Idempotence |

## Tests
| ID | Test | Pass |
|---|---|---|
| T8-N | T1-N on the `-auto` build, with the automation socket in use | passed (mandatory) |
| T8-01 | `labctl up --dry-run` | Lists every action. File hashes under `~/RetroLab` and the VM's `/etc` are unchanged |
| T8-02 | From-scratch build | E4/T1-N07 pass, then T2-01/02, T4-01..04 and T6-01..07 pass on the rebuilt VM |
| T8-03 | Parity | `vm_net_snapshot.sh` and a `/etc` diff against the hand-built VM show only expected noise (random ports, keys, timestamps) |
| T8-04 | Win98 from media | Desktop reached, `RETRO-DONE` on COM1, zero human input. Wall time recorded |
| T8-05 | DUN provisioning | Automated dial gets CHAP OK and a pool address |
| T8-06 | Automated T1-N | Same deny set as the manual run (`T4-N-20261207`) |
| T8-07 | Idempotence | A second `labctl up` reports 0 changed |
| T8-08 | `labctl subscriber add` | The new machine dials and gets a unique address |
| T8-09 | `labctl restore` | Live copy moved to `displaced/`, nothing deleted, T1-N re-run prompted |

## Storage
135 GiB free today, against a 100 GiB floor. This phase needs about 12 GiB, and the NOC VM (Phase 10) about 12 more. Before step 3, decide which of these to prune; they're listed, not deleted:
- `win98-clean`;
- `p2-installed`;
- `p1-baseline`;
- `p1-final`;
- `win98-modem`.

## Checkpoint
`p8-final` (all machines stopped) + signed tag.

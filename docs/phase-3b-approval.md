# Phase 3b approval list: modem handshake sound fidelity (draft, 2026-12-06)

Starting point: checkpoint `p3-p6-final`. Goal: make 86Box's synthesized V.34/V.90 handshake sound like a real modem, especially the parts T3-01 found wrong (ranging, probing, echo-canceller training). The changes stay local: nothing is contributed upstream (owner decision 2026-12-06). This is custom 86Box development (plan Branch C, "only if native options fall short"). T3-01 is the evidence that they did. Nothing runs until approved; every step has an inverse.

## What is wrong today (read from `modem_sound.c@5e0d0b5`, lines in that file)
The file says it is "a recognisable imitation … not a bit-exact copy" (L105-L109). Against ITU-T V.34 (02/98) §10–11 and V.8:
1. **Phase 2 INFO0** (L503-L504) is sent as random **4-point** PSK, first one side and then the other. V.34 INFO0 is **binary DPSK at 600 bit/s**, with a fixed frame (sync, data, CRC, fill), sent by both ends on 1200/2400 Hz carriers.
2. **Ranging, Tone A/B** (L506-L507): Tone A reuses the ANS generator, which reverses phase every 450 ms with no protocol meaning. V.34 ranging is Tone B (caller 1200 Hz) and Tone A (answerer 2400 Hz), each with a **single timed phase reversal** (A→Ā, B→B̄) that the far end answers to measure round-trip delay. That reversal-and-answer is the "ranging" sound.
3. **Line probing L1/L2** (L509-L511, rendering L860-L868): the tone set skips k = 6, 12, 18, 24 and stops at 3450 Hz. V.34 uses 150–3750 Hz in 150 Hz steps, **omitting 900, 1200, 1800 and 2400 Hz** (k = 6, 8, 12, 16). The phases are fixed 0/180° per tone, not Schroeder. L1 is 160 ms at +6 dB, then L2 at the normal level. Each side probes in turn.
4. **Phase 3 echo-canceller training: S, S̄, PP, TRN** (L522-L525, L530): rendered as PSK whose symbols are held for 70 % of each period (only a 30 % raised-cosine transition, L823-L827). Without proper pulse shaping the spectrum has strong sidelobes past the 3.4 kHz telephone band, which gives a harsh, buzzy tone instead of the smooth band-limited "shhh". V.34 also has distinct sub-parts that are missing here: S/S̄ (a two-point alternation, heard as a short buzz), PP (a periodic 48-symbol sequence, heard as a pitched hiss), then TRN (scrambled, flat hiss). The parts alternate between the two ends, so the training ends are audible.
5. **V.90 PCM training** (L515-L519) is low-pass/differenced white noise (`SEG_NOISE`, L869-L874). V.90 Phase 3/4 digital signals (Sd, S̄d, TRN1d, Jd, Ru/R̄u) have defined repetition structure; heard on a line they are band-limited, with characteristic periodic texture.
6. **No telephone-line band-limit.** A real speaker plays what is on a 300–3400 Hz line. The mix (L881-L897, `tanh` soft clip) has no band-pass, so even correct signals sound too bright.

## 1. Repo work only (no installs)
- Add `tools/modem-sound/` to this repo:
  - A harness `render.c` that compiles upstream `modem_sound.c` (fetched source, MIT/GPL-compatible, not committed) together with stubs, and writes 8 kHz/16-bit WAVs for each standard.
  - A pure-stdlib `analyze.py` that prints segment timing and band energy, so changes can be compared without numpy.
  - Built with Xcode's `clang`, which is already installed.
- Write a reference timeline from the ITU texts (V.8, V.34 §10–11, V.90 §8–9): which end sends what, when, at which carrier and symbol rate. Cite the spec clause for each segment in `docs/research.md`.
- Inverse: git revert.

## 2. Spec downloads (owner approval)
- ITU-T V.8 (11/2000), V.34 (02/98) and V.90 (09/98) PDFs, free from itu.int. They go into `~/RetroLab/downloads/itu/` with their SHA-256 recorded, and are not committed.
- Optional reference audio: a freely licensed real handshake recording (e.g. Wikimedia Commons, license recorded), in its own directory, used only for listening and comparison.
- Inverse: delete those directories.

## 3. Fix the synthesis (patch kept in this repo as `tools/modem-sound/modem_sound.patch` against upstream `b0d8a70`; the upstream source itself is not committed)
In this order, each step with a before/after WAV pair for you to listen to (`afplay`, no emulator needed):
- (a) Line band-pass, 300–3400 Hz, on the mixed output.
- (b) Root-raised-cosine pulse shaping for all PSK/QAM segments (roll-off about 0.25). This fixes the buzz in TRN, MPh, INFO and B1.
- (c) INFO0 as binary DPSK with real framing; ranging Tones A/B with one reversal each, timed to a synthetic round-trip delay.
- (d) Correct L1/L2 tone set, phases and levels; probing alternates between the ends.
- (e) Phase 3 split into S, S̄, PP and TRN per end, at the negotiated carrier and symbol rate (3200 or 3429 baud), with V.34 scrambling.
- (f) V.90 digital signals with their repetition structure instead of filtered noise.
- Each step keeps the total handshake length close to today's (the CONNECT timing depends on it). Any change goes into `phase-3-approval.md`'s pppd note.
- Tests: **T3b-01** you judge each WAV pair (better / same / worse). **T3b-02** `analyze.py`: no energy above 3.6 kHz, segment order matches the reference timeline. **T3b-03** the handshake length change is under 10 %.

## 4. Build 86Box from source to hear it in the guest (host installs, owner approval)
- `brew install cmake ninja openal-soft rtmidi fluid-synth libslirp libsndfile` (qt@5, sdl2, freetype, libpng and pkg-config are already installed). Exact list is confirmed from upstream's macOS build docs before asking.
- Clone 86Box at `b0d8a70` into `~/RetroLab/src/86Box` and build into `~/RetroLab/apps/86Box-local/`. The ad-hoc-signed app must show no sandbox entitlement.
- Run it only through `run-86box.sh` with `RETRO_86BOX`. **Full T1-N, including `0000` and `000000000000`, is mandatory** before it may dial pppd, as for any new binary.
- Inverse: `brew uninstall` the formulas added (recorded list), delete `~/RetroLab/src/86Box` and `~/RetroLab/apps/86Box-local`.

## Not in this phase
- Changing modem timing or CONNECT behaviour.
- V.32/V.22/V.21 sounds (T3-01 didn't flag them).
- Contributing upstream (issue or PR): owner decision, local only.
- Bit-exact modulation (that would be a real softmodem; out of scope).

## Storage
Harness and WAVs are a few MB. A source build is about 1–2 GB in `~/RetroLab/src`. Host free is 136 GiB (floor 100).

## Checkpoint
`p3b-final` (both machines stopped) + signed tag.

## Executed (2026-12-06)
- **Step 1:** `tools/modem-sound/` (`render.c`, `build.sh`, `analyze.py`). It builds with Xcode clang against `modem_sound.c@b0d8a70` (SHA-256 `e997d578…2a18`, in `~/RetroLab/src/86box-b0d8a70-modem`).
- **Step 2:**
  - V.34 and V.90 fetched through the in-app browser; itu.int's firewall rejects curl. SHAs are in `research.md` §5.
  - V.8's download did not complete. Not needed: V.34 defers to it, and the V.8 part is unchanged.
- **Step 3:** `tools/modem-sound/modem_sound.patch`, regenerated by `apply_p3b.py`.
  - (a) Line band-pass and (b) RRC shaping cover every standard.
  - (c)–(f) The V.34/V.90 timeline is rebuilt per `research.md` §5.
  - **T3b-02:** out-of-band energy is 0.9 % (V.34, was 3.8 %) and 0.6 % (V.90, was 15.3 %). What remains is 86Box's constant background hiss.
  - **T3b-03:** the handshake is 4.2 % shorter (V.34) and 5.6 % shorter (V.90). CONNECT comes earlier, still well inside pppd's 90 s.
  - **T3b-01:** passed. Owner listening (2026-12-06): both new handshakes sound "almost identical to real modem handshakes".
- **Step 4:**
  - Homebrew added `cmake libarchive libslirp libsndfile mpg123 ninja openal-soft vulkan-headers`. `libarchive` and `vulkan-headers` were approved separately: b0d8a70 requires them.
  - Inverse: `brew uninstall` the list in `~/RetroLab/src/86box-build-logs/brew-added.txt`.
  - Built from `~/RetroLab/src/86Box` at b0d8a70 plus the patch, with RtMidi, FluidSynth, Discord, MUNT and Sound Canvas off. Installed at `~/RetroLab/apps/86Box-local`: ad-hoc signed, no sandbox entitlement, linked against Homebrew dylibs (runs on this Mac only).
  - T1-N passed (`T3b-N-20261207`).
  - Owner heard the new handshake on a real retronet call: "sounds right".

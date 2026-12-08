# modem-busy (Phase 7)
`busy.patch`: 86Box b0d8a70 reports `BUSY` when the far end hangs up before CONNECT (D15, E7-1).
Apply on top of `tools/modem-sound/` in the pinned tree, then rebuild the `AUTOMATION=ON` build:
`git -C ~/RetroLab/src/86Box apply ~/development/retro-net/tools/modem-busy/busy.patch && ninja -C ~/RetroLab/src/86Box/build`
and copy `build/src/86Box.app` into `~/RetroLab/apps/86Box-local-auto/`. Inverse: `git apply -R`, or the kept app `86Box-local-auto-p10`.

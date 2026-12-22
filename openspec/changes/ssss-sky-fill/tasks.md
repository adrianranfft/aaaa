## 1. Sky mask

- [ ] 1.1 `ssss/sky_fill.py`: `sky_mask(data)` (coarse star-density mask from `imgops.sky_mask_auto`, refinement at the silhouette by background brightness, 3-sigma fallback) (D1)
- [ ] 1.2 Reference mask: manual `meteors/sky/sky_mask.png` first (size check), else automatic, written to `sky_mask_auto.png`; PNG read/write top row first
- [ ] 1.3 Tests: synthetic silhouette against brighter star sky (edge within a few px), no contrast keeps the coarse border, manual PNG wins, wrong size ignored

## 2. Foreground modes

- [ ] 2.1 `build_sky_master(..., foreground="keep", sky=None)`: `clip` multiplies the trail layer by the soft reference mask and logs cut trails (D2)
- [ ] 2.2 Tests: `keep` writes identical data as before; `clip` removes a trail over the foreground and keeps its sky part

## 3. Sky fill

- [ ] 3.1 Fill frame choice from the plan (WCS, not the reference, not clouded, solved first, ends of the night first, then evenly) (D3)
- [ ] 3.2 Mapping on a coarse grid, target pixels only (foreground plus seam band), validity with the frame's own mask and the horizon margin, weights from the distance transform
- [ ] 3.3 Brightness plane per channel from block medians where reference sky and fill overlap; median offset fallback
- [ ] 3.4 Compositing: weighted blend of fill frames, seam band, coverage mask; trails only where the result has sky; log of empty share and trails outside the coverage
- [ ] 3.5 `SkySolver`: load one fill frame at a time through Siril (`convert`), delete after use
- [ ] 3.6 Tests (synthetic, no Siril): a rotated sky fills the foreground of the reference at the right place; brightness offset is matched; region never above the margin stays empty; no fill frames falls back to `clip`

## 4. Output

- [ ] 4.1 `imgops.write_tiff(..., alpha=None)`: RGBA 16 bit / float; mask PNG `<stem>_himmelsmaske.png`; FITS keys `SKYFILL`, `SKYMASK`, HISTORY (D4)
- [ ] 4.2 Tests: TIF alpha equals the coverage mask; FIT header keys

## 5. UI and project

- [ ] 5.1 Step 4: KeyCombo "Vordergrund" (`keep` / `clip` / `fill`), fields "Füllbilder" and "Horizontabstand (°)" enabled only for `fill`; tooltips; German texts with English in `i18n.py`; help text
- [ ] 5.2 `ssss/project.py`: `master.foreground`, `master.fill_frames`, `master.horizon_deg` with fallbacks; tests
- [ ] 5.3 Smoke test of the window without Siril (mode stored and restored, English label maps to key)

## 6. Check

- [ ] 6.1 Run all tests in `tests/`; `openspec validate ssss-sky-fill`
- [ ] 6.2 Real data (user, in Siril): 2026-12-14 Z7II with `clip` (DSC_4757, 4761, 4804, 4960, 5136 disappear behind the hill) and with `fill` (hill region filled, seams and brightness checked)

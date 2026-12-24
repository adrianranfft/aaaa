## 1. Clean meteor layer

- [x] 1.1 Create `ssss/meteor_layer.py` with the robust background plane per channel (exclusion zone around the trail, 3 σ clipping, one iteration) and the noise estimate (MAD)
- [x] 1.2 Add the profile gate: median cross profile per 8 px section, visible half width and strength, smooth gate in distance and strength
- [x] 1.3 Add the geometric envelope (distance to the trail segment with round caps, raised cosine from `r_in` to `r_out`, exactly 0 beyond)
- [x] 1.4 Add `clean_layer(crop, trail)`: `max(v − plane, 0) · gate · envelope`, gate and envelope shared by all channels
- [x] 1.5 Add `stretch_asinh(data, k)` (99.5th percentile of non-zero luminance, `asinh(k·x/s)/asinh(k)`, clip to 1, f(0) = 0)
- [x] 1.6 Write `tests/test_meteor_layer.py` with synthetic trails: exact 0 outside, no noise band and no edge (mean ≤ 0.2 σ, outer 2 px ≤ 0.5 σ), offset and gradient removed, flux within 10 % and peak within 5 %, point residue below 10 %; stretched layer keeps exact 0 and a continuous edge

## 2. Registered master

- [x] 2.1 Give `build_sky_master` the `content` parameter; build the meteor accumulator from the clean layers in the same trail loop; skip the composite for `meteors`
- [x] 2.2 Apply the foreground factor (`clip` soft mask, `fill` coverage) to the meteor accumulator
- [x] 2.3 Write the meteor-only FIT `<stem>_meteors.fit` with `master_header` plus `LAYER = 'meteors'` and the HISTORY line; log file name and trail count
- [x] 2.4 Pass `content` through `sky_master`; return the written files so the caller knows both paths
- [x] 2.5 Tests: `composite` output unchanged, `both` writes both files with the same WCS, black stays exactly 0 after warping and combining, `clip` hides the foreground part

## 3. SSSS interface and project

- [x] 3.1 Add the content `KeyCombo` in step 4 (keys `composite` / `meteors` / `both`), disabled for the unregistered master, with tooltip
- [x] 3.2 Include the meteor-only files in `_master_files`, the overwrite check and `_finish_master` (TIF without alpha, chosen depth)
- [x] 3.3 Add the TIF stretch `KeyCombo` (keys `linear` / `asinh`), enabled only for `meteors`/`both` with a TIF format; apply `stretch_asinh` to the meteor-only TIF only and log it
- [x] 3.4 Radiant check and FFFF facet split use the composite when written, else the meteor-only file
- [x] 3.5 Store `master.content` and `master.stretch` in the project; validate them in `project.master_settings` (defaults `composite`, `linear`); tests for older project and round trip
- [x] 3.6 Add German labels, tooltip and log texts with English translations to `aaaa_common/i18n.py`

## 4. Wrap-up

- [x] 4.1 Run the full test suite in `tests/`
- [x] 4.2 Add the content setting to the SSSS section of `README.md` (mark the meteor-only output as untested with real data)

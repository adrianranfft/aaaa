## 1. Measurement

- [x] 1.1 `ssss/clear_sky.py`: tile grid, background roughness, point-source check, share and tile mask (D1); pure numpy, no Siril
- [x] 1.2 Tests: synthetic clear frame > 90 %, clouded frame with noise < 20 %, half clouded about 50 %, image circle respected
- [x] 1.3 Thresholds from labelled tiles of `DSC_1600`, `DSC_2700` (2026-12-13) and one clear frame of 2026-12-14; record them in design.md (D2)

## 2. Detection run

- [x] 2.1 Measure in the detection batch on data already loaded; store `clear` and `clear_tiles` in `state.json` (D3)
- [ ] 2.2 Test: trails and classes identical with and without the measurement; benchmark time increase under 5 %

## 3. Solve plan

- [x] 3.1 `Plan`: skip frames below 30 % clear, order tries by share, log "N Bilder bewölkt – nicht gelöst" (D4)
- [x] 3.2 Tests: clouded position hands only clear frames to the solver; run without shares unchanged
- [x] 3.3 `replan` shows the clouded count

## 4. Review

- [x] 4.1 Column "Klarer Himmel" and filter "mindestens N %" in the review tabs; CSV column; German and English texts
- [x] 4.2 Test: filter shows and hides, no reclassification

## 5. Check

- [x] 5.1 Run all tests
- [ ] 5.2 Real data: 2026-12-13 Z7II detection again (user, in SSSS), then the share for both positions and the number of Siril calls saved; 2026-12-14 shares stay high
- [x] 5.3 `openspec validate ssss-clear-sky`

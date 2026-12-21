Collecting change for all real-data checks (see proposal). "from X n.m" names the change a task was moved from.

## 1. Test data

- [ ] 1.1 Collect NEFs of a Viltrox 16 mm panel, zenith images for profile, flats/darks/bias
- [x] 1.2 Collect Geminid series for SSSS – available in `f:\Fotos\AstroProjects\2026-12 Geminids\skyframes\`: 2026-12-13 Z 5II and Z 7II, 2026-12-14 Z 5II and Z 7II, 2026-12-15 Z 7II, each with a folder of meteor frames picked by the user

## 2. PPPP: registration with distortion

- [ ] 2.1 `register -disto=file` with the self-generated `.wcs`
- [ ] 2.2 Best-image reference (`-2pass` + `seqapplyreg`) with `-disto`
- [ ] 2.3 Drizzle with `-disto`
- [ ] 2.4 `-disto` on export and foreground extrapolation
- [ ] 2.5 Extreme wide angle (Laowa 10 mm): SIP order and edge accuracy
- [ ] 2.6 Implement Python undistortion fallback if 2.1 fails

## 3. PPPP: stacking and later steps

- [ ] 3.1 Background: `set_bgsamples` orientation, `subsky -existing` (also from `wfpppp-background-color` 3.1)
- [ ] 3.2 SPCC names (Z5 astromod, CLS-CCD) and local Gaia catalog (also from `wfpppp-background-color` 3.2)
- [ ] 3.3 StarNet output file names (also from `wfpppp-export-hugin` 3.1)
- [ ] 3.4 `setref` counting, paths with spaces, Astrometry.net index files
- [ ] 3.5 Stack solve: decide SIP order (PPPP uses 2, the OSC script 3) from real star counts and residuals
- [ ] 3.6 Stack solve orientation: decide whether `mirrorx -bottomup` (OSC script) is needed in PPPP; check against the Hugin control points
- [ ] 3.7 Real run of a Viltrox 16 mm panel through steps 100–500 (from `wfpppp-stacking` 2.1; needs `headless-siril-runner` or a running Siril)
- [ ] 3.8 Check the disk-use estimate against real data (from `wfpppp-stacking` 2.2)
- [ ] 3.9 Open a real generated `.pto` in Hugin and render a test panorama (from `wfpppp-export-hugin` 3.2)
- [ ] 3.10 Run the auto-import on a real night folder and tune the time-gap thresholds (from `wfpppp-panel-setup` 3.2)

## 4. DDDD: lens profiles

- [ ] 4.1 Measure a real profile (Viltrox 16 mm, zenith images) and check residual/coverage (from `wfpppp-lensprofiles` 4.1)
- [ ] 4.2 Verify profile transfer to another machine (copy `profiles` folder) (from `wfpppp-lensprofiles` 4.2)

## 5. Siril integration and deployment

- [ ] 5.1 Check how Siril shows the long launcher file names in its script menu (was 3.8; also decision #14, from `resolve-open-questions` 3.3)
- [ ] 5.2 Check whether Siril lists the module files in the subfolders (`aaaa_common/`, `pppp/`, ...) as scripts in its menu; if yes, find a way to hide them (was 3.8a)
- [ ] 5.3 Deploy: the Siril script folder `Siril_Scripts` still holds the old files (`PanelStack.py`, `panelstack/`, `StarBeautifier.py`, `Objektivprofile.py`, `wcs2pto.py`, `OSC_*.ssf`, `tests/`); remove them when the new structure is copied there, otherwise the menu shows duplicates (was 3.8b)
- [ ] 5.4 Start each of the four tools once inside a running Siril (dry-run tests passed with Siril's own Python 3.12 and sirilpy 1.0.10; TTTT stops at the Siril connection when Siril is not running) (was 3.8c)

## 6. SSSS: meteor detection

- [ ] 6.1 Run on the real Geminid series and tune thresholds against the user's meteor folders with `python -m ssss.benchmark` (change `ssss-detection-benchmark`; tuning: 2026-12-14 Z 7II, 2026-12-13 Z 7II; control: 2026-12-15 Z 7II, 2026-12-14 Z 5II): hit rate (meteors found) and precision (share of real meteors in class "meteor") per night and camera (from `meteors-tool` 3.2)
- [ ] 6.2 Measure memory and runtime at 2000–3000 frames (from `meteors-tool` 3.3; was 3.5 here)
- [ ] 6.3 Reference choice on the Z 7II night 2026-12-13 (1795 frames) and first batches register (from `ssss-raw-batch-detection` 7.5)
- [ ] 6.4 Run of the whole Z 7II night 2026-12-13 without registration: batches, trails, meteor frames folder (from `ssss-raw-batch-detection` 8.5)
- [ ] 6.5 Timing on one block of the Z 7II night: time per frame with 1 worker vs. auto, split into conversion / median / detection; report measured values only (from `ssss-parallel-detection` 4.3)
- [ ] 6.6 False-positive rules of `ssss-false-positive-filters` on full nights beyond the 2026-12-13 crops (after its tasks 4.1–4.3 are done)

## 6a. WWWW: wide-field stacking (change `wwww-widefield-stacking`)

- [ ] 6a.1 One WWWW run per calibration variant (lights only; darks+biases+flats; biases+flats; darks only) on real data; result and log written, originals unchanged
- [ ] 6a.2 Design D5: does `register -disto=file` undistort the frames? Compare catalogue star positions over the whole stack field with the copied WCS without SIP, with SIP, and against a fresh solve of the stack; check that CRPIX/pixel grid of the reference is unchanged. Set the default of „SIP übernehmen“ from the result
- [ ] 6a.3 Distortion source „Objektivprofil (DDDD)“ with a Viltrox 16 mm profile; and a failed reference solve (e.g. cloudy frame as reference) still gives a stack without WCS
- [ ] 6a.4 `LIVETIME` in Siril's stack header holds the total exposure (result name `result_<s>s.fit`)
- [ ] 6a.5 Whether Siril's `pyscript` finds `scripts/copy_ref_wcs.py` from `scripts/OSC_Preprocessing_WithoutDBF_RefWCS.ssf`

## 7. Recording

- [ ] 7.1 Record all PPPP/Siril outcomes in `specs/WFPPPP-Anforderungen.md` section 8 (was 3.9)
- [ ] 7.2 Record each SSSS/DDDD outcome with date, data set and measured values next to its task here

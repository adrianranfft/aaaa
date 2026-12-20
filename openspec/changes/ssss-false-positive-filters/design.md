## Context

SSSS detects candidates in difference images (frame − median reference) and classifies them in `classify()` after all frames (RAW batch: after all batches, `finish()` in `raw_batch.py`). Classification never removes trails; it sets the class and the default selection (only "meteor" is selected).

The first long run (Geminids 2026-12-13, Z7II, `…/meteors/work/`) has 1386 candidates, each with a stored difference crop (`work/crops/crop_fNNNNN_JJJ.fit`, RGB float, trail centred) and its geometry in `work/state.json`. All batches are registered on ONE common reference frame (or all stay in camera geometry when unregistered), so pixel positions are comparable across batches.

Measurements on a few crops:

| crop | what | neg/pos flux | red share |
|---|---|---|---|
| f00000_006, f00000_000 | horizon edge | 0.28, 0.10 | 0.32 |
| f00000_009 | aircraft (red light + strobes) | 0.00 | 0.70 |
| f00001_004 | Pleiades residue (peak 871 σ) | 0.00 | 0.25 |
| f00000_003, f00002_001 | other trails | 0.00 | 0.57, 0.26 |

558 of 1386 candidates fall into ten 200 × 200 px cells.

## Goals / Non-Goals

**Goals:**
- Reduce false positives in the default selection without losing real meteors (recall-first stays).
- Choose thresholds from the existing crops of the 2026-12-13 run **before** wiring them into the classification.
- Keep every new measure stored with the trail so the review can show why a class was given.

**Non-Goals:**
- Using the edge measure (`neg_ratio`) for classification – it is only measured and shown in this change.
- Claiming the thresholds are valid for other cameras, lenses or nights.

## Decisions

### D1: Validate on the stored crops first (offline evaluation)
A module `ssss/fp_eval.py` (`python -m ssss.fp_eval <work dir>`) reads `state.json` and `crops/`, computes all new measures with the **same functions** that detection will use, runs the new class rules and writes into `<work dir>/fp_eval/`:
- `fp_eval.csv`: one row per trail with all measures, old class and new class/reason;
- contact sheets (PNG, stretched crops with ID and values) per outcome: static artefact, star residue, aircraft (neighbour / strobes / red), unchanged, and a sheet of the trails with the highest `neg_ratio`;
- a summary in the log: count per new class.

The user looks through the sheets and names wrong decisions; thresholds are adjusted until the sheets look right. Only then are the rules switched on in `classify()`.
*Alternative:* rerun detection on the RAWs – hours per run and needs Siril; the crops plus geometry contain everything except the reference image.

What the crops cannot provide: the reference image, so `star_share` is not available offline. The evaluation reports it as missing; the Pleiades case is expected to be caught by the static test (same position in many frames). `star_share` is checked on synthetic tests and later on a real run.

### D2: Measures live in `Trail.extra`
`neg_ratio`, `red_share`, `fill`, `peaks`, `star_share` and `static_frames` go into `Trail.extra` (already serialised in the state and CSV). Old states without them load unchanged; missing values show as empty.
*Alternative:* new dataclass fields – would need a state migration.

### D3: Static-position test – same place, not moved on
A fixed structure (star residue, horizon edge, hot spot) shows up again at the same place, often already in the adjacent frame; a moving object (satellite, aircraft) shows up again *further along its line*. So the test counts all other frames (adjacent included) with a trail at the same place: perpendicular distance of the other centre from this line ≤ 30 px **and** along-line offset ≤ ½ · max(L₁, L₂), or centres within 30 px. ≥ 2 frames → "artefakt" ("gleiche Stelle in N Bildern"). A grid (cell 100 px, indexed by the trail's sampled points) finds candidates, so 10⁴ trails stay fast. Checked first in `classify()`.

First look at the 2026-12-13 run (1716 candidates, simpler 50 px segment criterion): 1036 have a trail at the same place in an adjacent frame, 1356 in ≥ 3 non-adjacent frames, 1478 in either. That is far more than expected and must be checked on the contact sheets (D1) for lost meteors before the rule is switched on.
*Alternative:* only non-adjacent frames (first draft) – misses star residues that appear in consecutive frames only, and needs ≥ 3 frames.

### D4: Neighbour along the extended line
Replace the fixed 25 px perpendicular tolerance for adjacent frames with max(25, 0.05 · d) (d = along-line distance of the centres), angle tolerance 4°. 0.05 ≈ tan 3°, which covers the measured case (~100 px off at ~2000 px). The existing gap-series rule (frame ± 2) stays unchanged.

### D5: Strobe peaks
On `trail_profile()` (already computed for `is_periodic`): local maxima above median + 3·MAD of the profile, minimum distance 5 px; ≥ 3 peaks with spacing CV < 0.3 → strobes. Kept in addition to `is_periodic`.

### D6: Red share relative to the run
`red_share` = R / (R+G+B) of the positive flux inside the trail mask of the crop. White balance of the debayered RAWs is not calibrated, so the reference is the **median red share of the run**; red = median + 0.25. Red alone only adds a note, because some meteors have red phases; red plus neighbour or strobes → "flugzeug".

### D7: Star mask by brightness and star-residue test
`star_mask_from`: label the stars above the level, dilate each by r = clamp(3 + 2·log2(peak/level), 3, 15) px (implemented as a few dilation passes per brightness bin). This halo is used only for `star_share`; the detection keeps the fixed 3 px mask (`star_core_mask`). Masking the detection with the halo cut meteors apart: in the synthetic star-field test the halo covered 16 % of the frame and 48 % of a 70 px meteor, which was found as a 31 px piece. Residues around bright stars that the small mask lets through are caught by the star-residue rule and by `static_frames` instead. `star_share` = share of trail pixels within the mask dilated by a further 2·FWHM; `fill` = share of profile samples above 2·noise. Both conditions (star_share ≥ 0.5 and fill < 0.5) are needed, so a meteor crossing a dense field survives.

### D8: Edge measure
`neg_ratio` = Σ negative flux / Σ positive flux of the smoothed difference in a band of ±(3·width) around the trail axis, values beyond ±3σ only. Computed in `detect_one` (on `diff`) and in `fp_eval` (on the crop).

### D9: Class order in `classify()`
static → star residue → aircraft (segments, periodic, strobes, red + neighbour) → satellite → meteor/uncertain; radiant assignment only for "meteor"/"unsicher" (unchanged), so "artefakt" is never overridden.

### D10: Thresholds after the first scoring (task 2.4)
Scored against the user's verdicts in the 2026-12-13 project (65 confirmed meteors, 993 trails deselected in the candidates tab): `static_min` = 2 loses 3 meteors (each with exactly 2 frames), 3 loses none and still catches 732 false hits → `static_min` = 3. Strobes alone lose 1 meteor for 4 extra catches → note only ("Blinklicht?"); red + strobes stays "flugzeug".

### D11: Line sharpness
In the difference crop: core = median of the smoothed luminance within max(1, width/2) of the axis, side = median in the band 2·w + 3 … 4·w + 8 px (only where the projection falls inside the segment). `line_contrast` = (core − side) / core, `bg_sigma` = side / noise. A meteor has side ≈ 0 → contrast ≈ 1; a cloud band has side ≈ core → contrast ≈ 0. Threshold from the scoring.

### D12: Brightened frame
In `detect_one`: `frame_level` = median of the difference over the valid pixels (every 4th row/column) / noise, stored on every trail of the frame. Offline (`fp_eval`) a proxy: median over the frame's crops of the crop's background level. Frame rule: `frame_level` ≥ threshold → "meteor" becomes "unsicher". Weaker than "artefakt" on purpose: a meteor can happen during a torch flash.

### D13: Double line
Pure geometry over the trails of one frame: angle ≤ 3°, centre distance perpendicular to the line ≤ max(20, 4·width), along-line offset ≤ ½·max(L). Both trails → "flugzeug" ("Doppellinie"). Runs in `classify()`, offline identical.

### D14: Sky mask in RAW-batch mode
Per batch, after the median: `imgops.sky_mask_auto` on the luminance of the batch's middle frame, downscaled 4× (block mean) for speed; mask grid scaled back. `ground_share` per trail = share of 20 samples along the axis outside the sky. Computed in the main process from the trail geometry after `detect_files`, so `detect_one` and the parallel path stay unchanged. Sky < 20 % of the frame → mask ignored (cloudy batch). Only classifies ("artefakt", "Vordergrund"), never masks pixels. Offline check on the stored full-frame previews (`work/previews/prev_fNNNNN.png`, 1/5 scale, one preview per 40-frame block).

### D15: Results of the second scoring (task 2b.5)
Scored against the same verdicts (65 confirmed, 993 rejected) with `static_min` = 3:
- Line sharpness: confirmed meteors have `line_contrast` ≥ 0.64 (5 % quantile 0.92). `contrast_min` = 0.5 → 0 meteors lost, 71 extra false hits caught; 0.7 would already lose one.
- Brightened frame: the detection-time `frame_level` is defined like the offline proxy (median over the frame's crops of `background_level`), so the threshold carries over. Meteors reach at most 1.06; `frame_level_max` = 2.0 → 0 lost, a few extra catches.
- Double line: 0 lost, 5 caught (2 not caught by an earlier rule).
- Overall: all 65 confirmed meteors stay "meteor"; 185 of 993 rejected trails stay "meteor" (−81 %).
- **Sky mask (D14) rejected in this form**: on the previews (1/5 scale) the star density near the horizon, under haze and towards the fisheye edge is too low; per batch, almost whole hazy frames become "foreground"; a night-wide union mask still marks low sky as foreground and would lose 22–25 of 65 confirmed meteors. The functions stay (`sky_mask`, `ground_share`, `fp_eval --sky`), the rule is NOT wired into `classify()`. Alternative to decide with the user: a horizon mask drawn once per project.

## Risks / Trade-offs

- [Thresholds from one night and a few crops] → D1 evaluation with contact sheets before switching on; values are parameters in `Params`, not hard-coded.
- [Static test hides a meteor that happens to cross a busy spot] → needs ≥ 3 non-adjacent frames within 50 px; the trail stays in the list, deselected, with the reason.
- [Red share depends on white balance] → relative to the run median; red alone never changes the class.
- [Star-residue test not checked offline (no reference in crops)] → synthetic tests; real check on the next run; listed as not validated.
- [Sharpness threshold removes a faint, broad meteor] → threshold from the scoring with 0 lost confirmed meteors; trail stays in the list.
- [Star-density sky mask fails under haze or moonlight] → ignored below 20 % sky; offline check on previews.
- [Wider star mask hides a faint meteor next to a bright star] → the wide halo is not applied to the detection, only to `star_share`; a meteor with fill ≥ 0.5 keeps its class.
- [More star residues reach the classification with the small detection mask] → star-residue rule (star_share ≥ 0.5 and fill < 0.5) and `static_frames`; not yet verified on real data.

## Open Questions

- Should static artefacts also suppress the writing of crops/previews in later runs (disk space)? Not in this change.
- Threshold for `neg_ratio` – decided in a later change after looking at the `fp_eval` sheets.

## Context

RAW batch detection compares each frame with the median of its unregistered neighbours. The sky turns by roughly 5 arcmin per frame (≈ 20 s apart), so bright stars sit a little off their median position. Dense bright groups (Pleiades, Orion's belt) leave short line-shaped residues. In the user's review of 2026-12-14 Z 7II (`130NZ7_2`), these residues make up a large share of the rejected candidates.

Existing rules and why they miss these residues:
- **Star-residue test** (`star_share` ≥ 0.5 and `fill` < 0.5, change `ssss-false-positive-filters`): needs a reference with fixed stars. In the RAW path `has_stars` is False, so `star_share` is never computed and the rule never applies.
- **"Same place"** (`static_frames`, radius 30 px, ≥ 3 other frames, whole night): looks for a fixed image position. The residues drift with the sky and only appear in some frames.

Measurement before this change (centre distance < 60 px, ±30 frames, read-only on the projects of 2026-12-21):

| Set | other frames | confirmed | rejected | open |
|---|---|---|---|---|
| 13.12. Z 7II | ≥ 2 | 1 / 65 | 73 / 197 | 0 / 4 |
| 13.12. Z 7II | ≥ 3 | 1 / 65 | 49 / 197 | 0 / 4 |
| 14.12. Z 7II | ≥ 2 | 1 / 125 | 147 / 326 | 52 / 235 |
| 14.12. Z 7II | ≥ 3 | 1 / 125 | 106 / 326 | 36 / 235 |

Lost meteors in both variants: `DSC_2531` #2014 (13.12., 30 px, 4 frames) and `DSC_4402` #4514 (14.12., 30 px, 4 frames).

Length is a second strong signal: 258 of 326 rejected are shorter than 30 px, but only 6 of 125 confirmed meteors. Short meteors exist, so length alone is no rule.

## Goals / Non-Goals

**Goals:**
- Classify star residues that move with the sky as artefacts, without losing confirmed meteors.
- Measure rule changes on stored runs without a new detection (what-if).

**Non-Goals:**
- Computing `star_share` in the RAW path (would need star positions per frame).
- Fixing the "same place" rule for long trails, and the missed trail in DSC_3163. These are separate changes.
- Re-classifying a stored project in the app or writing the result into the project.

## Decisions

**D1 – Count by centre distance within a frame window.** For each trail, count the other frames within ±`drift_window` frames that hold a trail of any class whose centre lies within `drift_radius` px. This is a function `drift_frames(trails, radius, window)` in `fp_filters.py`, next to `static_frames`, using a grid lookup. Rejected alternative: follow the expected sky drift from the WCS. Plate solutions are not available for every frame, and the measurement shows that a fixed radius already separates well.

**D2 – Frame index, not time.** The window counts frame numbers. Frames of a run are evenly spaced, and the project stores frame numbers for every trail. A gap in the series only makes the window shorter in time, which is safe: fewer counts, never more.

**D3 – Length limit.** The rule only applies to trails up to `drift_max_len` px. Long meteors can cross a spot with residues by chance; residues are short. The start value is 60 px, to be tuned (D5).

**D4 – Position in the rule order.** The rule comes right after "same place" and before "unsharp", the star-residue test, aircraft and satellite rules. Its note "Sternreste – wandert mit dem Himmel" tells the review why. Trails counted as drifting residues still count as neighbours for the satellite rule, just like other trails. Excluding them is not needed, because neighbours must continue along the line.

**D5 – Tuning.** Start values: radius 60 px, window 30 frames, minimum 2 frames, max length 60 px (final values and the added brightness threshold: D7 below). Tuning uses only the tuning sets with `whatif`. Primary goal: 0 lost confirmed meteors. Secondary goal: as many rejected candidates removed as possible. If no setting gets 0 lost, the lost meteors are listed here with their reasons and the user decides. Results go into the section "Chosen values" below.

**D6 – What-if in memory.** `whatif` loads the project with `benchmark.load_project`, deep-copies the trails, calls `meteors.classify` with the stored shape and parameters, and computes `figures`. The review stored in the project is taken into an in-memory copy of the reference first (`collect` on the copy), so the figures show the latest review even before the next `score`. The copy is never saved. Three columns are shown: stored run, re-classified with the drifting rule off, re-classified with it. The middle column separates the effect of the new rule from other rule changes since the run. The "moved out" counts include only trails that are meteors both in the stored run and without the rule, but not with it. The CLI takes `--radius`, `--window`, `--min` and `--max-len` for tuning. The image shape comes from the run's `work/state.json` (`shape`, stored by the RAW batch, e.g. `[5520, 8288]`), the parameters come from the project's `params`. Without a shape, `whatif` stops with a message, because the edge test of the classification needs it.

## Risks / Trade-offs

- [A meteor appears where another trail was minutes before] → length limit (D3) and minimum count of 2 frames. Measured loss so far: 1 meteor per night, which is the tuning target.
- [The rule hides real residue problems of the detection] → the note names the rule, and the class stays visible in its own tab "Artefakt".
- [Review in progress changes the figures] → the tuning figures are tied to the review state at the time they were measured. Re-running `whatif` after more review is cheap.
- [Classification code changed since the stored run] → `whatif` shows the stored and the re-classified figures side by side. A difference not caused by the new rule appears in both columns when the rule is switched off (`drift_min` = 0).

## Chosen values

Measured on 2026-12-21 with `whatif` (re-classification without the confirmation mark, verdicts from the review state of that day: 14.12. completely reviewed, 13.12. 4 open).

**Start values (60 px, ±30, ≥ 2, ≤ 60 px):** 14.12.: 198 of 498 rejected removed, **1 confirmed lost** (`DSC_4402` #4514, 30.1 px, peak 11.6). 13.12.: 70 of 197 removed, **1 lost** (`DSC_2531` #2014, 30.1 px, peak 16.1).

**Grid** over radius 40/50/60/80, window 10/20/30/60, minimum 2/3/4, max length 30/40/60/100. Without a further criterion, 0 lost needs max length 30 px. That limit sits exactly at the length of both lost meteors and halves the result on 13.12. (37 instead of 70).

**What separates them:** the removed residues are bright (median peak 312 on 14.12., 397 on 13.12.; they come from bright stars), the two lost meteors are faint (peak 12 and 16). Peaks of short confirmed meteors (≤ 60 px): mostly 7–30, a few up to 175. Fill factor also differs (residues 0.67–0.72, meteors ≥ 0.9) but was not needed.

**D7 – brightness threshold `drift_min_peak`.** The rule also needs `t.peak` ≥ 30. `peak` is the maximum of the difference image scaled by the image noise, as stored in the project. Grid with peak 0/30/50/80/120: with peak ≥ 30, every combination of radius 60, window 30 or 60, minimum 2 and max length 40–100 loses no confirmed meteor.

**Chosen:** radius 60 px, window ±30 frames, minimum 2 other frames, max length 60 px, peak ≥ 30. The wider window ±60 would bring only 6 more on 14.12., so the narrower one was kept as the more cautious choice.

| Set | rejected removed | confirmed lost | open removed | picks found |
|---|---|---|---|---|
| 14.12. Z 7II (tuning) | 188 of 498 | 0 of 188 | – | 28 → 27 of 35 |
| 13.12. Z 7II (tuning) | 49 of 197 | 0 of 65 | 0 of 4 | – |
| 15.12. Z 7II (control, measured once) | – (no review) | – | 271 of 771 | 6 → 6 of 9 |

Precision of the reviewed candidates: 14.12. 27.4 % → 37.8 %, 13.12. 24.8 % → 30.5 %.

The pick that drops out on 14.12. is `DSC_4334`. Its only meteor-class trail is #4224 (33 px, peak 1688), which the user rejected. The real meteor of this frame is not in the class meteor, so the earlier "hit" was a false one. The benchmark counts a pick as found when any meteor-class trail lies in the frame, even a rejected one. A stricter count is a topic for the benchmark, not for this change.

Remaining limits: the threshold rests on two nights of one camera. Short, bright meteors (peak ≥ 30) that occur near star residues within ±30 frames are still at risk; none occurred in the tuning sets. The control set has no review yet, so its 271 removed candidates are unverified.

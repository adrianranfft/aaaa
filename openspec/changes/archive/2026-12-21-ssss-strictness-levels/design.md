## Context

`meteors.classify(trails, shape, p, wcs, border, fp)` assigns classes from stored measures. `fp` is a `fp_filters.FilterParams`; so far the defaults are always used (`finish` passes none). Selection follows the class in `finish` (`selected = cls == "meteor" or confirmed`). In the review, "rejected" exists only implicitly: a deselected, unconfirmed trail of class meteor (`review_tabs`, `benchmark.user_decision`, `fp_eval.load_labels`).

Measured so far on the review state of 2026-12-21 (change `ssss-drifting-star-residues`, design D7):

| Setting | 14.12.: rejected removed / confirmed lost | 13.12. |
|---|---|---|
| drifting residues off | 0 / 0 | 0 / 0 |
| peak ≥ 30, ≤ 60 px (today) | 188 / 0 | 49 / 0 |
| no peak threshold | 198 / 1 | 70 / 1 |
| static rule from 2 frames (earlier, 13.12. crops, D10 of `ssss-false-positive-filters`) | – | lost 3 meteors |

## Goals / Non-Goals

**Goals:**
- Three named levels with measured trade-offs; "normal" = today.
- Switch levels on a loaded project in seconds, without a new detection.
- Never undo a review decision of the user by re-classifying.

**Non-Goals:**
- Changing detection parameters (`Params`: σ, minimum length …). They need a new detection run and change the RAW batch fingerprint.
- A continuous slider. Intermediate values would not be measured.
- Levels per camera or per night.

## Decisions

**D1 – Levels are named `FilterParams` sets.** `fp_filters.LEVELS = {"vorsichtig": FilterParams(...), "normal": FilterParams(), "streng": FilterParams(...)}` and `params_for(level)` (unknown or missing → "normal"). Level names stay German in code and project file, like the class names (`artefakt`), because they are compared as data.

**D2 – Ordering by construction, anchored at "normal".** The rules interact. For example, a stricter "same place" rule turns more trails into artefacts, and artefacts do not count as neighbours for the satellite rule. So a threshold set alone does not guarantee that "streng" removes a superset. `meteors.classify_level(trails, shape, p, level, ...)` therefore classifies with "normal" first, which is the plain default classification. For a stricter level, it classifies again, and every trail that "normal" sorted out keeps the class from "normal". For a milder level, every meteor of "normal" stays a meteor. The cost is two classification passes, a few seconds for 7 500 trails.

First implementation (rejected after measuring): passes from "vorsichtig" up to the chosen level, each trail keeping the first non-meteor class. On 14.12., the milder "same place" rule of "vorsichtig" left more neighbours for the satellite rule. One confirmed meteor became a satellite and the chain then carried that into "normal". So "normal" was no longer the default classification. Rejected alternative: tune thresholds until the measured sets happen to be ordered; that holds only for the measured nights.

**D3 – Explicit rejection flag.** `review_tabs.unmark` sets `extra["rejected"] = True`, and `mark_meteor` removes it. Manual class change (`_set_cls`) and the bulk selections ("Meteors only", "Shower only") are user decisions too: a trail they deselect gets the flag, a trail they select loses it. `reclassify` first migrates older projects: deselected + unconfirmed + class meteor → flag. Then it classifies and sets `selected = confirmed or picked or (cls == "meteor" and not rejected)`. `extra["picked"]` marks a trail outside the class meteor that a bulk selection ("Nur Strom") selected; without it, re-classifying would drop that selection. All user selection changes go through one helper `review_tabs.set_selected(t, on)` that keeps the flags consistent: selecting clears `rejected` (and sets `picked` outside the class meteor), deselecting a selected or meteor-class trail sets `rejected` and clears `picked`. A manual class change to anything but meteor counts as a rejection. `user_decision`, `load_labels` and the "Abgelehnt" tab check the flag first, then the old rule.

**D4 – Re-classification in the app.** Changing "Strenge" with a loaded project calls `reclassify` with the project's shape and parameters (the same as for the detection run). It refreshes the tabs, writes "Strenge: streng – 37 Spuren neu eingeordnet, 120 Kandidaten." to the log and marks the project changed (saved with the next save, like every review step). The radiant assignment runs as in `finish`.

**D5 – Project key.** `strictness` at the top level of `ssss_project.json`. `load` treats a missing key as "normal". `VERSION` stays 1: older SSSS versions ignore unknown keys, and the classes in the file stay valid for them.

**D6 – Tuning the levels.** Candidates for the knobs, all in `FilterParams`: `drift_min_peak`, `drift_max_len`, `drift_min`, `drift_window`, `static_min`, `contrast_min`. "vorsichtig": milder thresholds, 0 lost confirmed meteors on both tuning sets, and noticeably more candidates than "normal". "streng": clearly more rejected removed. Losses are allowed but counted and named. Measured with `whatif --stufen` (D2 applied) on 14.12. and 13.12.; control 15.12. measured once. The numbers go into "Chosen values" below and into the tooltip.

**D7 – Tooltip and help.** Tooltip of "Strenge": one line per level with the measured numbers, e.g. "streng: −X Fehltreffer, Y von Z bestätigten Meteoren verloren (13./14.12., Z 7II)". The help text explains that the level only affects the preselection and that sorted-out trails stay in their tabs.

## Risks / Trade-offs

- [Numbers from two nights of one camera] → the tooltip names the data the numbers come from. They are re-measured when more nights are reviewed.
- [A user decision not caught as such] → D3 lists every path that changes the selection. A test checks that after each of them a round trip normal → streng → vorsichtig keeps the decision.
- [Re-classifying overwrites manual classes] → a manual class change (`_set_cls`) is a user decision. Its trail gets `extra["manual_cls"]`, and `reclassify` keeps that class. Without this, switching the level would undo the user's class change.
- [Benchmark references with older verdicts] → unchanged: verdicts are matched by geometry, not by class.

## Chosen values

Measured on 2026-12-21 with `whatif --stufen`. Re-classification as in a new run, verdicts from the review state of that day: 14.12. completely reviewed, 13.12. 4 open. The ordering is anchored at "normal" (D2).

| Level | Thresholds (differences to the defaults) |
|---|---|
| vorsichtig | drifting residues from peak 60 (instead of 30); "same place" from 4 other frames (instead of 3); "unsharp" below contrast 0.4 (instead of 0.5) |
| normal | defaults: drifting residues peak ≥ 30, ≤ 60 px, ±30 frames, ≥ 2 frames; "same place" from 3 frames; "unsharp" below 0.5 |
| streng | drifting residues from peak 20, up to 100 px, ±60 frames; "unsharp" below contrast 0.7 |

| Set | Level | meteor class | rejected removed | confirmed lost | unreviewed added | precision |
|---|---|---|---|---|---|---|
| 14.12. (tuning) | stored run | 686 | – | – | – | 27.4 % |
| | vorsichtig | 573 | 147 | 0 | 34 | 34.9 % |
| | normal | 498 | 188 | 0 | 0 | 37.8 % |
| | streng | 479 | 207 | 0 | 0 | 39.2 % |
| 13.12. (tuning) | stored run | 266 | – | – | – | 24.8 % |
| | vorsichtig | 259 | 48 | 0 | 41 | 30.4 % |
| | normal | 217 | 49 | 0 | 0 | 30.5 % |
| | streng | 176 | 89 | 1 | 0 | 37.2 % |
| 15.12. (control, measured once) | stored run | 771 (unreviewed) | | | | |
| | vorsichtig / normal / streng | 591 / 500 / 426 | – | – | – | – |

Picks found are the same at every level: 14.12. 27 of 35 (the stored run counts 28, the difference is `DSC_4334`, see `ssss-drifting-star-residues` D7); 15.12. 6 of 9.

Lost under "streng": `DSC_2713` #2437 (13.12., 52 px, peak 8.6, contrast 0.64), a faint, slightly blurred meteor taken by "unsharp" from 0.7.

**How "streng" was chosen.** Grid over drifting peak 0/15/20, max length 60/100, window 30/60, "same place" 2/3, contrast 0.5/0.6/0.7, counted beyond "normal". Without any loss, at most 10 (14.12.) and 28 (13.12.) more rejected candidates are removed. The rejected candidates left by "normal" (about 300 on 14.12.) can hardly be told apart from meteors with the existing measures. "same place" from 2 frames costs several meteors (10 on 14.12. in the first measurement) and was dropped. The chosen setting is the best trade found: 19 + 40 more removed for 1 lost meteor. A clearly stricter level would need new measures, for example for very short trails: 258 of 326 rejected candidates in the first round on 14.12. were shorter than 30 px, against 6 of 125 meteors. That is a topic for a later change.

**How "vorsichtig" was chosen.** It keeps more than "normal" on purpose: candidates with residue-like positions from peak 30–60, "same place" in exactly 3 other frames, and contrast 0.4–0.5. On the tuning sets these brought back 41 + 1 rejected candidates and 34 + 41 new ones, and no confirmed meteor, because "normal" loses none there. Its use is for nights in which "normal" might cost meteors. The tuning sets cannot show that.

**Unverified:** the control set has no review, so its numbers only show how many candidates each level leaves. All numbers come from two nights of one camera (Z 7II).

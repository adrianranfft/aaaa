## Context

SSSS finds meteors in RAW series of whole nights (1300–2400 frames per camera and night). Real data for tuning: the Geminids 2026 in `f:\Fotos\AstroProjects\2026-12 Geminids\skyframes\`:

| Data set | Frames | User picks | Existing run | Image quality |
|---|---|---|---|---|
| 2026-12-14 Z 7II (`130NZ7_2/`) | 2433 | 35 (`Meteore/`) | yes, 7481 trails, 686 class meteor, nothing reviewed | best |
| 2026-12-14 Z 5II | 1323 | 27 (`Meteore/`) | only batch 1 | best |
| 2026-12-15 Z 7II (`501LIGHT/`) | 1998 | 9 (`meteor/`) | started | middle |
| 2026-12-13 Z 7II | 1805 | none as folder; 65 confirmed + 993 rejected in the review | yes | worst |
| 2026-12-13 Z 5II | 397 NEF + 113 DNG | 3 (`meteore/`) | started | worst |

The user picked the meteor frames by hand, "without 100 % certainty": picks can be wrong and meteors can be missing. `ssss/fp_eval.py` already turns review decisions into labels (`load_labels`: confirmed = meteor, deselected unconfirmed class meteor = not a meteor) and draws contact sheets from the trail crops. The review already has the keys M (confirm) and U (deselect).

## Goals / Non-Goals

**Goals**
- A repeatable number per data set that can be compared between runs: hit rate on the picks, precision on reviewed trails, number not reviewed, runtime per frame.
- A reference that becomes complete over time without the user ever reviewing a whole night again.
- Tuning on more than one night, with control data sets that were not used for tuning.

**Non-Goals**
- No change to the detection or classification itself; that follows in later changes measured with this tool (first: the star-residue rule of `ssss-false-positive-filters`).
- No UI for the benchmark in SSSS beyond the review-tab change; the benchmark is a command-line module like `fp_eval`.
- No registered-geometry matching between runs of different geometry (see D3).

## Decisions

**D1 Reference file next to the run, not inside the project.** `<input>/meteors/ssss_reference.json`, outside `work/`. A new run rewrites `ssss_project.json` and may clear `work/`; the reference must survive both. *Alternative:* verdicts only in the project file – lost with every new run, which is exactly the case the benchmark is for.

**D2 Two kinds of entries: picks (frame level) and verdicts (trail level).** The user's folders only say "this frame has a meteor", without position. Review decisions are per trail. Picks score the hit rate (frame found / missed); verdicts score precision. A pick is an expectation, not a certain meteor (missed picks are shown for a look, `withdraw` removes a wrong pick and remembers that, so a repeated `init` does not bring it back).

**D3 Matching by file, geometry and line, not by trail ID.** Trail IDs and end points change with every parameter change. A verdict matches a trail with the same file and geometry whose midpoint lies within max(20 px, 3 × width) of the stored line and whose direction differs by ≤ 5° (undirected). Several segments of one meteor match the same verdict. Geometry is "camera" for runs without registration and "reg:<reference file>" for registered runs; verdicts do not carry over between geometries. *Alternative:* transform coordinates through the registration – more code for a case the tuning does not need (fixed tripod runs are unregistered by default).

**D4 Never count "not reviewed" as false positive.** Precision is given on reviewed trails plus a lower bound over all trails of class "meteor", always with the open count. This keeps the numbers honest while the reference is incomplete.

**D5 Verdicts are given in the SSSS review, not in a new tool.** `apply` writes known verdicts into the project (confirmed / deselected, with `extra["ref_verdict"]`, backup first); the user then reviews only the remaining candidates with M and U; `collect` (run by `score`) reads them back. A user decision that differs from the applied `ref_verdict` replaces the stored verdict: the newer user decision wins. *Alternative:* fill in a CSV or mark tiles on the contact sheets – slower and error-prone compared with the existing keyboard review.

**D6 Review tabs: "Kandidaten" = selected only, new tab "Abgelehnt".** Today "Kandidaten" holds all unconfirmed trails of class meteor, so rejected ones (U) stay in the list and the user cannot see what is left. With the change M moves a trail to "Bestätigt" and U moves it to "Abgelehnt"; "Kandidaten" empty means: review done. The label rule of `fp_eval.load_labels` (deselected + class meteor + unconfirmed = not a meteor) is unchanged, so old reviews keep their meaning.

**D7 Doubt sheets reuse `fp_eval.contact_sheets`.** Only open doubts are drawn: missed picks (frame preview from `work/previews/` with the trails of other classes outlined, or the bare preview) and candidates without verdict. File names and trail IDs are printed on the tiles so the user can find them in the review.

**D8 Batch timings in the RAW-batch state.** Each finished batch stores seconds for conversion (+ registration), median, detection and total, plus frame and worker count. Older states without timings are read as "unknown". Needed for the runtime per frame here and for `real-data-verification` 6.2 and 6.5.

**D9 Data-set list as a JSON file in the data folder.** `summary` reads a list (input folder, label, quality, role). For the Geminids 2026 it lives in `f:\Fotos\AstroProjects\2026-12 Geminids\ssss_benchmark.json`, not in the repository (local paths). Roles, chosen from the user's quality ranking (2026-12-14 best, 2026-12-15 middle, 2026-12-13 worst):
- tuning: 2026-12-14 Z 7II (best quality, most frames) and 2026-12-13 Z 7II (worst quality, best reviewed) – so tuning sees both ends;
- control: 2026-12-15 Z 7II (middle quality) and 2026-12-14 Z 5II (other camera);
- not used for now: 2026-12-13 Z 5II (3 picks, NEF and DNG mixed).

## Risks / Trade-offs

- [The project file is open in SSSS while `apply` writes it] → backup first; the report says to reopen the project; SSSS overwrites on save, so `apply` is documented as "with SSSS closed or project not open".
- [Matching tolerance too loose: a satellite next to a meteor in the same frame takes over its verdict] → direction check ≤ 5° and conflict listing; tolerance values in one place and covered by tests.
- [Wrong picks lower the hit rate] → missed picks are listed with what was found; `withdraw` removes them on purpose, never automatically.
- [First round on 2026-12-14 Z 7II means about 650 candidates to review] → one-time cost; later runs only show new candidates. The order of the doubt sheets follows the frame, so whole frames of aircraft can be rejected with Shift+U.
- [Tuning on two sets still overfits] → control sets are scored with every change and reported separately in `summary`.

## Migration Plan

New files only, plus two compatible changes: older batch states without timings stay readable; review projects keep their labels (D6). Rollback = remove `ssss/benchmark.py` and the reference files; projects keep their backups.

## Open Questions

- Should the benchmark later get a button in SSSS (e.g. "Mit Referenz vergleichen")? Not before the command-line flow has been used on two nights.

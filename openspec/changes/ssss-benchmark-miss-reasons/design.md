## Context

`_components` (`ssss/meteors.py`) labels the thresholded difference mask and drops every component that is shorter than
`Limits.min_length`, less elongated than `Params.min_elong` or wider than `Limits.max_width`. Only the width rejections are counted,
through the `stats` dict that travels from `detect_frame` over `Context.stats` and the parallel worker (`ssss/parallel.py`
`detect_task` returns `dict(ctx.stats)`) back to the caller.

The benchmark (`ssss/benchmark.py`) never re-runs the detection: `score` reads the stored project and compares it with
`ssss_reference.json`. A missed pick without any trail is reported only as "missed" with an empty class list; the doubt sheet shows
the frame preview if one exists, but previews are only written for frames **with** trails. In the RAW batch mode the batch FITS
are deleted after each batch, so nothing about a frame can be computed later. Any information about near misses therefore has to
be produced during the detection run and stored with it.

The benchmark reference is created with `init` before the run, so the picked frames are known when detection starts.

## Goals / Non-Goals

**Goals:**
- Tell for every missed pick without trail whether a shape rule was narrowly failed (which rule, value, limit) or nothing came
  close.
- Keep the detection result, the classification and the review exactly as they are.
- Keep the extra memory and disk use small and bounded.

**Non-Goals:**
- No new review tab and no display of near misses in the SSSS window.
- No automatic threshold change from the near misses.
- No reason for missed picks that do have trails of another class (the existing report already lists those classes).
- No distinction between "below the noise threshold" and "masked by star, sky or border mask" in this change.

## Decisions

**D1 – Near-miss definition.** A component is a near miss when it fails exactly one of the three shape rules and the relative
shortfall is at most `NEAR_MARGIN = 0.3`:
- length: `(min_length − length) / min_length`
- elongation: `(min_elong − length/width) / min_elong`
- width: `(width − max_width) / max_width` (only when `max_width` is finite)

Components that fail two or more rules, or one rule by more, stay silent. Components below the existing 6-pixel floor are not
considered. *Alternative:* record every rejected component – rejected, thousands per frame of noise and star residues.
*Alternative:* a margin per rule – rejected for now, one margin is easier to read in the report; the constant can be split later.

**D2 – Cap and order.** At most `NEAR_MAX = 5` near misses per frame, the ones with the highest flux (sum of the noise-scaled
weights, the same value `Trail.flux` uses). Bright near misses are the ones a person would recognise as a meteor in the frame.
*Alternative:* order by smallest shortfall – rejected, faint noise blobs that happen to sit just under a limit would crowd out a
bright, clearly too short meteor fragment.

**D3 – Transport like `stats`.** `_components` gets an optional `near` list it appends to; `detect_one` stores the frame's list in
`ctx.near[frame]` after applying the cap; the parallel worker returns `ctx.near` next to `ctx.stats` and the pool merges it the same
way. The return values of `detect_frame`, `detect_one`, `detect_files` and `detect` stay unchanged, so existing callers and tests
are not affected. *Alternative:* return near misses as `Trail` objects with a special class – rejected, they would leak into
classification, project, review and master.

**D4 – Storage.** Near misses are written to `meteors/ssss_near_misses.json` (format version, run fingerprint or project time,
list of records `{frame, file, x0, y0, x1, y1, length, width, elong, flux, rule, value, limit}`). The RAW batch mode keeps them per
batch in `work/state.json` (like the trails) so a resumed run is complete, and writes the file at the end. A new run replaces the
file. *Alternative:* a key in `ssss_project.json` – rejected, the project format and its loader stay untouched and an old SSSS
version can still open the project.

**D5 – Cutouts only for picked frames.** When a benchmark reference exists at run start, `detect_one` saves a small 8-bit PNG
cutout (difference image, same box as the trail crops, max. 160 px) for each near miss in a picked frame to
`meteors/near_misses/`. Without a reference no cutout is written. *Reason:* a cutout per near miss for a whole night (2000 frames ×
5) would cost far more disk than the information is worth; picked frames are a few dozen.

**D6 – Report wording.** In `report.txt`, below the existing missed-pick list, every missed pick **without trails** gets one line:
either the near misses (`zu kurz 21 px < 25`, `zu wenig gestreckt 5,2 < 6`, `zu breit 14,1 px > 11,0`) or `kein knapper Fall –
unter der Schwelle oder maskiert`. A count per reason follows (`zu kurz: 3 · zu wenig gestreckt: 1 · kein knapper Fall: 4`). If the
run has no near-miss file (older run), the report says `Gründe: Lauf ohne Daten zu knappen Fällen` instead of guessing.

**D7 – Doubt sheet.** The sheet `verpasste_picks` uses the near-miss cutouts with the reason as label when the frame has no
preview. The rest of the doubt-sheet logic stays.

## Risks / Trade-offs

- [The 30 % margin is a guess] → It is one constant; the first benchmark rounds show whether it is too wide (noise listed) or too
  narrow (nothing listed).
- [The wrong component is shown as reason, e.g. a star residue next to a faint meteor] → The report shows position and cutout, so
  the user sees it; the reason is a hint, not a verdict.
- ["kein knapper Fall" mixes "below threshold" and "masked"] → Stated in the wording; splitting it is a possible follow-up.
- [Extra work per component] → Only a few comparisons on values `_components` already computes; no extra image pass.
- [Reference read at run start couples detection to the benchmark] → Only to decide on cutouts; a missing or unreadable reference
  means no cutouts, never an error.

## Migration Plan

No migration. Older runs have no `ssss_near_misses.json`; the benchmark reports that and keeps working. Rollback: delete the file
and the `near_misses/` folder; nothing else depends on them.

## Open Questions

- Is 5 near misses per frame enough when a meteor breaks into many short fragments? Revisit after the first real benchmark run.
- Should the reason also be given for missed picks that have trails of other classes (e.g. a meteor piece rejected next to a
  detected satellite)? Out of scope here.

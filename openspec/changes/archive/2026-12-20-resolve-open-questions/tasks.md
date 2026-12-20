## 1. Naming and structure

- [x] 1.1 Decide #1 (lens tool name = DDDD); implemented via `rename-dddd-and-aaaa-common`
- [x] 1.2 Decide #9, #10, #12, #13; recorded in the owning changes / README

## 2. Scripts in archive/

- [x] 2.1 Decide #2 and #3 (Lights Solver and OSC script); recorded in `evaluate-osc-siril-scripts`
- [x] 2.2 Decide #4 (settings to adopt); tasks created in `wfpppp-first-real-run`
- [x] 2.3 Decide #5 and #6 (wcs2pto standalone as MMMM, shared helpers); recorded in `review-wcs2pto-and-split`
- [x] 2.4 Move or delete the files in `archive/` according to 2.1–2.3; remove `archive/` if empty (done: `.ssf` scripts moved to `scripts/`; open: `archive/wcs2pto.py` stays as regression reference until MMMM works, see `review-wcs2pto-and-split` 3.7; afterwards update the requirement "Standalone tools migrated" in `tool-layout`) → moved to `review-wcs2pto-and-split` 3.7

## 3. Later topics

- [x] 3.1 Decide #7 and #8 (star glow per panel with preview dialog, denoising between 600 and 700); recorded in `wfpppp-stage2-extensions`
- [x] 3.2 Decide #11 (migrate early 0.2.0 projects); recorded in `wfpppp-project-pipeline`
- [x] 3.3 Verify #14 at the first load of the scripts in Siril; record the result in `wfpppp-first-real-run` (task 3.8 there; needs a real Siril session) → moved to `real-data-verification` 5.1

## 4. Close-out

- [x] 4.0 Add the new decision #15 and the planned tools MMMM and AAAA to `.claude/rules/tool-naming.md` (done) and keep the table current

- [x] 4.1 Remove each decided question from the `Open Questions` sections of the owning changes (rename change is archived; evaluate, review, stage2-extensions, project-pipeline updated)
- [x] 4.2 Update `CLAUDE.md` / `.claude/rules/` for decisions that are project guidelines (`tool-naming.md`: DDDD, MMMM, AAAA, scripts exemption)

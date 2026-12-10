## Context

Findings from the comparison (function lists and line counts):

- `archive/wcs2pto.py` and `pppp/wcs2pto.py`: 939 lines each, identical function set (`parse_pto`, `write_pto`, `detect_stars`, `fit_correction`, `match_pair`, `select_grid`, `run`, `gui_main`, `cli_main`, ...).
- Visible differences: docstring translated to English; the Siril start guard changed to `if HAVE_SIRIL and __name__ == "__main__"` so importing the module does not start the Siril connection.
- PPPP uses it only through `pano.py` (`from . import wcs2pto as W`).
- `stars.py` has its own `background`, `mad_sigma`, `detect_stars` (different signature), and `query_hipparcos`; StarBeautifier also queries Hipparcos.

## Goals / Non-Goals

**Goals:** confirm completeness, remove duplicated code, define clean units.

**Non-Goals:** changing the control-point algorithm.

## Decisions

Decided by the user on 2026-12-10 (see `resolve-open-questions`):

- **wcs2pto stays available as its own tool with a dialog (and command line)** (decision #5). Name: **MMMM** ("Mosaic Match Marker Maker"), folder `mmmm/`, launcher `MMMM_Mosaic_Match_Marker_Maker.py`.
- **Single code base:** the matching core (pto parse/write, star matching, control-point selection, sky mask, preview) lives once in `aaaa_common/` and is used by `pppp/pano.py` and by `mmmm/`; only the dialog and the command line live in `mmmm/`. This keeps the rule that tool folders do not import each other.
- **Duplicated helpers are merged** into `aaaa_common/` with a regression test (decision #6): star detection (`background`, `mad_sigma`, `detect_stars` vs `stars.py`) and the Hipparcos query (`stars.py` and TTTT).
- **Split by responsibility, not by size:** candidates `pto` (parse/write), `matching` (pairs, grid selection, correction fit), `skymask`, `preview`, UI/CLI.
- **The standalone original `archive/wcs2pto.py`** stays as the regression reference until MMMM works, then it is deleted.
- **Detection duplicates:** compare behavior of the two `detect_stars` versions before merging; keep parameters of both if results differ.

## Risks / Trade-offs

- The two star detectors may differ in thresholds, so merging could change control points; protect with a regression test on a reference project.
- Remaining diffs beyond the first 60 compared lines were not read in full; the full diff must be reviewed.
- MMMM is a new tool: the `tool-layout` spec and the naming rule table must list it once it exists (delta spec after `rename-dddd-and-aaaa-common` is archived).

## Open Questions

None; the questions of this change are decided (see Decisions).

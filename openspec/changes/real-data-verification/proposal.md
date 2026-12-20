## Why

Stage 1 and 1b of PPPP (0.2.0) and most of SSSS are implemented but untested with real data. Several core assumptions about Siril behavior are unverified and could invalidate parts of the pipeline.

Until 2026-12-20 the real-data checks were spread over many changes (`meteors-tool`, `ssss-raw-batch-detection`, `ssss-parallel-detection`, `wfpppp-background-color`, `wfpppp-export-hugin`, `wfpppp-lensprofiles`, `wfpppp-panel-setup`, `wfpppp-stacking`, `resolve-open-questions`). Each of those changes was finished except for its real-data check, so none could be archived and the main specs stayed empty. This change (formerly `wfpppp-first-real-run`) is now the single place for all real-data checks of all tools, so the implemented changes can be archived.

## What Changes

- Collect every open real-data check of PPPP, DDDD, SSSS and the Siril deployment in one task list, grouped by tool. Each moved task names the change it came from.
- Run the checks against real test data (NEFs of a Viltrox 16 mm panel, profile-measurement images, flats/darks/bias, the Geminid series 2026-12-13 to 2026-12-15) and record measured outcomes.
- Define and implement the Python undistortion fallback if Siril rejects the self-generated `.wcs`.
- New code found necessary by a check (other than the undistortion fallback) goes into its own change; this change only verifies and records.

Not included: the real-data checks of `ssss-fisheye-solve` (5.6) and `ssss-registered-master` (5.2). They belong to the sky-geometry work that is being continued in `ssss-solve-all-frames` and stay there for now.

## Capabilities

### New Capabilities
- `siril-integration`: verified behavior of Siril commands the pipeline depends on, with fallback.
- `real-data-verification`: how real-data checks are run and recorded (scratch copies, measured values only, one place for results).

### Modified Capabilities

## Impact

- Code: `siril_adapter`, `siril_cmds`, `profile_fit`, possibly new Python undistortion in `imgops`; otherwise none.
- Data: the Geminid series under `f:\Fotos\AstroProjects\2026-12 Geminids\skyframes\` (read-only; outputs only in the tools' own output folders).
- Source: `specs/WFPPPP-Anforderungen.md` sections 8, 9.

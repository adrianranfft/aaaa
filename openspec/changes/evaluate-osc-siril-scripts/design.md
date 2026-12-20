## Context

Both scripts target Siril ≥ 1.4 and follow the same idea: convert, debayer, solve one frame blind with local Astrometry.net and save the SIP distortion, register with `-disto`, stack, solve the stack. PPPP generalizes this with calibration sets, measured lens profiles, reference options, background, SPCC, export and Hugin handoff.

## Goals / Non-Goals

**Goals:** a trustworthy comparison; no loss of proven settings; a clear decision per script.

**Non-Goals:** rewriting PPPP; running real data (see `real-data-verification`).

## Comparison (to be completed and verified)

| Aspect | Lights Solver (`OSC_Lights_Disto_Solve.ssf`) | OSC preprocessing (`OSC_Preprocessing_WithoutDBF_Disto.ssf`) | PPPP |
|---|---|---|---|
| Input | all RAWs in the working folder | subfolder `lights` | light folders per panel, calibration sets |
| Calibration | debayer only (darks/flats via edited line) | debayer only | darks/flats/bias, cosmetic correction |
| Distortion source | blind solve of frame 1 → `lens_disto.wcs` (`-order=3`), `register -disto=image` | blind solve of frame 1 → `distortion.wcs` (`-order=3 -nocrop`), `register -disto=file`; variant with fixed lens file | stored lens profile, `register -disto=file` |
| Stack | rej 3 3, addscale, output_norm | rej 3 3, addscale, output_norm, `-rgb_equal` | configurable weighting/rejection/normalization |
| Stack solve | blind, `-order=3` | `mirrorx -bottomup`, blind, `-order=3 -nocrop` | blind, low SIP order |
| Output | `result_disto.fit` with WCS | `result_<exposure>s.fit` with WCS | step folders, export formats |

Check against PPPP's command builders (`aaaa_common/siril_cmds.py`, 2026-12-10):

| Setting | In the scripts | In PPPP | Status |
|---|---|---|---|
| `platesolve -nocrop` | OSC script | `platesolve_blind(nocrop=True)` default | already covered |
| `stack -rgb_equal` | OSC script | `stack(rgb_equal=True)` default | already covered |
| SIP order for the stack solve | 3 | `solve_order_stack = 2`; `platesolve_blind` default order 3 | differs; verify on real data |
| `mirrorx -bottomup` before the stack solve | OSC script | not present | open; relates to image orientation, verify on real data |
| `register -disto=image` (Lights Solver) | yes | `-disto=file` with the stored profile | intentionally different |

## Decisions

Decided by the user on 2026-12-10 (see `resolve-open-questions`):

- **Both `.ssf` scripts stay as independent Siril scripts** (decision #3) in the new folder `scripts/` (moved from `archive/`).
- **The Lights Solver uses the stored lens profile** (decision #2): `register -disto=file` with the `.wcs` measured by DDDD; blind-solving the first frame is only the fallback when no profile exists.
- **Not tools in the sense of the naming rule** (decision #15): the four-identical-letters rule applies to Python tools with their own code and UI; Siril `.ssf` scripts keep descriptive file names.
- **`-nocrop` and `-rgb_equal`** are already the PPPP defaults; no action.
- **`mirrorx -bottomup` and the SIP order for the stack solve** (PPPP 2, script 3) are decided at the first real run (decision #4); tasks live in `real-data-verification`.
- Prefer the stored lens profile over per-run blind solving (more stable with few stars).

## Risks / Trade-offs

- The scripts' behavior in Siril was verified by use, PPPP's was not yet → differences may reveal PPPP bugs.
- The Lights Solver may be valuable as a quick check tool even if PPPP covers the same steps.

## Open Questions

None; the questions of this change are decided (see Decisions).

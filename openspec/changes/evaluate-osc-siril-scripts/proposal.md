## Why

Two hand-made Siril scripts in `archive/` predate PPPP: `OSC_Lights_Disto_Solve.ssf` (the "Lights Solver", a lights-only intermediate tool) and the adapted `OSC_Preprocessing_WithoutDBF_Disto.ssf`. They contain proven settings and ideas (e.g. `-nocrop`, `mirrorx -bottomup`, `-rgb_equal`, cubic SIP order). Before they are archived or retired, we must evaluate what PPPP already covers, what is missing, and whether either script still has a role.

## What Changes

- Compare both scripts step by step with the PPPP pipeline and record gaps and differences.
- Decide per script: keep as a standalone tool (and where), absorb into PPPP, or retire.
- Port every missing, still-useful setting into PPPP via its own change (or tasks here).
- Clarify how the Lights Solver obtains its distortion: the script blind-solves the first frame and writes `lens_disto.wcs`, whereas the intended workflow uses an existing WCS file (the OSC script mentions a fixed lens file `Viltrox16mm.wcs` as a variant).

## Capabilities

### New Capabilities
- `osc-script-parity`: documented parity between the two `.ssf` scripts and PPPP, and the decision on their future.

### Modified Capabilities

## Impact

- Files: `archive/OSC_Lights_Disto_Solve.ssf`, `archive/OSC_Preprocessing_WithoutDBF_Disto.ssf`.
- Possibly PPPP: `siril_cmds`, registration/stack/solve parameters.
- Related: `rename-tools-pppp-ssss` (where the scripts end up), `real-data-verification` (Siril option behavior).

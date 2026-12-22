## Why

The registered meteor master of 2026-12-14 Z 7II (`130NZ7_2`, fisheye, 0.034°/px) split the night into 494 camera setups. The camera was really moved only once, at 00:33 (`DSC_4339`, about 5° in pointing and 19° in roll). The cause is the fixed setup tolerance from `ssss-solve-all-frames` (centre 0.05°, roll 0.25°). It was measured on the Z 5II (63″/px), whose single solves scatter by about 0.03° at the centre. On the Z 7II fisheye, consecutive single solves differ by a median of 0.10° at the centre (≈ 3 px; 90 % below 0.31°) and 0.18° in roll (90 % below 0.75°). So 64 % of consecutive pairs counted as a new setup. Unsolvable frames then could not take the solution of a neighbour, because a neighbour of another setup is not allowed. 147 frames stayed without WCS, and 15 confirmed meteors are missing from the master.

Where frames were solved, the registration is right: 154 of 173 confirmed meteors point to the Geminid radiant after the transformation (median 1.4°).

## What Changes

- The setup tolerance is no longer a fixed number. It is measured per run from the scatter of the solves of that night: `factor × median` of the pose differences between consecutive solved frames (anchors, or all frames in mode "all"), never below today's fixed values. Real setup changes are outliers and do not move the median.
- The log names the tolerance in degrees and pixels, the number of setups and every setup boundary with frame and time.
- New offline check `python -m ssss.solve_plan replan <input>`: recomputes the plan from the stored solutions only (no Siril, nothing written). It prints setups, solved / derived / without WCS, and the confirmed meteors without WCS.
- Tuning target on 2026-12-14 Z 7II: 2 setups (boundary at `DSC_4339`), no confirmed meteor without WCS, radiant check at least as good as now. The Z 5II night keeps its setups (the tolerance does not drop below today's values).

## Capabilities

### New Capabilities
- `meteor-setup-tolerance`: setup tolerance measured from the solve scatter of the run, its logging, and the offline re-plan.

### Modified Capabilities
None at requirement level here. The fixed tolerance is part of the change `ssss-solve-all-frames` (requirement "Solve plan with anchors and binary search"), which is complete but not archived yet. This change states that its tolerance replaces the fixed values. When both are archived, the requirement in the solve-plan spec is updated to refer to the measured tolerance.

## Impact

- `ssss/solve_plan.py`: `same_setup` takes the tolerance; `Plan` measures it (`measure_tolerance`) after the anchors are solved and before setups are compared; log lines; `replan` CLI with a cache-only solver
- `ssss/sky_master.py`: unchanged, except passing the log through if needed
- tests: `tests/test_solve_plan.py`
- No change to the project file or to stored solutions: `wcs.json` stays valid, so a new master run needs no new plate solves for frames already solved.

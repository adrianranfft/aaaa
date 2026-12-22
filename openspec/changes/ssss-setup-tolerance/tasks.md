## 1. Measured tolerance

- [x] 1.1 `solve_plan.measure_tolerance(pairs)` → (centre °, roll °) with floor and minimum of 4 pairs (D1); tests: noisy (0.10 / 0.18 → factor × median), precise (0.005 → 0.05), too few pairs, one outlier does not move the result
- [x] 1.2 `same_setup(..., tol=None)` and `mean_pose(..., tol=None)`; `Plan` measures `self.tol` after the anchors (mode anchors) or over all solved frames (mode all) and uses it in every comparison (D2)
- [x] 1.3 Log lines for tolerance and setup boundaries (D5), German; existing log line with counts stays
- [x] 1.4 Tests in `tests/test_solve_plan.py`: noisy single solves of one setup stay one setup; a 5° / 19° move is found; existing plan tests still pass

## 2. Offline re-plan

- [x] 2.1 `CacheSolver` over `meteors/sky/wcs.json` (read-only) and `replan(input, mode=None)` → result dict; CLI `python -m ssss.solve_plan replan <input>` with German output: tolerance, setups with boundaries, solved / derived / without WCS, confirmed meteors without WCS (D4)
- [x] 2.2 Test: replan on a synthetic project with a stored cache; nothing written (file contents and modification times)

## 3. Tuning on 2026-12-14 Z 7II

- [x] 3.1 `replan` on `130NZ7_2` with the start factors; compare with the stored run (494 setups, 147 without WCS, 15 confirmed meteors without WCS)
- [x] 3.2 Choose the factors: 2 setups with the boundary at `DSC_4339`, no confirmed meteor without WCS; record the values and numbers in `design.md` ("Chosen values")
- [ ] 3.3 Ask the user to run the registered master again in SSSS (only cached solves needed); afterwards check the radiant of the confirmed meteors (at least 154 of 173 within 8° as now, now over all 188) and record it

## 4. Wrap-up

- [x] 4.1 Run all tests in `tests/`
- [x] 4.2 `openspec validate ssss-setup-tolerance`; state that the factors rest on one night of one camera
- [ ] 4.3 Note for archiving: fold the measured tolerance into the requirement "Solve plan with anchors and binary search" once `ssss-solve-all-frames` is archived

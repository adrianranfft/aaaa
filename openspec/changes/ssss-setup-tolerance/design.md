## Context

`ssss/solve_plan.py` decides which frames share one camera setup. Only frames of the same setup may pass their solution on (shifted by the sidereal time). `same_setup` compares two time-shifted solutions with fixed limits: centre 0.05°, roll 0.25° (`CENTRE_TOL`, `ROLL_TOL`, change `ssss-solve-all-frames`). These limits come from the Z 5II at 63″/px, whose single crop solves scatter by about 0.03° at the centre and 0.1–0.2° in roll.

Measured on 2026-12-14 Z 7II (`130NZ7_2`, fisheye ZPN, 0.0337°/px), stored solutions of the master run of 2026-12-21 16:25–16:30 (852 frames tried, 774 solved):

| Consecutive solved frames (< 2 min apart, 739 pairs) | median | 90 % | max |
|---|---|---|---|
| centre difference | 0.098° (≈ 2.9 px) | 0.305° (≈ 9 px) | 10.3° |
| roll difference | 0.177° | 0.754° | 22.8° |

Against the first frame of the night: 550 solves within 0.5°, 3 between 0.5° and 1°, 228 at 4–7° (with a roll of about 19–22°). These 228 start at `DSC_4339` (00:33). Within the first part, the pointing creeps by up to 0.28° over 3.5 h.

Result of the run: 494 setups, 147 frames without WCS, 15 confirmed meteors missing from the master. The 14.12. run has no star patterns, because it is older than the pattern storage. So the plan had to rely on the solutions alone.

## Goals / Non-Goals

**Goals:**
- Tolerance that sits above the solve noise of the actual camera and lens, and far below real moves.
- Re-plan a night offline from stored solutions to measure the effect without Siril.
- Clear log of tolerance and setup boundaries.

**Non-Goals:**
- Better plate solving (fewer unsolvable frames). About 9 % of the tried frames do not solve on this night; that is a separate topic.
- Star patterns for older runs.
- Changing the local mean pose method itself; it only gets the new tolerance.

## Decisions

**D1 – Tolerance from the median of consecutive differences.** `measure_tolerance(pairs)` takes the pose differences of consecutive solved frames, in time order. It returns `(max(CENTRE_TOL, kc × median centre), max(ROLL_TOL, kr × median roll))`. The median is robust: real setup changes are rare outliers, a night has at most a few. The fixed values stay as a floor, so the Z 5II keeps its sensitivity. Rejected: a fixed tolerance in pixels (e.g. 15 px). On the Z 5II that would be 0.26° and would hide small bumps the old tolerance finds, while the measured scatter there is far smaller. Rejected: a tolerance from the plate scale alone, because the scatter depends on lens, crop and solver, not only on the scale.

**D2 – When it is measured.** Mode "Prüfbilder": after all window anchors are solved, before anchors are compared. The anchor pairs are 15 min apart, so their difference contains creep as well as noise. That is wanted, because neighbouring anchors must count as one setup despite creep. Mode "Alle Bilder einzeln": all consecutive solved pairs. The plan keeps the values in `self.tol` and passes them to every comparison (`_same`, `mean_pose`).

**D3 – Starting factors.** kc = 4, kr = 4 as a start; final values from `replan` on 14.12. (task 3). With the measured medians this gives about 0.4° / 0.7°. The real move at 00:33 (5° / 19°) is more than 10 times larger.

**D4 – Offline re-plan.** `CacheSolver` wraps the stored `wcs.json` of `meteors/sky`. It answers from the cache and reports every other frame as unsolvable, without touching the cache. `replan(input)` loads the project, frames, times and patterns (if any) as the app does. It runs `Plan` with that solver and prints the result. In mode "Prüfbilder" a real run might try a few extra frames that the cache does not hold. `replan` treats them as unsolvable, so its numbers are a slightly pessimistic estimate of a real run.

**D5 – Log.** One line "Aufstellungs-Toleranz: Mitte 0,39° (≈ 12 px), Drehung 0,71° – aus 18 Paaren", and one line per boundary: "Aufstellung wechselt zwischen Bild 1279 (00:33:05) und 1280 (00:33:26)".

## Risks / Trade-offs

- [A small bump below the tolerance is missed] → frames on both sides share a setup; their derived solutions can be off by up to the tolerance (≈ 12 px at the centre on the Z 7II). The local mean pose (±30 min) follows creep and reduces this. The radiant check of the confirmed meteors after a new master run shows whether it matters. On the Z 5II nothing changes, because of the floor.
- [Few solves, median dominated by a move] → fewer than 4 pairs: fixed values. With 4 or more pairs a single move does not shift the median.
- [Two changes describe the same requirement] → noted in the proposal; folded together when `ssss-solve-all-frames` is archived (task 4.3).

## Chosen values

Measured with `replan` on 2026-12-14 Z7II (`130NZ7_2`, anchors mode, 44 consecutive anchor pairs); one night of one camera only.

| Factor | Tolerance centre / roll | Setups | Without WCS | Confirmed meteors without WCS |
|---|---|---|---|---|
| fixed (old) | 0.05° / 0.25° | 494 | 147 | 15 |
| 4 | 0.34° / 0.54° | 14 | 100 | 12 |
| **6 (chosen)** | 0.51° / 0.81° | 4 | 100 | 12 |
| 8 | 0.68° / 1.08° | 4 | 100 | 12 |
| 12 | 1.03° / 1.63° | 3 | 1 | 0 |

Chosen: factor 6 for centre and roll. Factor 4 still splits on single noisy solves. The boundaries at factor 6:
- the known move at `DSC_4339`, with one frame taken during the move as its own setup;
- a real shift of 0.7° centre / 0.76° roll (≈ 20 px, consistent over all pairs) inside a gap of 100 unsolvable frames, 02:55–03:13.

Factor 12 would merge that shift and register those frames about 20 px wrong, so it is not used. The target "2 setups, 0 confirmed meteors without WCS" from task 3.2 is therefore not reachable honestly. The 12 confirmed meteors without WCS (`DSC_4816`–`DSC_4898`) lie in the unsolvable gap, and frames are never derived across setups. Better plate solving would fix them; that is a separate change.


### Amendment after the 2026-12-13 check: move filter and ceiling

The first registered master run with the measured tolerance was on 2026-12-13 Z7II (21:09–21:12). Its anchors gave only 6 pairs, and two of them were real camera moves: 24.6° / 30.5° across a 5-hour gap, and 10.1° / 1.5°. The median was inflated, so the tolerance came out at 2.04° / 4.64°, which would merge real moves of up to about 2°. Two fixes:

- Pairs above 1.5° centre or 3° roll are moves and are not measured (`TOL_MOVE`).
- The tolerance is capped at 0.6° / 1.0° (`TOL_MAX`), below the smallest real move seen so far (0.7° / 0.76° on 2026-12-14).

`replan` with the fix:

| Night | Tolerance | Pairs (moves left out) | Setups | Without WCS | Confirmed meteors without WCS |
|---|---|---|---|---|---|
| 2026-12-14 Z7II | 0.51° / 0.80° | 43 (1) | 4 | 100 | 12 |
| 2026-12-13 Z7II | 0.60° / 1.00° (ceiling) | 4 (2) | 3 | 1033 | 6 |

Radiant check of the registered master 2026-12-13 Z7II (`…_registriert_Geminiden`, run by the user, still with the inflated tolerance): 46 of 46 Geminids within 2°, median 1.15°. One trail is on a solved frame and 45 are on derived frames. On this night, the plan result did not change with the fix (same setups and same frames without WCS); only the tolerance did.

Open finding, outside this change: on 2026-12-13, 1033 frames (23:06–04:31) have no WCS. Almost every solve from 21:31 to 00:57 failed, with 2500–5000 stars detected, and late frames (after 04:35) fade to under 1300 stars (dawn). This is the worst night; the facet solve (change `ffff-fisheye-facets`, use B) is the planned remedy. A new master run of 2026-12-14 has not been made yet; its radiant check is still open.

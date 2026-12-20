## Context

All Siril-dependent behavior was written from documentation and tested only in a dry run without Siril (18 unit tests).

## Goals / Non-Goals

**Goals:** confirm or correct each assumption with real data and record results, for all tools (PPPP, DDDD, SSSS, Siril deployment).

**Non-Goals:** new features. A check that shows a needed code change leads to a new change (or a task in the owning open change), not to code in this one; the only exception is the Python undistortion fallback below.

## Decisions

- **One collecting change.** All real-data checks live here, grouped by tool. Feature changes are archived once their code and unit tests are done; their real-data check moves here with a note `→ moved to real-data-verification X.Y` in the source change.
- **Measured values only.** Results are recorded with date, data set and the measured numbers. Nothing is reported as verified that was not run.
- **Originals are never touched.** Runs read originals and write only into the tools' output folders or a scratch copy.
- **Verify in pipeline order** (distortion → stack → solve → background → SPCC → StarNet → Hugin), since later steps depend on earlier ones.
- **Keep the Python undistortion fallback** designed in advance so a negative `-disto` result does not block the project.

## Risks / Trade-offs

- A negative result on `-disto` with `.wcs` would add significant processing time via the fallback.
- Findings may require changes in `siril_cmds`.

## Open Questions

- Does Siril accept the generated `.wcs`?
- Do `-2pass` and drizzle work with `-disto`?

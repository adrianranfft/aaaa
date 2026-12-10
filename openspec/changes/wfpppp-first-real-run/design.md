## Context

All Siril-dependent behavior was written from documentation and tested only in a dry run without Siril (18 unit tests).

## Goals / Non-Goals

**Goals:** confirm or correct each assumption with real data and record results.

**Non-Goals:** new features.

## Decisions

- **Verify in pipeline order** (distortion → stack → solve → background → SPCC → StarNet → Hugin), since later steps depend on earlier ones.
- **Keep the Python undistortion fallback** designed in advance so a negative `-disto` result does not block the project.

## Risks / Trade-offs

- A negative result on `-disto` with `.wcs` would add significant processing time via the fallback.
- Findings may require changes in `siril_cmds`.

## Open Questions

- Does Siril accept the generated `.wcs`?
- Do `-2pass` and drizzle work with `-disto`?

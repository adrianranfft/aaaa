## Context

Open questions come from `rename-tools-pppp-ssss`, `evaluate-osc-siril-scripts`, `review-wcs2pto-and-split`, `wfpppp-project-pipeline`, `wfpppp-stage2-extensions` and from the discussion on 2026-12-10. The recommendations below are proposals, not decisions.

## Goals / Non-Goals

**Goals:** one list, one decision per question, nothing decided implicitly.

**Non-Goals:** implementing the decisions (done in the owning changes).

## Decision table

| # | Question | Options | Recommendation (proposal) | Owner | Blocks |
|---|---|---|---|---|---|
| 1 | Name of the lens profile tool (four identical letters) | LLLL "Lens Lookup & Lab Library" · DDDD "Distortion Dossier & Data Depot" · other | DDDD (describes the content: distortion profiles) | `rename-tools-pppp-ssss` | launcher name, folder `dddd/`, rules table |
| 2 | How does the Lights Solver get its WCS? | blind-solve frame 1 each run (current script) · use a stored lens `.wcs` (as intended) · both | use the stored lens profile, blind solve only as fallback | `evaluate-osc-siril-scripts` | decision on the scripts |
| 3 | Is a lights-only quick tool still wanted next to PPPP? | keep as standalone · absorb into PPPP as "quick run" · retire | absorb into PPPP; keep the `.ssf` as reference in `archive/` | `evaluate-osc-siril-scripts` | archive/ cleanup |
| 4 | Which script settings does PPPP adopt? | `-nocrop` · `mirrorx -bottomup` before stack solve · `-rgb_equal` · SIP order 3 vs 4 | decide each after reading PPPP's generated commands; test on real data | `evaluate-osc-siril-scripts`, `wfpppp-first-real-run` | stack/solve parameters |
| 5 | Keep `wcs2pto` as a standalone tool (dialog + CLI)? | keep with launcher · keep as CLI only · drop (PPPP contains it) | CLI only, from the same code as PPPP | `review-wcs2pto-and-split` | archive/ cleanup, new launcher name (must follow the naming rule) |
| 6 | Merge the duplicated star detection (`stars.py` vs `wcs2pto`) and the Hipparcos query (stars, TTTT)? | merge into `aaaa_common/` · keep separate | merge, with a regression test | `review-wcs2pto-and-split` | refactoring tasks |
| 7 | Star glow / StarBeautifier step: per panel or only on the panorama? | per panel · panorama only | panorama only (avoids brightness mismatch between panels) | `wfpppp-stage2-extensions` | Stage 2 star processing |
| 8 | Position of GraXpert denoising | between 600 and 700 · after export · on panorama only | between 600 and 700, switchable | `wfpppp-stage2-extensions` | Stage 2 |
| 9 | Optional hub window "AAAA" listing all tools | build later · do not build | later, only if the Siril menu proves confusing | new (this change) | nothing |
| 10 | Package name `aaaa_common/` may clash with other packages named `common` | keep · rename to `aaaa_common/` | keep, revisit if a clash shows up in Siril | `rename-tools-pppp-ssss` | nothing |
| 11 | Handling of partially renamed projects (early 0.2.0) | detect and migrate · ignore | detect and migrate | `wfpppp-project-pipeline` | task 1.5 |
| 12 | Rename documents and changes that still carry WFPPPP in their names (`specs/WFPPPP-Anforderungen.md`, `specs/Chat-Export-WFPPPP.md`, `wfpppp-*` changes) | rename now · keep as history | keep file names, add a note (done for the requirements doc) | this change | nothing |
| 13 | Old zip files in the project root (`... WFPPPP 0.2.0.zip`, `... vor Umbenennung 2026-12-10.zip`) and the old `panelstack.zip` mentioned in the chat export | keep · delete · move to a backup folder outside the project | keep until the first successful real run, then delete | this change | nothing |
| 14 | Does Siril show the long launcher names as expected? | verify in Siril | verify at first load | `wfpppp-first-real-run` | nothing |

## Decisions

- Every question is decided by the user, one at a time or in groups; the answer is written into the owner change in the same session.

### Decided (2026-12-10, by the user)

| # | Decision | Recorded in |
|---|---|---|
| 1 | Lens tool is called **DDDD** ("Distortion Dossier & Data Depot"); folder `dddd/`, launcher `DDDD_Distortion_Dossier_Data_Depot.py` | change `rename-dddd-and-aaaa-common` |
| 9 | A hub window is built, as its own change; named **AAAA** ("Adrian's Awesome Astro Apps") to follow the naming rule | change `aaaa-hub-launcher` |
| 10 | `common/` is renamed at once to `aaaa_common/` | change `rename-dddd-and-aaaa-common` |
| 13 | Both ZIP files in the project root are deleted (done after the tests passed; there is no Git repository, so no backup of the earlier state remains) | this change |
| 12 | The documents `specs/WFPPPP-Anforderungen.md`, `specs/Chat-Export-WFPPPP.md` and the `wfpppp-*` changes keep their file names (history); contents are updated | this change |
| 2 | The Lights Solver uses the stored lens profile; blind solve of frame 1 only as fallback | change `evaluate-osc-siril-scripts` |
| 3 | Both `.ssf` scripts stay as independent Siril scripts, moved to `scripts/` | change `evaluate-osc-siril-scripts` |
| 4 | `mirrorx -bottomup` and the SIP order of the stack solve are decided at the first real run; `-nocrop` and `-rgb_equal` are already PPPP defaults | change `wfpppp-first-real-run` (tasks 3.6, 3.7) |
| 5 | wcs2pto stays as its own tool **MMMM** ("Mosaic Match Marker Maker") with dialog and CLI; core code in `aaaa_common/`, UI/CLI in `mmmm/` | change `review-wcs2pto-and-split` |
| 6 | Duplicated helpers (star detection, Hipparcos query) are merged into `aaaa_common/` with a regression test | change `review-wcs2pto-and-split` |
| 7 | Star processing (TTTT) runs per panel with a preview dialog: tune on one panel, preview the others with ◀ ▶ in a popup, apply to marked/all panels, then fine-tune per panel | change `wfpppp-stage2-extensions` |
| 8 | GraXpert denoising between color (600) and export (700), switchable | change `wfpppp-stage2-extensions` |
| 11 | Early 0.2.0 projects are detected and migrated after confirmation | change `wfpppp-project-pipeline` (task 1.5) |
| 15 | (new) The four-identical-letters rule applies to Python tools only; `.ssf` scripts keep descriptive names | `.claude/rules/tool-naming.md` |

## Risks / Trade-offs

- Questions 2–4 and 5–6 block the final clean-up of `archive/`; until then the folder stays and is not imported.
- Deciding 4 without real data may need to be revised after `wfpppp-first-real-run`.

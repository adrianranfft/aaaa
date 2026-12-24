# AAAA – Adrian's Awesome Astro Apps

Python tools for Siril ≥ 1.4 with a tkinter UI (German/English): **PPPP** (Pano Panel Pre-Processor, formerly WFPPPP), **SSSS** (Shooting Star Streak Scanner, meteors), the star tool **TTTT** (Tweak The Tiny Twinklers, formerly StarBeautifier) the lens profile tool **DDDD** (Distortion Dossier & Data Depot, formerly LensProfiles) the wide-field stacking tool **WWWW** (Widefield WCS Workflow Wizard) and the fisheye facet tool **FFFF** (Fisheye Facet Flattening Facility). Code is currently still in `wfpppp/`; the restructuring is planned in the change `rename-tools-pppp-ssss`. Tests: `tests/`.

## Project rules (`.claude/rules/`)

Project guidelines live as one file per topic in `.claude/rules/` (index: `.claude/rules/README.md`). Read the relevant rule before working on its topic. When a new guideline is agreed, add it there as its own file, list it in the index and in the table below.

| Rule file | Topic |
|---|---|
| `.claude/rules/tool-naming.md` | Every tool name consists of **four identical letters** (PPPP, SSSS, ...), one letter per tool, four-word expansion |
| `.claude/rules/dropdown-keys.md` | Dropdowns work with **technical keys** (`ui_common.KeyCombo`); translated labels are never read back as data |

## OpenSpec is mandatory

Every change to behavior, features, architecture, data formats or project structure MUST go through OpenSpec **before** any code is written:

1. Create or pick a change in `openspec/changes/` (`/opsx:propose`, or `/opsx:explore` first if the idea is unclear).
2. Make sure proposal, specs, design and tasks exist and `openspec validate <change>` passes.
3. Implement via `/opsx:apply`, ticking off tasks in `tasks.md` as they are done.
4. Finish with `/opsx:archive` so the specs in `openspec/specs/` stay current.

If a request has no matching change, create one first. If code and specs disagree, update the spec through a change instead of silently diverging.

**Exempt (mini-changes, no OpenSpec needed):** typo and spelling fixes, comment/docstring wording, formatting-only edits, renaming a variable without behavior change, and similarly trivial edits with no effect on behavior or requirements. When in doubt, use OpenSpec.

## Source documents

- `specs/WFPPPP-Anforderungen.md` – requirements (German), background for the changes
- `specs/Chat-Export-WFPPPP.md` – decision history
- `openspec/config.yaml` – project context for OpenSpec

## Conventions

- Code, file/folder names, module/function names, comments and docstrings: **English**.
- UI texts: German with English translation in `i18n.py`.
- Return values `gemischt` and `leer` stay German (code and tests compare them).
- Step order is fixed (skip or repeat only); step folders use 100-spaced numbers with stable IDs.
- Siril is the compute engine; all Siril calls go through `siril_adapter`. The core must stay testable without Siril.
- Originals are never modified or deleted.
- Run the tests in `tests/` after code changes.
- Status: Stage 1/1b implemented in 0.2.0, **untested with real data**. Do not claim real-data behavior is verified.

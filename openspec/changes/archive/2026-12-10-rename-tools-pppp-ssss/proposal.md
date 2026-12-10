## Why

Tool names and folder layout have grown historically: one package `wfpppp/` holds all tools, launcher scripts exist twice (project root and inside the package) under partly outdated names (`Meteore.py`, `Objektivprofile.py`), and finished standalone tools (StarBeautifier, wcs2pto) sit in `others/`. The large stacking tool should simply be called **PPPP** (Pano Panel Pre-Processor), the meteor tool **SSSS** (Shooting Star Streak Scanner), and the layout should make clear what is a tool launcher, what is tool-specific and what is shared.

## What Changes

- **Naming guideline:** every tool name SHALL consist of four identical letters (WFPPPP → PPPP, SSSS, ...). The rule is stored in `.claude/rules/tool-naming.md` and documented in `CLAUDE.md`.
- **BREAKING** Rename WFPPPP → **PPPP** ("Pano Panel Pre-Processor") and Meteors/Meteore → **SSSS** ("Shooting Star Streak Scanner"). Because of the new naming guideline (every tool name consists of four identical letters) LensProfiles also gets such a name; it is pending (proposals: **LLLL** "Lens Lookup & Lab Library", **DDDD** "Distortion Dossier & Data Depot").
- Bring the StarBeautifier into the family under a new four-letter name: **TTTT** ("Tweak The Tiny Twinklers", decided). Two tools MUST NOT share a name.
- **New layout:** all launcher scripts live in the project root (`AAAA/`); code lives in one subfolder per tool plus one `common/` folder for shared code. The package `wfpppp/` disappears.
- Launcher file names carry the long meaning after the four letters (e.g. `PPPP_Pano_Panel_Pre_Processor.py`), because Siril lists scripts by file name.
- Remove duplicate launchers (root and package copies); exactly one launcher per tool.
- Existing projects and the user configuration keep working (compatibility read / takeover).
- Move the StarBeautifier from `others/` into its tool folder. The other files of `others/` (two `.ssf` scripts, standalone `wcs2pto.py`) move to `archive/` for now; their future is decided in `evaluate-osc-siril-scripts`, `review-wcs2pto-and-split` and `resolve-open-questions`.
- Update README, `CLAUDE.md`, `specs/WFPPPP-Anforderungen.md` and tests.

## Capabilities

### New Capabilities
- `tool-layout`: tool names, root launchers, per-tool folders, shared `common/` code, configuration location, compatibility with existing projects and config.

### Modified Capabilities

## Impact

- Code: all modules importing `wfpppp.*` (about 27 files, ~165 occurrences), `i18n.py` texts, `ui_common.APP_DIR` (`siril-wfpppp`), `project.TOOL_VERSION` / `created_with` / `saved_with`.
- Files: `WFPPPP.py`, `Meteore.py`, `Objektivprofile.py` (root and package copies), `others/*` → `archive/`, `README.md`, `tests/*`.
- Users: Siril script menu entries and script folder must be updated.
- Related changes keep their historical `wfpppp-*` names.

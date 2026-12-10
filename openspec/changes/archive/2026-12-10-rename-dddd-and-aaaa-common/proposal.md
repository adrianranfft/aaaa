## Why

Two decisions from `resolve-open-questions` change the structure defined in `tool-layout`: the lens profile tool gets its final four-identical-letters name **DDDD** ("Distortion Dossier & Data Depot", formerly LensProfiles), and the shared folder `common/` is renamed to `aaaa_common/` to avoid clashes with other Python packages named `common` in Siril's environment.

## What Changes

- **BREAKING** Lens profile tool: name DDDD, launcher `DDDD_Distortion_Dossier_Data_Depot.py` (replaces `LensProfiles.py`), folder `dddd/` (was `lensprofiles/`), module `dddd/app_dddd.py` (was `app_profiles.py`), window title "DDDD – Distortion Dossier & Data Depot", PPPP menu button "DDDD …".
- **BREAKING** Shared package `common/` → `aaaa_common/`; all imports and tests follow.
- Update README, `CLAUDE.md`, `.claude/rules/tool-naming.md`, the requirements document and the layout test.
- The folder with the profiles on disk (`profiles/`, `siril` config) is unchanged; no project or config migration needed.

## Capabilities

### New Capabilities

### Modified Capabilities
- `tool-layout`: tool names, launcher names, folder names (`dddd/`, `aaaa_common/`).

## Impact

- Code: every import of `common.*` (about 25 files) and `lensprofiles.*`, `i18n.py` entries, launcher, `tests/test_layout.py`.
- Docs: `README.md`, `CLAUDE.md`, `.claude/rules/tool-naming.md`, `specs/WFPPPP-Anforderungen.md`, text in active changes.
- Users: Siril script folder must contain the new launcher; the old `LensProfiles.py` disappears.

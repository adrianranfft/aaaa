## Context

Decisions 1 (DDDD) and 10 (`aaaa_common`) of `resolve-open-questions`. Tool folders already follow "lowercase tool name", so the lens tool folder becomes `dddd/`.

## Goals / Non-Goals

**Goals:** consistent names everywhere; no leftovers of `LensProfiles`, `lensprofiles/` or `common/`.

**Non-Goals:** behavior changes; renaming the historical change `wfpppp-lensprofiles` or the capability `lens-profiles`.

## Decisions

- **Mechanical rename with a script, then tests.** Imports are rewritten with a word-bounded replace (`from common` → `from aaaa_common`, `lensprofiles.app_profiles` → `dddd.app_dddd`).
- **Module `app_profiles` → `app_dddd`** to follow the convention `app_<tool>`.
- **UI wording:** window titles show "DDDD – Distortion Dossier & Data Depot"; the German word "Objektivprofile" stays where it names the folder or the data (e.g. "Ordner Objektivprofile").
- **Backup:** the pre-rename ZIP is kept until tests and launcher dry-runs pass, then deleted as decided in `resolve-open-questions` (#13).

## Risks / Trade-offs

- A missed import breaks a tool at runtime only → layout test, full test run and dry-run start of each launcher.
- Documents in active changes mention `common/` and `lensprofiles/` → updated by search/replace; archived changes stay as history.

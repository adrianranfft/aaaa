## Context

`wfpppp/` currently contains shared modules (`project`, `siril_adapter`, `i18n`, `ui_common`, `lensmodel`, ...), tool UIs (`app_wfpppp`, `app_meteors`, `app_profiles`, `app_background`, `app_import`) and launcher copies. The root has a second set of launchers whose content differs from the package copies, so it is unclear which is current. `others/` holds StarBeautifier (2291 lines), wcs2pto (939 lines, functionally identical to `wfpppp/wcs2pto.py`) and two `.ssf` scripts. Siril loads a script from its script folder with the script directory on `sys.path`, so root launchers can import sibling folders as packages.

## Goals / Non-Goals

**Goals:** clear tool names, one launcher per tool in the root, per-tool folders, a single `common/`, no loss of existing projects/config.

**Non-Goals:** behavior changes, new features, renaming the `wfpppp-*` OpenSpec changes or the 0.2.0 zip.

## Decisions

Target layout:

```
AAAA/
  PPPP_Pano_Panel_Pre_Processor.py  SSSS_Shooting_Star_Streak_Scanner.py  TTTT_Tweak_The_Tiny_Twinklers.py  LensProfiles.py   <- launchers only (long names = menu text in Siril)
  common/        i18n, ui_common, siril_adapter, exif, stars, imgops, profiles (store), lensmodel
  pppp/           project, siril_cmds, calib_match, autoimport, pano, app_pppp, app_import, app_background
  ssss/          meteors (core), app_ssss
  lensprofiles/  profile_fit, profile_check, app_profiles
  <startool>/    star beautifier code
  tests/  specs/  openspec/  CLAUDE.md  README.md
```

- **Launchers in root, code in folders.** Folder names are lowercase tool names; launcher file names are `<FOUR>_<Four_Words>.py` because Siril shows the file name (e.g. `PPPP_Pano_Panel_Pre_Processor.py` next to `pppp/`). A directory package takes precedence over a module of the same name when imported, so `import pppp` is unambiguous; verify on Windows.
- **No cross-tool imports.** Anything two tools need moves to `common/` (e.g. lens model and profile store are used by PPPP and LensProfiles).
- **Module assignment (from the real import graph, task 1.4):**
  - `common/`: `i18n`, `ui_common`, `siril_adapter`, `siril_cmds`, `exif`, `imgops`, `stars`, `project` (project/panel model, also read by SSSS and used by `siril_adapter` and `exif`), `profiles` (profile store, used by `project`), `lensmodel`, `profile_check` (used by `siril_adapter`).
  - `pppp/`: `app_pppp` (was `app_wfpppp`), `app_background`, `app_import`, `autoimport`, `calib_match`, `pano`, `wcs2pto` (used by `pano`).
  - `ssss/`: `meteors` (core), `app_ssss` (was `app_meteors`).
  - `lensprofiles/`: `app_profiles`, `profile_fit`.
  - `tttt/`: `star_beautifier` (was `others/StarBeautifier.py`).
- **Exception to "no cross-tool imports":** `app_pppp` opens the SSSS and lens-profile windows (`MeteorWindow`, `ProfilesWindow`) from its menu. These two imports are explicitly allowed and listed in the dependency test; no other cross-tool import is permitted.
- **Config location:** `ui_common.APP_DIR` becomes `siril-pppp`; the existing takeover logic (already used for `siril-panelstack`) is extended with `siril-wfpppp`. TTTT presets move to `siril-tttt` with takeover from `siril-starbeautifier` and the older names.
- **Project metadata:** `created_with` / `saved_with` hold only the version number, no tool name, so old projects need no change.
- **`common` as package name** can collide with other packages called `common` on `sys.path`; the launcher puts its own folder first. Revisit if Siril's Python environment shows a clash.
- **Compatibility:** read old `created_with`/`saved_with`; copy old config on first start; no folder renames inside projects.
- **Mechanical rename first, then tests.** Scripted search/replace limited to identifiers and UI texts, then run all tests.
- **Star tool name:** a separate decision; the change keeps a placeholder until confirmed.

## Risks / Trade-offs

- Missed references to `wfpppp` break imports → grep must show zero hits; run all tests and a dry-run start of each launcher.
- Users must replace the Siril script folder; old menu entries disappear.
- Two launcher sets currently differ → diff before deleting to avoid losing newer code.
- Siril may not list scripts from subfolders; only root launchers are meant to appear in the menu.

## Migration Plan

1. Diff root vs package launchers and keep the newer content.
2. Create folders, move and rename modules, update imports and texts.
3. Add config takeover and metadata compatibility.
4. Move `others/`: StarBeautifier to `tttt/`, everything else to `archive/` (interim; decisions in the related changes).
5. Run tests and dry-run starts, then update docs.
Rollback: restore the 0.2.0 zip.

## Open Questions

- Final name of the star tool (decided: TTTT).
- Name of the lens profile tool under the four-identical-letters guideline: LLLL or DDDD (working name LensProfiles until decided).
- Which launcher copy (root or package) is the current one?

## 1. Preparation

- [x] 1.1 Confirm open questions: star tool = TTTT (decided); lens profile tool keeps working name LensProfiles until LLLL/DDDD is decided (follow-up rename)
- [x] 1.1a Store the naming guideline in `.claude/rules/tool-naming.md` and document it in `CLAUDE.md`
- [x] 1.2 Diff root vs package launchers and README; root launchers and README are the newer versions (English docstrings); the package copies are older and are deleted
- [x] 1.3 Make a backup copy of the current state (`AAAA - Adrians Awesome Astro Apps - vor Umbenennung 2026-12-10.zip` in the project root, 47 files, excludes `openspec/` and `.claude/`)
- [x] 1.4 Build an import graph and assign every module to `common/` or one tool folder

## 2. Restructure

- [x] 2.1 Create `common/`, `pppp/`, `ssss/`, `lensprofiles/` and the star tool folder; move modules; fix imports
- [x] 2.2 Rename `app_wfpppp.py` → `app_pppp.py` (class `PpppApp`), `app_meteors.py` → `app_ssss.py`
- [x] 2.3 Create root launchers (initially `PPPP.py`, `SSSS.py`, `TTTT.py`, `LensProfiles.py`); delete old launchers (root and package copies)
- [x] 2.3a Rename launchers to long names `<FOUR>_<Four_Words>.py` (Siril shows file names) and add the long name to the window titles
- [x] 2.4 Replace WFPPPP/Meteore texts in `i18n.py` and docstrings with PPPP/SSSS
- [x] 2.5 Move StarBeautifier from `others/` into its tool folder and rename it
- [x] 2.6 Move the `.ssf` scripts and the standalone `wcs2pto.py` to `archive/` (interim; final decisions in `evaluate-osc-siril-scripts`, `review-wcs2pto-and-split`, `resolve-open-questions`); `others/` removed
- [x] 2.7 Add a check (test) that tool folders import only from `common/`

## 3. Compatibility

- [x] 3.1 Take over config from `siril-wfpppp` on first start
- [x] 3.2 Accept old `created_with`/`saved_with` values (they hold only the version number, no tool name, so nothing to convert)
- [x] 3.3 Test: open a project created by 0.2.0

## 4. Docs and verification

- [x] 4.1 Update `README.md`, `CLAUDE.md`, `specs/WFPPPP-Anforderungen.md` to new names and layout
- [x] 4.2 `grep` shows no remaining `wfpppp`/`WFPPPP` outside history (remaining hits: compatibility code for old config folders, tests, README/CLAUDE notes)
- [x] 4.3 Update imports in `tests/` and run all tests (26 passed, 1 skipped = Hugin `pano_trafo` not installed; new `tests/test_layout.py`, `tests/test_config.py`)
- [x] 4.4 Dry-run start of every launcher; check `import pppp` next to the PPPP launcher on Windows

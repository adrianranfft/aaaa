## 1. Verify

- [ ] 1.1 Review the complete diff `archive/wcs2pto.py` vs `pppp/wcs2pto.py`
- [ ] 1.2 Create a reference `.pto` + FITS set and store control-point output as regression baseline

## 2. Decisions (done)

- [x] 2.1 Keep standalone as tool MMMM with dialog and command line (decision #5)
- [x] 2.2 Matching core in `aaaa_common/`, UI/CLI in `mmmm/`
- [x] 2.3 Merge duplicated helpers with a regression test (decision #6)

## 3. Refactor and new tool

- [ ] 3.1 Merge `background`/`mad_sigma`/`detect_stars` with `stars.py` (behavior-compatible)
- [ ] 3.2 Split wcs2pto into focused units; move the core to `aaaa_common/`
- [ ] 3.3 Move the Hipparcos query to `aaaa_common/` and use it from TTTT
- [ ] 3.4 Create `mmmm/` with dialog and CLI and the launcher `MMMM_Mosaic_Match_Marker_Maker.py`
- [ ] 3.5 Re-run the regression baseline and `tests/test_pano.py`
- [ ] 3.6 After `rename-dddd-and-aaaa-common` is archived: delta spec for `tool-layout` (tool names, launcher, folder), `.claude/rules/tool-naming.md` (MMMM already listed), README, layout test
- [ ] 3.7 Delete `archive/wcs2pto.py` once MMMM matches the baseline; remove `archive/` if it is then empty and update the requirement "Standalone tools migrated" in `tool-layout` (from `resolve-open-questions` 2.4)

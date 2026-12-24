## 1. Confirm fallback format

- [x] 1.1 Inspect the existing legacy project records and document the selected fallback and limitations.

## 2. Prepare shared data

- [x] 2.1 Characterize Hugin output with regression tests and extract panel selection, pose, optics and canvas calculations.
- [x] 2.2 Expose matching independently of PTO writing and test ID mapping with omissions, mixed modes and asymmetric flips.

## 3. Export and integrate

- [x] 3.1 Implement legacy serialization and validation against the existing text format, including unsupported geometry and fallback diagnostics.
- [x] 3.2 Implement atomic publication, overwrite handling and cleanup. Test interrupted writes, invalid values, Unicode, cross-drive paths, missing TIFFs and zero matches.
- [x] 3.3 Add the bilingual Qt worker action and test language switching, confirmation, cancellation, reporting and unchanged Hugin behavior.

## 4. Verify and document

- [x] 4.1 Run the full tests/ suite and record results.
- [x] 4.2 Attempt native import on available builds with PPPP-Pano-1223 data. Record deviations, point counts and linear replacement results.
- [ ] 4.3 Document supported builds, manual mask handling, fallback warnings and the editable workflow. Archive only after implementation and verification.

### Verification record (2026-12-24)

- Full suite with Siril Python and the local pytest tools: 385 passed, 1 skipped, 2 Astropy FITSFixedWarning warnings. Includes Qt translation, overwrite refusal/acceptance, completion reporting, matching and Hugin regression tests.
- PPPP-Pano-1223, P01 and P02 linear 6064 × 4040 TIFFs: 972 candidate matches, 40 exported pairs, absolute paths on a different drive. No source changes.
- PTGui Trial 13.7: -createproject with the two TIFFs succeeded. Reusing the Trial project as a template also succeeded. The exported legacy file returned 1 for both -stitchnogui and -createproject with -template. No diagnostic. Alternate line endings, BOM, dummy image and earlier revision probes did not fix template loading. No GUI access due to desktop sandbox failure.
- README documents the experimental workflow. Native open/save/reopen, retained geometry, point import and stretched-to-linear swap remain unverified. Keep the change open pending native acceptance. No PTGui build is confirmed.

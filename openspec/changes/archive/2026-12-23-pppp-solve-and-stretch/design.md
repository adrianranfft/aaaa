## Context
Siril solves the undistorted stack in step 500. Step 700 used separate autostretches.
## Goals / Non-Goals
Keep full image geometry, linear files and panel order. Do not solve foreground, equalize real sky gradients or change Hugin optimization.
## Decisions
Use full frame, centered squares of 70% and 47% of short side, then four shifted squares of 47%. Shift the solved reference pixel by the FITS crop origin. Use temporary copies and validate the celestial transform. Stop on cancellation. In a multi-panel RGB export, finish prerequisites before computing a shared midtone from sampled linear data. Execute one identical Siril MTF per participating panel.
## Risks / Trade-offs
Small crops extrapolate distortion outside the solved area. Record attempts and do not claim edge precision. A global curve does not remove gradients. Single exports retain their existing behaviour.
## Verification
- 374 tests passed with Hugin on PATH, including failed solves, offset SIP transfer, cancellation and common curve tests. Three existing Astropy warnings.
- Siril 1.4.6 failed on the full RGB04 stack, solved its centred 2828-square at (1618, 606) and transferred the solution automatically. The 6064 by 4040 pixel array was identical. Smaller and shifted retries were exercised with a simulated solver.
- All eleven real RGB exports received the identical command mtf 0 0.0360480625 1. Sampled TIFF values agreed with the analytical curve to within one 16-bit count. Both Hugin project copies were rendered at reduced size. No new photometric matching or meteor distortion calibration was applied.

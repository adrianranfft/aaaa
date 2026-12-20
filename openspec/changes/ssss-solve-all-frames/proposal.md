## Why

The registered meteor master, the radiant assignment and the minimum length in degrees need a WCS for every frame with a trail. Today only the hit frames are solved and unsolvable ones get the time-shifted WCS of the nearest solved frame; a camera that was moved in between is only caught when the pointing jumps by more than 2° (without roll). On a fixed tripod one solution per camera setup is enough – shifted by the sidereal rotation it is exact for every frame of that setup – but only if every change of the setup is found.

## What Changes

- **Star pattern per frame during detection** (RAW batch run): the star positions of each converted frame (4×4-binned, brightest stars) and its time are stored in the batch state. Consecutive frames are compared afterwards: a fixed camera moves the pattern only by the slow sidereal drift; a sudden different shift marks a **setup change candidate**, too few stars marks a frame as **cloudy**. No plate solve is needed for this.
- **Solve plan with three modes** (new option in the SSSS window, "Plate-Solve"):
  - **Prüfbilder** (default): anchor frames every 15 minutes or 50 frames, whichever comes first – in each window the frame with the most stars; if it does not solve, the next best. Consecutive anchors are compared by their full pose (time-shifted WCS of one anchor against the other at centre and edge points, roll included: centre within 0.05°, roll within 0.25°). Disagreement or a pattern candidate between them starts a binary search (middle frame, nearest solvable frame, halving) until the first frame of the new setup is found.
  - **Alle Bilder einzeln**: every frame is solved; frames that do not solve take the time-shifted WCS of a solved neighbour of the same setup.
  - **Nur Trefferbilder**: previous behaviour.
- Every frame gets a WCS from a solved frame **of its own setup** only; frames whose setup cannot be determined (e.g. a cloudy stretch around a change) get none and are logged.
- A local mean pose (median of the solved frames of the same setup within ±30 min) used for every frame: single crop solves scatter by up to 0.2° in roll, and mounts creep slowly over a night.
- Result per frame in `sky/frames.json` (WCS, solved or derived from which frame, setup number); used by the registered master and the radiant assignment.
- Frame times: from the star pattern, else EXIF `DateTimeOriginal`, else FITS `DATE-OBS`.

## Capabilities

### New Capabilities
- `ssss-solve-all-frames`: star patterns during detection, setup segmentation, solve plan (anchors with binary search, all frames, hit frames only), per-frame WCS.

### Modified Capabilities

## Impact

- `ssss/meteors.py` (pattern in `detect_one`/`detect_files`), `ssss/parallel.py` (worker returns the pattern), `ssss/raw_batch.py` (patterns in the state), new `ssss/solve_plan.py`, `ssss/sky_master.py` (plan in `sky_master`, `frame_wcs_map`), `ssss/app_ssss.py` (option), `aaaa_common/i18n.py`, tests.
- Builds on `ssss-fisheye-solve` (single-frame solver, cache).
- Batches detected before this change have no patterns: their frames are planned without pattern candidates (anchors and pose comparison only); a log line says so.
- Not verified on real data yet.

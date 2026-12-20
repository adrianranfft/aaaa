## Why

Manual lenses (here an 11 mm fisheye on the Z7II) store the camera's non-CPU lens setting in the RAW (20 mm), so every tool derives a wrong plate scale and plate solving fails. The originals must not be changed. The correct lens data has to live next to the images, readable by every AAAA tool, and measured values (scale, projection) should be kept so that later runs do not have to search again.

## What Changes

- New lens file `aaaa_lens.json` in an image folder (next to the RAWs or FITS). It holds user values (focal length, projection, lens name) and measured values (plate scale at the image centre, projection, source frame, date).
- New module `aaaa_common/lens_sidecar.py`: read, effective values (user before measured), write user values, record measured values. Originals are never touched; only this file is created or updated.
- SSSS: the plate scale for detection uses the lens file (user focal length, else measured scale) before FITS header / EXIF.
- SSSS UI: fields "Brennweite (mm, 0 = auto)" and "Projektion (auto / normal / Fisheye)" for the input folder. They are loaded when the folder changes and written to the lens file when a run starts.

## Capabilities

### New Capabilities
- `lens-sidecar`: per-folder lens file with user and measured lens data, and its use for the SSSS plate scale.

### Modified Capabilities

## Impact

- New: `aaaa_common/lens_sidecar.py`, `tests/test_lens_sidecar.py`.
- Changed: `ssss/meteors.py` (`plate_scale`), `ssss/app_ssss.py` (fields, load/save), `aaaa_common/i18n.py`.
- Used by `ssss-fisheye-solve` (scale hint, projection, recording measured values). PPPP can use it later.

## 1. Lens file module

- [x] 1.1 `aaaa_common/lens_sidecar.py`: `read`, `effective`, `scale_for`, `set_user`, `record_measured` (atomic write, errors tolerated)
- [x] 1.2 Tests `tests/test_lens_sidecar.py` (missing file, user over measured, scale from focal, measured keeps user values)

- [x] 1.3 `lens` holds a DDDD lens id/name; `measured.zpn_c3` (for `ssss-fisheye-solve`)

## 2. SSSS detection

- [x] 2.1 `meteors.plate_scale` uses the lens file of the reference image folder before header/EXIF
- [x] 2.2 Test: EXIF/header 20 mm corrected by lens file

## 3. SSSS UI

- [x] 3.1 Fields "Brennweite (mm, 0 = auto)" and "Projektion" with tooltips in the meteor master row
- [x] 3.2 Load on input-folder change, write at start of detection and meteor master
- [x] 3.3 English texts in `aaaa_common/i18n.py`

## 4. Check

- [x] 4.1 Run the whole test suite

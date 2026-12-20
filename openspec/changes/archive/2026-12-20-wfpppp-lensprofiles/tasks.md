## 1. Equipment and storage (implemented in 0.2.0 per spec, not yet verified with real data)

- [x] 1.1 Equipment model (cameras, lenses, filters, SPCC fields) in `profiles`
- [x] 1.2 Read equipment from FITS header / libraw / EXIF (`exif`)
- [x] 1.3 `profiles` folder with `equipment.json`, per-profile folders, `_archive`, configurable path

## 2. Measurement

- [x] 2.1 Radial/tangential lens model (`lensmodel`)
- [x] 2.2 Joint multi-image fit (`profile_fit`), SIP `.wcs` and Hugin a/b/c output
- [x] 2.3 Quality metrics: coverage, residual, edge correction (`profile_check`)
- [x] 2.4 Import of existing `.wcs`

## 3. UI

- [x] 3.1 Overview by camera with statuses, "+ Kombination", "Aus Liste entfernen" (`app_profiles`)
- [x] 3.2 Tooltips on all fields, DE/EN via `i18n`

## 4. Verification

- [x] 4.1 Measure a real profile (Viltrox 16 mm, zenith images) and check residual/coverage → moved to `real-data-verification` 4.1
- [x] 4.2 Verify profile transfer to another machine (copy `profiles` folder) → moved to `real-data-verification` 4.2

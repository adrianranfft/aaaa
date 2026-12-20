## 1. Panel configuration (implemented in 0.2.0 per spec, unverified with real data)

- [x] 1.1 Panel model and UI (mode, folders, profile, filter, channel)
- [x] 1.2 Calibration sets per folder with EXIF proposal and apply-to-marked
- [x] 1.3 Mixed camera/lens warning, close-focus hint
- [x] 1.4 Foreground references "Farbe von" / "Position wie"
- [x] 1.5 Narrowband auto-settings
- [x] 1.6 NEF/TIFF rules, "TIFF ist linear"
- [x] 1.7 Multi-night folders in one panel

## 2. Auto import

- [x] 2.1 Night folder scan, grouping by EXIF and time gaps (`autoimport`)
- [x] 2.2 Quick solve and object/constellation naming
- [x] 2.3 Editable preview (`app_import`), panel/calibration creation
- [x] 2.4 Link folders in `000_import`

## 3. Verification

- [x] 3.1 Unit tests (`tests/test_autoimport.py`, `tests/test_calib_match.py`)
- [x] 3.2 Run import on a real night folder and tune time-gap thresholds → moved to `real-data-verification` 3.10

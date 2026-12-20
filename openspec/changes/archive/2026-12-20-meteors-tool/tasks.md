## 1. Core (implemented in 0.2.0 per spec, unverified with real data)

- [x] 1.1 Input handling for panels and folders
- [x] 1.2 Difference detection with star/foreground masking
- [x] 1.3 Principal-axis streak detection, dashed-streak merging
- [x] 1.4 Classification and radiant assignment via WCS
- [x] 1.5 Meteor master per panel (maximum), stack-cropped variant, TIFF

## 2. UI

- [x] 2.1 Thresholds per lens/ISO with preview (`app_meteors`)
- [x] 2.2 Result list, editing, CSV export

## 3. Verification

- [x] 3.1 Unit tests (`tests/test_meteors.py`)
- [x] 3.2 Run on a real Geminid series and tune thresholds → moved to `real-data-verification` 6.1
- [x] 3.3 Measure memory and runtime at 2000–3000 frames → moved to `real-data-verification` 6.2

## 1. Background removal (implemented in 0.2.0 per spec, unverified)

- [x] 1.1 Methods polynomial / RBF / GraXpert
- [x] 1.2 Dialog with preview, navigation, parameter sets, apply scopes (`app_background`)
- [x] 1.3 Automatic sky mask from star density, click correction, `sky_mask.json`
- [x] 1.4 Final removal on panorama entry in dialog

## 2. Color calibration

- [x] 2.1 SPCC step with equipment-derived sensor/filter, Gaia catalog, white reference
- [x] 2.2 Store factors and transfer to foreground panels
- [x] 2.3 Narrowband color-only path

## 3. Verification

- [x] 3.1 Verify `set_bgsamples` orientation and `subsky -existing` → moved to `real-data-verification` 3.1
- [x] 3.2 Verify SPCC names for Z5 astromod and CLS-CCD, local Gaia catalog → moved to `real-data-verification` 3.2

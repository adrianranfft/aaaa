## 1. Model

- [x] 1.1 `LensModel`: projection `fisheye` (equidistant + radial/tangential), `pix_to_vec`, visibility up to 100°
- [x] 1.2 `init_from_wcs` with model rays for both projections
- [x] 1.3 `zpn_wcs(model, R)`: exact for fisheye, fitted for rectilinear, numeric CD; error returned

## 2. Shared crop solver

- [x] 2.1 `aaaa_common/crop_solve.py`: binning, crop boxes, crop↔frame, Siril crop solve with hint/blind, flip guard, `local_solution`
- [x] 2.2 SSSS imports it (no behaviour change)

## 3. Measurement and storage

- [x] 3.1 `fit_profile(projection=…)`: central start region, passes with growing reach and terms for fisheye
- [x] 3.2 Fisheye frame preparation (convert, centre crop solve, ARC start WCS)
- [x] 3.3 `profile_quality`/`save_profile` without SIP/Hugin for fisheye; catalogue cone up to 180°
- [x] 3.4 `profiles.default_store_root()`
- [x] 3.5 PPPP `pano.py` skips Hugin parameters of fisheye profiles

## 4. DDDD UI

- [x] 4.1 Fisheye lenses in the new-profile form; measurement path by lens kind; result "—" for SIP/Hugin
- [x] 4.2 English texts in `i18n.py`

## 5. Tests

- [x] 5.1 Ray round trip, rectilinear unchanged, ZPN vs model (fisheye, rectilinear, parity −1)
- [x] 5.2 Synthetic fisheye fit; save without SIP; default store root
- [x] 5.3 Run the whole test suite

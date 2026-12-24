# dddd-fisheye-profiles Specification

## Purpose
TBD - created by archiving change dddd-fisheye-profiles. Update Purpose after archive.
## Requirements
### Requirement: Fisheye lens model
`LensModel` SHALL support the projection `fisheye`: a camera ray at angle ψ from the optical axis maps to ideal normalised coordinates of length ψ (equidistant), followed by the same radial (k1–k3) and tangential distortion as rectilinear profiles. Rays up to 100° from the axis SHALL be projectable. The model SHALL also map pixels back to camera rays for both projections.

#### Scenario: Ray round trip
- **WHEN** a fisheye model with k1 = −0.04 maps rays at 0°, 45° and 85° from the axis to pixels and back
- **THEN** the rays agree within 1e-6 rad

#### Scenario: Rectilinear unchanged
- **WHEN** a rectilinear profile from before this change is loaded
- **THEN** its pixel predictions are identical to before

### Requirement: ZPN WCS from a profile
Given a profile model and a camera rotation, the system SHALL build a FITS WCS with projection `ZPN`, the reference pixel at the principal point and the reference value at the sky direction of the optical axis. For fisheye models the polynomial SHALL be exact (PV2_1 = 1, PV2_3 = k1, PV2_5 = k2, PV2_7 = k3); for rectilinear models it SHALL be fitted up to the corner angle and the fit error in pixels SHALL be returned.

#### Scenario: Fisheye WCS matches the model
- **WHEN** a fisheye model of 8256 × 5504 px with f = 3270 px and k1 = −0.04 is turned into a WCS for some rotation
- **THEN** the WCS and the model give the same pixel for sky points up to the image corners within 0.05 px

#### Scenario: Rectilinear WCS matches the model
- **WHEN** a rectilinear 16 mm model with barrel distortion is turned into a WCS
- **THEN** the reported fit error and the actual difference at the corners are below 0.2 px

#### Scenario: Mirrored images
- **WHEN** the model has parity −1
- **THEN** the WCS still matches the model within the same tolerance

### Requirement: Fisheye measurement in DDDD
The DDDD new-profile form SHALL list fisheye lenses. For a fisheye lens, NEF/TIFF frames SHALL be converted with Siril and solved on a 2×2-binned centre crop; the measurement SHALL start from the centre and widen the matched area and the radial terms over several passes. The result SHALL show focal length, centre, residuals and coverage, and "—" for SIP and Hugin.

#### Scenario: Synthetic fisheye frames
- **WHEN** star positions of three frames are generated with a fisheye model (2000 × 1300 px, f = 800 px, k1 = −0.04, centre offset 3/−2 px) and the start WCS is equidistant around the image centre with 1 % scale error
- **THEN** the fit recovers f within 0.5 % and the RMS residual is below 0.5 px

### Requirement: Fisheye profile storage
A fisheye profile SHALL be saved with its model and quality but without `distortion.wcs`. Its status SHALL be determined like a rectilinear profile (size, coverage). PPPP SHALL NOT derive Hugin parameters from a fisheye profile and SHALL log that.

#### Scenario: Save without SIP
- **WHEN** a fisheye profile is saved
- **THEN** the profile folder holds `profil.json` with projection `fisheye` and no `distortion.wcs`

### Requirement: Shared profile store location
Tools SHALL find the profile store through one function: the configured `profile_root`, else the folder `profiles` in the project root.

#### Scenario: No configuration
- **WHEN** no `profile_root` is configured
- **THEN** the store root is `<project root>/profiles`

### Requirement: Lens type selection
DDDD SHALL offer only rectilinear and fisheye in a non-editable localized lens type dropdown.

#### Scenario: New lens
- **WHEN** a user adds a lens
- **THEN** rectilinear is selected by default

#### Scenario: Edit lens
- **WHEN** a user edits a lens
- **THEN** the saved type is selected and saving writes the selected technical key

### Requirement: SPCC filter selection
DDDD SHALL provide a read-only SPCC dropdown using installed Siril OSC filter names.
#### Scenario: Choose a filter
- **WHEN** a user adds or edits a filter
- **THEN** the list offers the Siril default and available OSC filters without camera LPFs
- **AND** an unavailable saved name remains selectable


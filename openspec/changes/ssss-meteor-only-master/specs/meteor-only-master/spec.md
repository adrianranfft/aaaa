## ADDED Requirements

### Requirement: Content setting of the registered master
The registered master SHALL have a content setting with the technical keys `composite`, `meteors` and `both`; the default SHALL be `composite`. It SHALL be offered as a `KeyCombo` in step 4 and SHALL be disabled for the unregistered master.
- `composite`: the master SHALL be built exactly as before this change.
- `meteors`: only the meteor-only file SHALL be written.
- `both`: the composite and the meteor-only file SHALL be written from the same run (one solve, one choice of reference, same trails).

#### Scenario: Default unchanged
- **WHEN** the content is `composite`
- **THEN** the master files are the same as before this change and no meteor-only file is written

#### Scenario: Both from one run
- **WHEN** the content is `both`
- **THEN** the composite and the meteor-only file are written, the frames are plate-solved once, and both files carry the same WCS

#### Scenario: English interface
- **WHEN** the interface is English and the user picks the translated label for meteors only
- **THEN** the key `meteors` is used and stored, not the label

### Requirement: Clean meteor layer
For each selected trail, SSSS SHALL build a clean layer from its difference crop before warping:
- the local background SHALL be removed per channel by a robust plane fitted to the crop outside the trail, ignoring star residues;
- the result SHALL be multiplied by a smooth gate that depends only on the position along the trail and the distance from it: per section along the trail the median cross profile gives the visible half width and the strength; the gate SHALL fall continuously to 0 just beyond the visible half width and SHALL be 0 for sections without significant trail signal. Single pixels (noise, star residues) SHALL not open the gate off the trail;
- the result SHALL be multiplied by a smooth geometric envelope around the trail segment that is 1 near the trail and falls continuously to 0 at its outer radius, also beyond both trail ends;
- negative values SHALL become 0.

Outside the envelope the layer SHALL be exactly 0.0. The layer SHALL have no step: values near the outer edge of the envelope SHALL be close to 0 and SHALL fall off continuously, not in a ring or a band.

#### Scenario: Exact black outside
- **WHEN** a synthetic trail with noise, a background offset and a sky gradient is processed
- **THEN** every pixel outside the envelope is exactly 0.0

#### Scenario: No noise band and no hard edge
- **WHEN** a synthetic trail with Gaussian noise is processed
- **THEN** the mean of the layer in the fall-off band of the envelope (between its inner and outer radius) is at most 0.2 noise sigma, and the outer 2 px of the envelope hold no value above 0.5 noise sigma

#### Scenario: Background offset removed
- **WHEN** the difference crop has a constant offset of 5 noise sigmas and a linear gradient
- **THEN** the layer beside the trail is near 0, as without offset and gradient

#### Scenario: Meteor kept
- **WHEN** a synthetic trail with a peak of 20 noise sigmas is processed
- **THEN** the integrated flux of the layer is within 10 % of the true trail flux, and the trail peak is not reduced by more than 5 %

#### Scenario: Point residue suppressed
- **WHEN** a star residue (point source, 10 noise sigmas) lies inside the envelope but beyond the trail's visible width
- **THEN** its flux in the layer is below 10 % of its flux in the crop

### Requirement: Smooth combining in the reference geometry
The clean layers SHALL be warped into the reference geometry with bilinear interpolation and value 0 outside the crop, and combined by maximum. The foreground mode SHALL apply to the combined layer: `keep` unchanged, `clip` multiplied by the soft reference sky mask, `fill` multiplied by the coverage of the filled sky. Pixels not reached by any warped trail SHALL be exactly 0.0.

#### Scenario: Black stays black after warping
- **WHEN** clean layers are warped and combined into the reference geometry
- **THEN** every pixel farther than 2 px from every warped envelope is exactly 0.0

#### Scenario: Trail behind the foreground
- **WHEN** the foreground mode is `clip` and a trail lands partly on the reference foreground
- **THEN** its part over the foreground is not visible in the meteor-only file, with the soft edge of the sky mask, and its part over the sky stays

### Requirement: Meteor-only output file
The meteor-only file SHALL have the size of the reference frame, the reference WCS including SIP terms, and the master header of the composite, plus `LAYER = 'meteors'` and a HISTORY line that the background is black. It SHALL be named `<stem>_meteors` with the stem of the master (automatic or user name) and SHALL be written as FIT and/or TIF according to the master's format and depth settings. Its background SHALL be exactly 0 in the FIT (float32) and in the TIF. It SHALL not get a sky image, a sky mask PNG or an alpha channel. The overwrite check of the master SHALL include the meteor-only file.

#### Scenario: WCS for registration
- **WHEN** the meteor-only FIT is opened in Siril or read with astropy
- **THEN** it carries the same WCS as the composite and the reference frame, and a pixel of a trail maps to the same sky position as in the composite

#### Scenario: Black in the TIF
- **WHEN** the TIF is written with 16 bit
- **THEN** pixels without meteor are exactly 0

#### Scenario: Log
- **WHEN** a meteor-only file is written
- **THEN** the log names the file and the number of trails in it

### Requirement: Stretch of the meteor-only TIF
The meteor-only TIF SHALL have a stretch setting with the technical keys `linear` and `asinh`; the default SHALL be `linear`. It SHALL be offered as a `KeyCombo` in step 4, enabled only when the content writes a meteor-only file.
- `linear`: the TIF SHALL be written like the composite TIF (no stretch).
- `asinh`: the layer SHALL be normalised by a robust high value of its non-zero pixels (99.5th percentile of the luminance) and mapped by `asinh(k·x) / asinh(k)` with a fixed strength `k`, then clipped to 1. The curve SHALL have f(0) = 0 and SHALL be continuous and rising; there SHALL be no black point or shadow clipping.
The meteor-only FIT SHALL always stay linear. The composite TIF SHALL not be affected. The TIF SHALL be marked as stretched in the log.

#### Scenario: Black stays black when stretched
- **WHEN** the meteor-only TIF is written with `asinh`
- **THEN** every pixel that is 0 in the layer is exactly 0 in the TIF

#### Scenario: Soft edge stays soft
- **WHEN** the layer falls continuously to 0 at the envelope edge and is stretched with `asinh`
- **THEN** the stretched values also fall continuously to 0, with no pixel jumping from 0 to a visible value between neighbours where the linear layer did not

#### Scenario: FIT stays linear
- **WHEN** the stretch is `asinh`
- **THEN** the meteor-only FIT holds the same linear values as with `linear`

### Requirement: Content setting in the SSSS project
The SSSS project SHALL store the content key and the TIF stretch key in its master settings. An older project without them, or with invalid values, SHALL load as `composite` and `linear`.

#### Scenario: Older project
- **WHEN** a project without the content setting is opened
- **THEN** the content is `composite` and the TIF stretch is `linear`

#### Scenario: Round trip
- **WHEN** the content `both` is saved and the project is opened again
- **THEN** the content is `both`

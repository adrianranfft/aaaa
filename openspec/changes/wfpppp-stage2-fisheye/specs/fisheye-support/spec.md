## ADDED Requirements

### Requirement: Fisheye lens model
LensProfiles SHALL fit a dedicated fisheye model from multi-image calibration for ~180° lenses.

#### Scenario: Fisheye profile
- **WHEN** images from an 11 mm fisheye are measured
- **THEN** a fisheye profile is stored with quality metrics

### Requirement: Reprojection before stacking
For fisheye profiles the pipeline SHALL reproject frames with its own algorithm before stacking and MUST NOT rely on Siril `-disto`.

#### Scenario: Fisheye panel
- **WHEN** a panel uses a fisheye profile
- **THEN** frames are reprojected before registration and stacking

### Requirement: Hugin parameters for fisheye
The Hugin export SHALL describe fisheye panels with the matching lens type and parameters.

#### Scenario: Export
- **WHEN** a fisheye panel is written to `.pto`
- **THEN** its lens projection is fisheye, not rectilinear

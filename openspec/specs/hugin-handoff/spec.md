# hugin-handoff Specification

## Purpose
TBD - created by archiving change wfpppp-export-hugin. Update Purpose after archive.
## Requirements
### Requirement: Complete project generation
Step 900 SHALL generate a complete Hugin `.pto` (plus `<Projekt>_kontrollpunkte.pto`) in `900_panorama/`.

#### Scenario: Open in Hugin
- **WHEN** the generated `.pto` is opened
- **THEN** all panels are placed and control points are present

### Requirement: Sky panel geometry
For sky panels the `.pto` SHALL use undistorted images (a=b=c=0). Field of view and start position (yaw, pitch, roll) SHALL come from the WCS, with the mean viewing direction as reference and celestial north pole as "up". The horizon is aligned by the user in Hugin.

#### Scenario: Distortion parameters
- **WHEN** a sky panel is written
- **THEN** a, b, c are zero

### Requirement: Foreground panel geometry
For foreground panels the `.pto` SHALL use lens parameters a/b/c, field of view and shift from the profile, and the start position of the sky panel named in "Position wie".

#### Scenario: Position reference
- **WHEN** "Position wie" names a sky panel
- **THEN** the foreground start position equals that panel's

### Requirement: Control points and masks
Control points SHALL be derived from stars (`wcs2pto`, built in), with sky masks written as `_mask.png`.

#### Scenario: Masks present
- **WHEN** a panel has a sky mask
- **THEN** the corresponding `_mask.png` is written for Hugin

### Requirement: Recommended workflow
The tool SHALL support first working with stretched TIFFs in Hugin and then swapping to the linear TIFFs.

#### Scenario: Swap
- **WHEN** the user swaps to linear TIFFs
- **THEN** geometry stays valid because both share the same geometry


## ADDED Requirements

### Requirement: Independent legacy export
PPPP SHALL offer "PTGui-Projekt erzeugen" / "Create PTGui project" in step 900 alongside Hugin, writing a single editable UTF-8 legacy text project to `900_panorama/<safe-project>.pts` without invoking PTGui or changing Hugin files.

#### Scenario: Successful export
- **WHEN** a user selects PTGui with eligible panels
- **THEN** PPPP reports the output path, target format revision, image and point counts and any warnings

#### Scenario: Repeat export
- **WHEN** the target already exists
- **THEN** PPPP requires explicit replacement confirmation and preserves the prior file on cancellation or failure

### Requirement: Image identity and geometry
PPPP SHALL include readable completed TIFF exports in panel order, preferring stretch over linear, resolve paths from the project directory, and preserve dimensions, orientation, WCS pose, lens geometry and panorama projection according to the legacy format mapping.

#### Scenario: Filtered panels
- **WHEN** an intermediate panel lacks a usable export
- **THEN** PPPP identifies the omission and rebuilds all image references, failing without output if no images remain

#### Scenario: Mixed panels
- **WHEN** sky and foreground are combined
- **THEN** solved undistorted sky uses zero distortion and WCS field of view, while foreground inherits only its referenced sky pose and uses its own profile

#### Scenario: Missing geometry
- **WHEN** WCS, position reference or profile is missing
- **THEN** PPPP identifies each affected panel and reports the fallback values from the design

#### Scenario: Unsupported conversion
- **WHEN** a supplied lens model or selected projection has no verified conversion
- **THEN** PPPP identifies the unsupported setting and leaves the target untouched

### Requirement: Star correspondences
PPPP SHALL embed accepted sky matches as native normal point pairs at TIFF subpixel positions, preserving endpoint identity and excluding invalid pairs with diagnostics.

#### Scenario: Mixed order and orientation
- **WHEN** foreground precedes two matched sky images with different vertical flip states
- **THEN** the pair refers to those sky images with each flip applied exactly once

#### Scenario: No usable matches
- **WHEN** matching fails or yields no valid pairs
- **THEN** PPPP writes a geometry-only project and explicitly reports zero points and the reason

### Requirement: Legacy compatibility
PPPP SHALL identify the experimental legacy revision explicitly and document native test results before claiming version support.

#### Scenario: Legacy syntax
- **WHEN** a project is written
- **THEN** the text contains the PTGui header, canvas, image references, lens and pose records and zero-based control points where available

#### Scenario: Invalid serialization
- **WHEN** geometry contains nonfinite values or a filename cannot be quoted safely
- **THEN** validation prevents publication and reports the cause

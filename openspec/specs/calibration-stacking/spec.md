# calibration-stacking Specification

## Purpose
TBD - created by archiving change wfpppp-stacking. Update Purpose after archive.
## Requirements
### Requirement: Calibration
The system SHALL calibrate lights with raw-frame or master calibration sets and apply cosmetic correction via the master dark with adjustable cold/hot pixel sigma. A master SHALL be computed only once.

#### Scenario: Master reuse
- **WHEN** two panels reference the same calibration set
- **THEN** the master is built once and reused

### Requirement: Registration with distortion profile
Registration SHALL use `-disto` with the panel's lens profile. The stack SHALL be undistorted afterwards.

#### Scenario: Undistorted stack
- **WHEN** registration runs with a profile
- **THEN** the resulting stack is undistorted and differs between panels only by a homography

### Requirement: Reference image selection
The reference SHALL be the middle image (default), the best image (Siril `-2pass` + `seqapplyreg`), or a manual image per panel.

#### Scenario: Manual reference
- **WHEN** a manual reference is set
- **THEN** registration uses it instead of the automatic choice

### Requirement: Registration and detection parameters
The system SHALL expose number of reference stars (`-maxstars`, 100–2000), minimum star pairs (`-minpairs`), transformation (default homography), interpolation, and star detection sigma, roundness, radius and relax. A "Sternerkennung testen" function SHALL show star count and coverage on the middle image.

#### Scenario: Detection test
- **WHEN** the user runs the star detection test
- **THEN** star count and coverage are displayed for the middle frame

### Requirement: Drizzle
Drizzle SHALL be optional and off by default, support Bayer drizzle on CFA data, and allow factor and pixel fraction.

#### Scenario: Default
- **WHEN** a new panel is created
- **THEN** drizzle is off

### Requirement: Weighting, rejection and selection
Weighting SHALL be by noise (default), wFWHM, star count, or none. The system SHALL offer rejection type with sigma limits, normalization, and "only best X %".

#### Scenario: Default weighting
- **WHEN** no weighting is chosen
- **THEN** noise weighting is applied

### Requirement: Solve of the stack
The undistorted stack SHALL be solved blind with local Astrometry.net, scale derived from focal length and pixel size, using a low SIP order. A per-panel solve is a control only and reports deviation in px.

#### Scenario: Solve scale
- **WHEN** a stack is solved
- **THEN** the scale hint is computed from focal length and pixel size

### Requirement: Autocrop
After stacking the system SHALL crop edges without full coverage.

#### Scenario: Multi-night edges
- **WHEN** a multi-night stack has edges with fewer frames
- **THEN** autocrop removes them

### Requirement: Narrowband channel extraction
For Hα with a color camera the system SHALL debayer first and then use the red channel; for OIII it SHALL use green and blue.

#### Scenario: OIII
- **WHEN** an OIII filter is used
- **THEN** green and blue channels are used

### Requirement: Intermediate cleanup
Results of steps 100–300 SHALL be deleted automatically after the following step succeeds (switchable per step). "Aufräumen" SHALL show a size overview and ask first. Original files MUST NEVER be touched.

#### Scenario: Cleanup preview
- **WHEN** the user starts "Aufräumen"
- **THEN** sizes per step are listed and nothing is deleted before confirmation

### Requirement: Stack output paths
Light and master stack commands SHALL quote the entire -out option when the output path contains spaces.
#### Scenario: Project name contains a space
- **WHEN** a stack targets a project named 2026-12 Geminids
- **THEN** Siril receives one output argument including the complete path

### Requirement: Bounded stack solve retries
After an unsuccessful full-frame local solve, PPPP SHALL try two shrinking centred squares followed by four offset squares, stopping at first valid celestial solution. It SHALL preserve the full pixel array and transfer the WCS including SIP by correcting CRPIX for the crop origin. It SHALL record attempts and leave originals untouched.

#### Scenario: Centre fails
- **WHEN** only a shifted crop solves
- **THEN** the solution maps crop and corresponding full-frame points to the same sky coordinates

#### Scenario: Abort or exhaustion
- **WHEN** the user cancels or all candidates fail
- **THEN** the solve is not marked successful and cancellation stops further attempts


## ADDED Requirements

### Requirement: Mixed focal lengths and detail layers
The system SHALL support multiple nights with different focal lengths as detail layers (e.g. 85 mm) and combine layers (RGB panorama + Hα/OIII panorama).

#### Scenario: Narrowband overlay
- **WHEN** an Hα panorama exists next to an RGB panorama
- **THEN** both can be combined into one result

### Requirement: PSF weighting and local normalization
Stacking SHALL offer PSF weighting and local normalization.

#### Scenario: Selection
- **WHEN** PSF weighting is selected
- **THEN** frames are weighted by PSF instead of noise

### Requirement: PTGui and tele mosaic
The system SHALL export PTGui projects and use Siril mosaic for tele mosaics.

#### Scenario: Tele panels
- **WHEN** a project is flagged tele
- **THEN** Siril mosaic is offered instead of Hugin stitching

### Requirement: Neighbour-panel input with overlap check
Folders from neighbouring panels with large overlap SHALL be addable to a panel with an overlap check, with edge noise gradient handled and good flats recommended.

#### Scenario: Insufficient overlap
- **WHEN** the overlap check fails
- **THEN** the addition is refused or warned

### Requirement: Averaging blender
Hugin projects SHALL use an averaging blender to gain noise reduction in overlaps.

#### Scenario: Overlap noise
- **WHEN** panels overlap
- **THEN** the blender averages overlapping data

### Requirement: Panorama stacking
As a final step the system SHALL stack all single frames directly into the panorama projection with one interpolation (about 30 min to 2 h for 300–500 frames), while Hugin or PTGui remain responsible for geometry, foreground and final composition.

#### Scenario: Single interpolation
- **WHEN** panorama stacking runs
- **THEN** each frame is interpolated exactly once into the panorama projection

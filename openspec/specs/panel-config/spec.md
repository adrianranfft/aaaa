# panel-config Specification

## Purpose
TBD - created by archiving change wfpppp-panel-setup. Update Purpose after archive.
## Requirements
### Requirement: Panel definition
A panel SHALL have a name, a mode (sky or foreground), one or more light folders, a lens profile (preselected from EXIF), a filter, and a channel (RGB, red mono/in RGB, green+blue mono/in RGB).

#### Scenario: Profile preselection
- **WHEN** light folders are added
- **THEN** the lens profile matching the EXIF camera/lens/focal length is preselected

### Requirement: Calibration sets per light folder
Each light folder SHALL have one calibration set, proposed from EXIF and applicable to the current panel or to all marked panels. Sets SHALL consist of raw frames or masters; a master is computed only once.

#### Scenario: Apply to marked panels
- **WHEN** the user applies a proposed set to marked panels
- **THEN** all marked panels reference that set

### Requirement: Mixed-data warning
The system SHALL warn when a panel contains mixed camera or lens data.

#### Scenario: Two lenses
- **WHEN** a panel's folders contain images from different lenses
- **THEN** a warning is shown

### Requirement: Processing options
A panel SHALL configure color (SPCC, color only, none), background (yes/no with parameter set), sky mask (automatic, manual, none), stars (StarNet), and an optional manual reference image.

#### Scenario: Defaults for sky panel
- **WHEN** a new sky panel is created
- **THEN** color is SPCC and background uses the "mild" set

### Requirement: Foreground-only references
Foreground panels SHALL provide "Farbe von" (sky panel supplying color factors) and "Position wie" (sky panel at the same camera position, used for the Hugin start position).

#### Scenario: Foreground color
- **WHEN** "Farbe von" names a sky panel
- **THEN** the foreground panel's color step reuses that panel's factors

### Requirement: Narrowband defaults
Selecting a narrowband filter SHALL automatically set "color only" and the matching channel.

#### Scenario: Hα filter
- **WHEN** an Hα filter is chosen with a color camera
- **THEN** mode is "color only" and the red channel is used after debayering

### Requirement: Input format rules
NEF is the normal input. TIFF SHALL be allowed; developed TIFFs are not calibrated unless "TIFF ist linear" is set. NEF and TIFF MUST NOT be mixed. Image size MUST match the profile.

#### Scenario: Mixed formats
- **WHEN** a panel contains NEF and TIFF files
- **THEN** the system rejects the combination

#### Scenario: Lightroom TIFF smaller than NEF
- **WHEN** TIFF dimensions differ from the profile
- **THEN** the status shows size mismatch and a separate profile is required

### Requirement: Multi-night panels
Folders of several nights with similar framing and identical camera, lens, focal length and filter SHALL be addable to one panel (one calibration set per folder). All frames are registered to one reference and stacked; autocrop removes edges with fewer overlapping frames.

#### Scenario: Two nights
- **WHEN** two night folders are added to one panel
- **THEN** both are calibrated with their own sets and registered to a single reference


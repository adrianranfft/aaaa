# stretch-comparison Specification

## Purpose
TBD - created by archiving change pppp-ghs-comparison. Update Purpose after archive.
## Requirements
### Requirement: Offline comparison
The experiment SHALL create a new output directory with two floating point variants, four comparable previews and metrics without changing input files.
#### Scenario: RGB panel
- **WHEN** a linear FITS, stretched TIFF and manual FITS are supplied
- **THEN** the report compares them with multistage independent and color-preserving GHS using sky statistics
#### Scenario: Existing output
- **WHEN** the destination exists
- **THEN** the experiment refuses to overwrite it


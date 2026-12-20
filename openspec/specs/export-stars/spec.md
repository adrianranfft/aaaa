# export-stars Specification

## Purpose
TBD - created by archiving change wfpppp-export-hugin. Update Purpose after archive.
## Requirements
### Requirement: Export formats
Step 700 SHALL export the selected channel as linear 32-bit FIT, linear 16-bit TIFF, and an auto-stretched TIFF linked to the linear data.

#### Scenario: Export all formats
- **WHEN** step 700 completes
- **THEN** FIT, linear TIFF and stretched TIFF exist for the panel

### Requirement: Star separation
Step 800 SHALL run StarNet linearly (`-stretch`, optionally upscaled) to produce a starless layer and a star layer with identical geometry and color so they can be stretched and rendered separately in Hugin.

#### Scenario: Layers match
- **WHEN** star separation finishes
- **THEN** both layers have the same dimensions and color calibration

### Requirement: Swappable star separation
The star separation implementation SHALL be replaceable (e.g. StarXTerminator later).

#### Scenario: Alternative tool
- **WHEN** another separation tool is configured
- **THEN** the step uses it without changes elsewhere


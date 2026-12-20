# color-calibration Specification

## Purpose
TBD - created by archiving change wfpppp-background-color. Update Purpose after archive.
## Requirements
### Requirement: SPCC step
SPCC (step 600) SHALL run on the solved, linear stack after background removal, using sensor, cut filter (e.g. "Full spectrum" for modified DSLRs) and filter from the equipment database, with local or online Gaia catalog and an adjustable white reference.

#### Scenario: Astromodified camera
- **WHEN** the camera has the cut filter "Full spectrum"
- **THEN** SPCC uses that filter definition

### Requirement: Store and transfer color factors
Per-channel factors (regression before/after) SHALL be stored and transferred to foreground panels referenced via "Farbe von".

#### Scenario: Foreground transfer
- **WHEN** a foreground panel runs step 600
- **THEN** it applies the factors of its referenced sky panel

### Requirement: Narrowband color
For narrowband panels there SHALL be no SPCC, only the assigned filter color.

#### Scenario: Hα panel
- **WHEN** an Hα panel is processed
- **THEN** step 600 is omitted and red is assigned


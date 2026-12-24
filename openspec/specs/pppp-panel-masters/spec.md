# pppp-panel-masters Specification

## Purpose
Reuse completed FITS sky panels alongside raw exposures while preserving existing celestial solutions.

## Requirements
### Requirement: Reuse completed sky panels
PPPP SHALL allow a FITS master per sky panel alongside Lights panels, persist its source and automatically detect usable celestial WCS. It SHALL preserve originals and skip conversion through stacking for masters without requiring Lights or a lens profile.

#### Scenario: Solved master
- **WHEN** a master has usable celestial WCS
- **THEN** processing starts after solving with the first enabled downstream step using the master

#### Scenario: Unsolved master
- **WHEN** a master lacks usable WCS
- **THEN** solving defaults to enabled and reads the master directly

#### Scenario: Missing input
- **WHEN** a referenced master is missing or unreadable
- **THEN** validation reports a panel error

#### Scenario: Mixed project
- **WHEN** a project with Lights and masters is reopened
- **THEN** each panel retains its own processing sequence and legacy panels default to Lights


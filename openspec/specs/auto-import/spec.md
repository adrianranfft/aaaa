# auto-import Specification

## Purpose
TBD - created by archiving change wfpppp-panel-setup. Update Purpose after archive.
## Requirements
### Requirement: Night folder analysis
The importer SHALL read a night folder, derive frame types from folder names, and group lights by EXIF (camera, lens, focal length, ISO, exposure) and time gaps.

#### Scenario: Two panels in one night
- **WHEN** a time gap separates two series with identical EXIF
- **THEN** they become two groups

### Requirement: Quick solve and naming
The importer SHALL quick-solve each group and name it after the object or constellation (e.g. "Orion-Nebel", "Barnard's Loop"). A group that cannot be solved SHALL be proposed as foreground.

#### Scenario: Unsolvable group
- **WHEN** the quick solve fails
- **THEN** the group is proposed as a foreground panel

### Requirement: Editable preview
A preview SHALL let the user edit name and mode and accept or reject groups. After confirmation, panels and calibration sets SHALL be created.

#### Scenario: Accept subset
- **WHEN** the user rejects one group
- **THEN** only the accepted groups become panels

### Requirement: Link folder for partial folders
If only part of a folder is meant, the importer SHALL create a link folder under `000_import`.

#### Scenario: Partial folder
- **WHEN** a subset of a folder is selected
- **THEN** a link folder exists under `000_import` and the original is untouched


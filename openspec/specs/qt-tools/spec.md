# qt-tools Specification

## Purpose
TBD - created by archiving change qt-tools. Update Purpose after archive.
## Requirements
### Requirement: PySide6 user interfaces
All six tool starters SHALL default to PySide6 and project rules SHALL require PySide6 for future UI work.

#### Scenario: Standard launch
- **WHEN** a tool starts normally
- **THEN** it uses Qt widgets and preserves access to its existing scientific workflow

#### Scenario: Existing configuration
- **WHEN** a translated selection is made
- **THEN** its technical key remains language independent

#### Scenario: Headless imports
- **WHEN** scientific modules are imported without Qt
- **THEN** processing remains independent of the GUI

### Requirement: Visible empty checkboxes
The shared dark theme SHALL show contrasting outlines on empty checkboxes and retain visible check marks when selected.

#### Scenario: Toggle a review option
- **WHEN** a user toggles Advance after selecting or Align trails with the radiant off
- **THEN** a light outline remains visible around the empty box.

### Requirement: Interactive SSSS table columns
SSSS Review and Check SHALL support reversible header sorting and combined case-insensitive substring filters with a reset action. View operations SHALL preserve matching selected IDs and leave source data unchanged.

#### Scenario: Sort measurements
- **WHEN** a user clicks a numeric heading twice
- **THEN** values sort numerically ascending then descending with missing values last

#### Scenario: Narrow review results
- **WHEN** the user filters multiple columns
- **THEN** only rows matching every filter in the current view remain available for navigation.

### Requirement: Optional stellar matching for SSSS masters
SSSS SHALL offer a default-off master option to scale meteor signals by one robust stellar brightness ratio per frame across all channels. Background and source data SHALL remain unchanged.

#### Scenario: Mixed sensitivity
- **WHEN** a selected frame has half the matched stellar flux of the reference and matching is enabled
- **THEN** its meteor contributions are scaled by approximately two before combination

#### Scenario: Insufficient matches
- **WHEN** reliable stellar matching fails
- **THEN** the frame retains unit scale and the log reports the fallback.


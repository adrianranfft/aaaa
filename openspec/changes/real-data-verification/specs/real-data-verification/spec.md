## ADDED Requirements

### Requirement: Single place for real-data checks
All open real-data checks of the AAAA tools SHALL be listed in one change, grouped by tool. A feature change MAY be archived when its only open tasks are real-data checks, after these tasks have been moved here and marked as moved in the source change.

#### Scenario: Feature change with only a real-data check left
- **WHEN** a change has all code and unit-test tasks done and only a real-data check open
- **THEN** the check is added to the collecting change with a reference to its source, the source task is marked as moved, and the source change can be archived

### Requirement: Measured results only
A real-data check SHALL record the date, the data set (night, camera, number of frames) and the measured values. A check that was not run SHALL NOT be reported as verified.

#### Scenario: Check recorded
- **WHEN** a real-data check has been run
- **THEN** its task is ticked and the outcome with date, data set and measured values is recorded

### Requirement: Originals untouched during checks
Real-data checks SHALL NOT modify or delete original image files. Outputs SHALL go to the tools' own output folders or to a scratch copy.

#### Scenario: After a check
- **WHEN** a real-data check has finished
- **THEN** the original files are unchanged in number, size and modification time

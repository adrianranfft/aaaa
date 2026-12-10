## ADDED Requirements

### Requirement: Headless command execution
The system SHALL provide a runner that executes Siril command lists through `siril-cli` as a single persistent process, with the same interface as `SirilRunner`, so that `PanelPipeline` runs unchanged.

#### Scenario: Commands keep state
- **WHEN** a `cd` command is followed by `convert` and `calibrate` in the same runner
- **THEN** the later commands operate in the folder set by `cd` and on the sequence created before

#### Scenario: Failing command
- **WHEN** Siril reports an error for a command
- **THEN** the runner raises an error that contains the command text and Siril's message

#### Scenario: Siril missing
- **WHEN** `siril-cli` cannot be found
- **THEN** the runner raises an error that names the searched locations, and no other tool starts a process

### Requirement: Core stays independent of Siril
The system SHALL keep `SirilRunner`, `DryRunner`, `PanelPipeline` and all non-real-data tests runnable without Siril installed.

#### Scenario: Normal test run
- **WHEN** the tests in `tests/` run without the `realdata` marker enabled
- **THEN** no Siril process is started and all tests behave as before

### Requirement: Real-data harness protects originals
The harness SHALL work on a copy of the input in a scratch folder and SHALL NOT modify, move or delete files in the input folder.

#### Scenario: Run on test data
- **WHEN** the harness runs a panel from `tests/testdata/`
- **THEN** all outputs are written below the scratch folder and the input folder is unchanged afterwards

### Requirement: Honest result report
The harness SHALL write the command history and per-step outcome (done, error, skipped with reason) to the scratch folder.

#### Scenario: Missing prerequisite
- **WHEN** a step cannot run because a prerequisite (for example calibration frames or lens profile) is missing
- **THEN** the report marks the step as skipped with the reason and does not report success

# meteor-parallel Specification

## Purpose
TBD - created by archiving change ssss-parallel-detection. Update Purpose after archive.
## Requirements
### Requirement: Parallel detection
SSSS SHALL detect trails of several frames at the same time in separate worker processes. The results SHALL be identical to a run with one worker, including the order of trails.

#### Scenario: Same result as sequential
- **WHEN** a synthetic series is detected with 1 worker and with 4 workers
- **THEN** both runs report the same trails in the same order

### Requirement: Worker count
The number of workers SHALL be adjustable; 0 SHALL mean automatic (CPU cores − 1, limited by free memory) and 1 SHALL mean sequential processing. The chosen number SHALL be logged. If worker processes cannot be started, SSSS SHALL continue with one worker and log why.

#### Scenario: Pool cannot start
- **WHEN** starting worker processes fails
- **THEN** detection runs sequentially and the log says so

### Requirement: Parallel median and FWHM
The batch median reference and the FWHM of the sample frames SHALL be computed by the workers. The median SHALL equal the sequential result.

#### Scenario: Median equal
- **WHEN** the median of a synthetic batch is computed with 1 and with 4 workers
- **THEN** the results are equal

### Requirement: Optional conversion ahead
As an option (off by default), SSSS SHALL let Siril convert the next batch while the current batch is detected. Only finished detection SHALL mark a batch as done.

#### Scenario: Cancel during overlap
- **WHEN** the run is cancelled while batch n is detected and batch n+1 is converted
- **THEN** neither batch is marked done and a resume processes both again

### Requirement: Cancel stops workers
Cancelling SHALL stop pending worker tasks and shut down the workers; finished batches SHALL stay intact.

#### Scenario: Cancel in a batch
- **WHEN** the user cancels during parallel detection
- **THEN** no worker processes remain and finished batches are kept


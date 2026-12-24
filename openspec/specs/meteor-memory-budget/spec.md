# meteor-memory-budget Specification

## Purpose
Keeps SSSS within a user-set share of the free memory: concurrency per phase follows the free memory, frames and the batch context are memory-mapped read-only, detection avoids full-size temporaries, and each batch logs its memory use. Created by archiving the change `ssss-memory-budget`.
## Requirements
### Requirement: Memory budget setting
SSSS SHALL offer a setting "RAM-Anteil (%)" (English: "RAM share (%)") with a default of 55 and a range of 10 to 90. It SHALL be the share of the currently free physical memory that SSSS may plan to use for parallel work. The value SHALL be stored in the SSSS project and restored when the project is opened. It SHALL NOT be part of the run fingerprint, because it does not change results.

#### Scenario: Default and persistence
- **WHEN** a new SSSS window is opened
- **THEN** the field shows 55
- **WHEN** the user sets 40, runs a detection and reopens the project
- **THEN** the field shows 40

### Requirement: Concurrency per phase follows free memory
Before each phase of a batch (median, FWHM, detection) SSSS SHALL measure the free memory and run at most as many tasks at the same time as fit into budget × free memory, using a per-task estimate for that phase and the real image size. At least one task SHALL always run. The number of worker processes (automatic or entered) SHALL be the upper limit. When the budget allows fewer tasks than there are workers, the log SHALL say so for that phase.

#### Scenario: Less free memory, fewer tasks
- **WHEN** a phase starts with 8 workers but the budget fits only 3 tasks of that phase
- **THEN** at most 3 tasks run at the same time and the log names the reduced number

#### Scenario: Budget smaller than one task
- **WHEN** the budget does not fit even one task
- **THEN** one task runs at a time and the log warns about low memory

### Requirement: Median strips follow the budget
The height of the median strips SHALL be chosen so that one strip of all batch frames fits into the share of the budget for one task, between 16 rows and the configured strip height. The median result SHALL equal the sequential result.

#### Scenario: Median equal under a small budget
- **WHEN** the median of a synthetic batch is computed with a very small budget and with one worker
- **THEN** both results are equal

### Requirement: Read-only memory mapping of frames
Frames opened memory-mapped for the median SHALL be mapped read-only, so that the operating system does not reserve memory for the whole file.

#### Scenario: Many open frames
- **WHEN** 48 frames are opened memory-mapped for a median strip
- **THEN** they are opened in astropy mode "denywrite"

### Requirement: Context memory-mapped in the main process
During parallel detection the main process SHALL hold the reference image, its luminance, the star mask and the validity mask memory-mapped from the context files written for the workers. Before a batch folder is deleted, these mappings SHALL be released so that the folder can be removed.

#### Scenario: Batch folder removed
- **WHEN** a batch is detected with several workers and finishes
- **THEN** the batch folder including the context files is deleted

### Requirement: Fewer temporary arrays in detection
Detection of a frame SHALL avoid full-size temporary arrays where the computation can be done in place. The trails found SHALL be identical to the previous computation.

#### Scenario: Same trails
- **WHEN** the synthetic test series is detected
- **THEN** the same trails with the same values are found as before the change

### Requirement: Memory report per batch
After each batch SSSS SHALL log the lowest free memory measured during the batch and the peak memory so far of the main process and of the workers (in GB). Where a value cannot be measured, it SHALL be left out.

#### Scenario: Report after a batch
- **WHEN** a batch finishes
- **THEN** the log contains a line starting with "Speicher:" with the lowest free memory of the batch

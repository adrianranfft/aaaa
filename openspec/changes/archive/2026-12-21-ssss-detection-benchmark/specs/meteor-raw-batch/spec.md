## ADDED Requirements

### Requirement: Batch timings stored
For every finished batch the RAW-batch run SHALL store in the batch state the wall-clock seconds for conversion (including registration when switched on), batch median, detection and the whole batch, together with the number of frames of the batch and the worker count. The timings SHALL survive a restart of the run and SHALL be readable without Siril.

#### Scenario: Runtime per frame
- **WHEN** a run of 2433 frames has finished
- **THEN** the sum of the batch times divided by the number of frames gives the runtime per frame, split into conversion, median and detection

#### Scenario: Older run
- **WHEN** a run was made before timings were stored
- **THEN** reading its state works and the timings are reported as unknown

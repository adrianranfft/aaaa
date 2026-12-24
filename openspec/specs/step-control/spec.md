# step-control Specification

## Purpose
TBD - created by archiving change wfpppp-project-pipeline. Update Purpose after archive.
## Requirements
### Requirement: Fixed step order and stable IDs
Steps SHALL run in a fixed order and can only be skipped or repeated, not reordered. Step IDs (`convert`, `calibrate`, `register`, `stack`, `solve`, `background`, `color`, `export`, `stars`) SHALL be stable; the number is only for display and sorting.

#### Scenario: Folder layout
- **WHEN** a panel is processed
- **THEN** folders are `100_convert`, `200_calibrate`, `300_register`, `400_stack`, `500_solve`, `550_background`, `600_color`, `700_export`, `800_stars` under `P01_<Name>/`

### Requirement: Steps omitted by panel type
Foreground panels SHALL omit steps 300, 500 and 550 and take color factors from the sky panel. Narrowband panels SHALL omit step 600.

#### Scenario: Foreground panel
- **WHEN** a foreground panel is run
- **THEN** register, solve and background are marked "–" (not applicable)

### Requirement: Step status display
The panel list SHALL show per step: ✓ done, ○ deleted, · open, ✗ error, – not applicable.

#### Scenario: Auto-deleted intermediate
- **WHEN** step 100 results were auto-deleted after step 200 succeeded
- **THEN** step 100 shows ○

### Requirement: Step range and scope selection
The run bar SHALL offer "Schritte von … bis …" and a scope (selection or all panels). A right click on a step column SHALL offer "Nur …", "Ab … neu", "Bis …".

#### Scenario: Restart from step
- **WHEN** the user chooses "Ab 200 neu"
- **THEN** results up to 200 stay and all later results of that panel are deleted and recomputed

### Requirement: Restart discards later results
Running a step SHALL discard all later results of the panel completely.

#### Scenario: Re-run calibration
- **WHEN** calibration is re-run
- **THEN** register, stack and later outputs of that panel are removed

### Requirement: Automatic prerequisite recomputation
If the input of the first selected step is missing, the system SHALL recompute the required earlier steps and, beforehand, show what will be recomputed and what discarded. Auto-deletion SHALL be switchable off for panels under tuning.

#### Scenario: Missing input
- **WHEN** step 300 is started but step 200 output was auto-deleted
- **THEN** a preview lists step 200 as recomputed and later results as discarded before anything runs

### Requirement: Sky before foreground
Sky panels SHALL run before foreground panels so color factors exist.

#### Scenario: Mixed project
- **WHEN** "all panels" is run
- **THEN** every sky panel completes before the first foreground panel starts

### Requirement: Safe pipeline cleanup on restart
PPPP SHALL move Siril to the project root before pipeline invalidation of existing step folders or automatic intermediate removal.
#### Scenario: Retry after registration failure
- **WHEN** conversion restarts with Siril in the calibration folder
- **THEN** Siril leaves that folder before deletion starts
#### Scenario: Directory change fails
- **WHEN** Siril rejects the directory change
- **THEN** the pipeline aborts before removing the folders

### Requirement: Locked empty step folders
PPPP SHALL tolerate Windows sharing error 32 only for removal of a verified empty step root during invalidation or intermediate cleanup.
#### Scenario: Locked root
- **WHEN** Windows blocks deletion of the empty step folder
- **THEN** PPPP reuses it and retains the normal marker semantics
#### Scenario: Locked content
- **WHEN** a file or subdirectory cannot be removed
- **THEN** cleanup fails and reports the error


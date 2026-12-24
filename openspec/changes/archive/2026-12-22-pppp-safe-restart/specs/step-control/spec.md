## ADDED Requirements
### Requirement: Safe pipeline cleanup on restart
PPPP SHALL move Siril to the project root before pipeline invalidation of existing step folders or automatic intermediate removal.
#### Scenario: Retry after registration failure
- **WHEN** conversion restarts with Siril in the calibration folder
- **THEN** Siril leaves that folder before deletion starts
#### Scenario: Directory change fails
- **WHEN** Siril rejects the directory change
- **THEN** the pipeline aborts before removing the folders

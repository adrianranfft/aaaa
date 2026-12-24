## ADDED Requirements
### Requirement: Locked empty step folders
PPPP SHALL tolerate Windows sharing error 32 only for removal of a verified empty step root during invalidation or intermediate cleanup.
#### Scenario: Locked root
- **WHEN** Windows blocks deletion of the empty step folder
- **THEN** PPPP reuses it and retains the normal marker semantics
#### Scenario: Locked content
- **WHEN** a file or subdirectory cannot be removed
- **THEN** cleanup fails and reports the error

# project-versioning Specification

## Purpose
TBD - created by archiving change wfpppp-project-pipeline. Update Purpose after archive.
## Requirements
### Requirement: Project file with version metadata
The system SHALL store each project in `project.json` inside a user-chosen folder, containing `schema_version`, `created_with`, `saved_with`, and per-step version and timestamp in the step marker.

#### Scenario: Save project
- **WHEN** a project is saved
- **THEN** `saved_with` holds the current tool version and `schema_version` the current schema

### Requirement: Migration of older projects
The system SHALL migrate older projects only after user confirmation. Before migrating it SHALL write `project.json.v<N>.bak`, rename folders, and MUST NOT recompute anything.

#### Scenario: Open older project
- **WHEN** a project with a lower schema version is opened and the user confirms
- **THEN** a backup `project.json.v<N>.bak` is created and folders are renamed without recomputation

#### Scenario: User declines
- **WHEN** the user declines the migration
- **THEN** the project is not modified

### Requirement: Refuse newer projects
The system MUST refuse to open a project whose schema is newer than the tool supports.

#### Scenario: Newer project
- **WHEN** `schema_version` exceeds the supported version
- **THEN** opening is rejected with an explanatory message

### Requirement: Stable step directories
The folder name of each step SHALL be recorded per panel in `project.json` (`step_dirs`).

#### Scenario: Lookup
- **WHEN** a step's folder is needed
- **THEN** it is resolved through `step_dirs`, not derived from the step number

### Requirement: Migration v1 to v2
The migration SHALL rename the v0.1 German step folders (e.g. `10_konvertieren`) to the English names.

#### Scenario: v0.1 project
- **WHEN** a v0.1 project is migrated
- **THEN** all German step folders are renamed to their English equivalents

### Requirement: Every format change is migratable
Any change to the structure of `project.json` or to the project folder layout SHALL increase `schema_version` by one and add a migration step from the previous schema to the new one. Every schema below the current one SHALL have a migration step, so a project of any older schema can be brought to the current one step by step. Projects written by builds that changed the format without increasing `schema_version` (early 0.2.0 builds before the folder rename) cannot be told apart and are not migrated.

#### Scenario: New schema version
- **WHEN** the schema version is increased
- **THEN** a migration step from the previous version exists and a test covers it

#### Scenario: Project two schema versions behind
- **WHEN** a project with schema N−2 is opened and the user confirms
- **THEN** the migration steps N−2 → N−1 and N−1 → N run in order after one backup


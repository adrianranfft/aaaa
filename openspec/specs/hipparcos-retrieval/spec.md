# hipparcos-retrieval Specification

## Purpose
TBD - created by archiving change dddd-hipparcos-fallback. Update Purpose after archive.
## Requirements
### Requirement: Hipparcos mirror recovery
DDDD SHALL install the Hipparcos main catalogue coordinates and magnitudes once per profile directory, retry transport failures once via Harvard and serve subsequent fields locally.

#### Scenario: First use
- **WHEN** no valid local catalogue exists and the primary returns HTTP 404
- **THEN** the mirror supplies the full table and only a validated complete file is published atomically

#### Scenario: Offline field change
- **WHEN** the installed catalogue is available and the field or magnitude limit changes
- **THEN** the lookup uses no network and returns finite stars inside the spherical cone with Vmag strictly below the limit

#### Scenario: Failed installation
- **WHEN** installation fails
- **THEN** a matching legacy CSV is used if available and otherwise the failure is reported without publishing a partial file


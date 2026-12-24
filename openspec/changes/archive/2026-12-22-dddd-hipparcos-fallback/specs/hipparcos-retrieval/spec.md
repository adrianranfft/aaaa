## ADDED Requirements

### Requirement: Hipparcos mirror recovery
The profile catalogue lookup SHALL use cached CSV data first and retry an HTTP, connection or timeout failure once via the Harvard VizieR mirror with identical query parameters.

#### Scenario: Primary returns 404
- **WHEN** the primary returns HTTP 404 and the mirror succeeds
- **THEN** the lookup returns the mirror data and caches it when configured

#### Scenario: Both services fail
- **WHEN** the mirror request also fails
- **THEN** the lookup propagates the failure without writing a catalogue

#### Scenario: Empty result
- **WHEN** the primary returns a valid empty result
- **THEN** the lookup returns empty arrays without retrying

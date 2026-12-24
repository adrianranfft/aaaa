# ssss-bounded-solving Specification

## Purpose
TBD - created by archiving change ssss-bounded-solving. Update Purpose after archive.
## Requirements
### Requirement: Bounded plate solving
SSSS SHALL process at most ten uncached inputs per conversion and release each block before starting another.
#### Scenario: Long series
- **WHEN** more than ten frames need solving
- **THEN** preserve source identities, cumulative progress, cached solutions and the reference across blocks
#### Scenario: Cancellation
- **WHEN** a solve is cancelled
- **THEN** no further blocks start and completed solutions remain cached

### Requirement: Radiant tolerance
SSSS SHALL default to five degrees without overriding saved settings.
#### Scenario: Saved tolerance
- **WHEN** an existing project has an explicit tolerance
- **THEN** restore its saved value


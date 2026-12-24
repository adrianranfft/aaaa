## ADDED Requirements

### Requirement: Interactive SSSS table columns
SSSS Review and Check SHALL support reversible header sorting and combined case-insensitive substring filters with a reset action. View operations SHALL preserve matching selected IDs and leave source data unchanged.

#### Scenario: Sort measurements
- **WHEN** a user clicks a numeric heading twice
- **THEN** values sort numerically ascending then descending with missing values last

#### Scenario: Narrow review results
- **WHEN** the user filters multiple columns
- **THEN** only rows matching every filter in the current view remain available for navigation.

# meteor-master-refinement Specification

## Purpose
TBD - created by archiving change pppp-overlap-and-fisheye-fit. Update Purpose after archive.
## Requirements
### Requirement: Catalogue-checked fisheye geometry
Before splitting a ZPN meteor master the system SHALL support refining one global camera projection using a compatible DDDD fisheye profile and locally cached Hipparcos stars. It SHALL preserve the source pixels and profile, report validation statistics and use the accepted mapping consistently for all FFFF tiles.

#### Scenario: Accepted solution
- **WHEN** enough well-distributed stars are present and the candidate improves held-out positions
- **THEN** the facet generation uses the improved projection and records the result

#### Scenario: Inadequate evidence
- **WHEN** the local catalogue or profile is unavailable, the geometry is incompatible or validation fails
- **THEN** the original WCS remains in use


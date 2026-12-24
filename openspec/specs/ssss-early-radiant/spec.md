# ssss-early-radiant Specification

## Purpose
TBD - created by archiving change ssss-early-radiant. Update Purpose after archive.
## Requirements
### Requirement: Early radiant review
SSSS SHALL offer shower, tolerance, optional candidate solving (default on) and classification filtering (default off) in step 2 and reuse cached solutions for the master.
#### Scenario: Review candidates
- **WHEN** a shower and usable astrometry are available
- **THEN** all trail classes show radiant distances without default classification changes
#### Scenario: Adjust filter
- **WHEN** the user changes shower, tolerance or filter after detection
- **THEN** recalculate from stored geometry without solving or detecting again and preserve manual decisions and unknown cases


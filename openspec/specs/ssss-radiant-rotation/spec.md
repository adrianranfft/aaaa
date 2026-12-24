# ssss-radiant-rotation Specification

## Purpose
Align meteor trails with a shower radiant for presentation while preserving the original measurements.
## Requirements
### Requirement: Optional radiant alignment
SSSS SHALL offer a default-off checkbox and maximum angle in degrees in step 4 for registered masters. Both output layers SHALL use the same midpoint rotation toward the selected radiant without changing measured trails or selection.

#### Scenario: Within limit
- **WHEN** enabled and the required axis rotation is within the inclusive limit
- **THEN** the rendered trail aligns with the local radiant direction

#### Scenario: No correction
- **WHEN** disabled, unavailable or above the limit
- **THEN** rendering preserves the original orientation


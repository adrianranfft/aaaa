## ADDED Requirements

### Requirement: Optional stellar matching for SSSS masters
SSSS SHALL offer a default-off master option to scale meteor signals by one robust stellar brightness ratio per frame across all channels. Background and source data SHALL remain unchanged.

#### Scenario: Mixed sensitivity
- **WHEN** a selected frame has half the matched stellar flux of the reference and matching is enabled
- **THEN** its meteor contributions are scaled by approximately two before combination

#### Scenario: Insufficient matches
- **WHEN** reliable stellar matching fails
- **THEN** the frame retains unit scale and the log reports the fallback.

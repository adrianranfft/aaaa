## ADDED Requirements
### Requirement: Sky overlap balance
During joint RGB export PPPP SHALL compare matching sky regions in linear space and apply a robust validated per-channel correction to display copies before the shared stretch. Original and linear outputs SHALL remain unchanged. Images with no reliable solution SHALL retain their original curve inputs.

#### Scenario: Uneven panels
- **WHEN** solved panels overlap with different colour backgrounds
- **THEN** a correction is accepted only if held-out overlap errors improve and coefficients are recorded

#### Scenario: Missing geometry
- **WHEN** reliable sky matches are absent
- **THEN** shared stretching proceeds without a photometric correction

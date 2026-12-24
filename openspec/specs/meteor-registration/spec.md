# meteor-registration Specification

## Purpose
TBD - created by archiving change pppp-meteor-registration-refinement. Update Purpose after archive.
## Requirements
### Requirement: Meteor registration
PPPP SHALL export residual diagnostics, compare candidate fits on withheld stars and support measured meteor landmarks and direct master previews.
#### Scenario: Repeated landmark
- **WHEN** a common feature is measured in multiple views
- **THEN** emit a control point and identify dependent observations separately
#### Scenario: Single observation
- **WHEN** no counterpart exists
- **THEN** omit that control point and preserve star alignment
#### Scenario: Poor fit
- **WHEN** validation worsens
- **THEN** retain the prior solution


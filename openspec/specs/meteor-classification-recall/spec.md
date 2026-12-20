# meteor-classification-recall Specification

## Purpose
TBD - created by archiving change ssss-review-overlay. Update Purpose after archive.
## Requirements
### Requirement: Recall-first defaults
The default pixel minimum length SHALL be 25 px and the minimum length in degrees SHALL be off by default. Classification SHALL NOT remove trails; it SHALL only set the class and the default selection (selected only for class "meteor").

#### Scenario: Satellite stays in the list
- **WHEN** a trail is classified as "satellit"
- **THEN** it is listed, deselected, and can be selected by the user

### Requirement: Satellite series across a gap
A trail SHALL be classified "satellit" if a collinear trail exists in an adjacent frame, or in the frame two steps away when the frame between has no such trail and the displacement along the line is consistent with constant motion.

#### Scenario: Gap of one frame
- **WHEN** frames n and n+2 have collinear trails shifted along their line by 2·d and frame n+1 has none
- **THEN** both trails are classified "satellit"

### Requirement: Aircraft by periodic brightness
A trail SHALL be classified "flugzeug" if it consists of three or more segments or if its brightness along the trail shows a periodic pattern with at least three periods.

#### Scenario: Dashed trail
- **WHEN** a trail's brightness alternates with a period of 40 px over 300 px
- **THEN** it is classified "flugzeug"


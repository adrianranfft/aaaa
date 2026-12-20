## ADDED Requirements

### Requirement: Artefact class
SSSS SHALL have the class "artefakt" (UI: "Artefakt" / "artefact") for candidates that are not light from a moving object. A trail classified "artefakt" SHALL stay in the list, SHALL be deselected by default and SHALL carry a note with the reason. The radiant assignment SHALL NOT change the class of an "artefakt" trail. The result line after a detection SHALL count the artefacts.

#### Scenario: Artefact stays selectable
- **WHEN** a trail is classified "artefakt"
- **THEN** it is listed, deselected, has a note with the reason, and the user can select it

#### Scenario: Radiant does not override
- **WHEN** an "artefakt" trail lies on a great circle through the shower radiant
- **THEN** its class stays "artefakt"

### Requirement: Static-position test
After all frames of a run are detected (in RAW-batch runs: after all batches), SSSS SHALL count for every trail the other frames (adjacent frames included) that hold a trail at the **same place**. "Same place" means: the other trail's centre lies within 30 px (perpendicular) of this trail's line and its along-line offset from this trail's centre is at most half the longer of the two trails, or the two centres are within 30 px of each other. A trail that has moved on along its line (satellite, aircraft) is therefore not at the same place. The count SHALL be stored per trail (`static_frames`). A trail with `static_frames` ≥ 3 SHALL be classified "artefakt"; the note SHALL name the number of frames. Radius and minimum count SHALL be parameters. The test SHALL take precedence over the aircraft, satellite and meteor rules.

#### Scenario: Horizon edge in many frames
- **WHEN** trails at the same place appear in frames 0, 5, 9 and 20
- **THEN** all four are classified "artefakt" with a note naming 3 other frames

#### Scenario: Star residue in the adjacent frames
- **WHEN** a residue appears at the same place in frames 7, 8, 9 and 10
- **THEN** all four are classified "artefakt"

#### Scenario: Meteor that crosses a busy spot twice
- **WHEN** a trail has a trail at the same place in only 2 other frames
- **THEN** the static test does not change its class

#### Scenario: Satellite series is not static
- **WHEN** collinear trails in frames 10, 11 and 12 are shifted along their line by one trail length per frame
- **THEN** none of them is classified "artefakt"

#### Scenario: Single meteor
- **WHEN** no other frame has a trail at the same place
- **THEN** the static test does not change its class

### Requirement: Brightness-scaled star mask
The star mask used by the star-residue test SHALL be dilated per star by a radius that grows with the star's peak brightness (at least 3 px, at most a fixed cap), so that residues around bright stars count as near a star. The detection itself SHALL keep the fixed 3 px star mask, so that a trail crossing a star field is not cut into pieces.

#### Scenario: Bright star masked wider
- **WHEN** the reference contains a star 100 times above the mask level and a faint star just above it
- **THEN** the star-residue mask radius around the bright star is larger than around the faint star

#### Scenario: Meteor through bright stars keeps its length
- **WHEN** a 70 px meteor crosses a field with many bright reference stars
- **THEN** it is detected as one trail of about its full length

### Requirement: Star-residue test
For every trail SSSS SHALL measure the share of its above-threshold pixels that lie near reference stars (`star_share`) and the fill factor along its line (`fill`, share of samples along the trail axis above the noise threshold). A trail with `star_share` ≥ 0.5 and `fill` < 0.5 SHALL be classified "artefakt" with the note "Sternreste". When the reference has no stars (unregistered mode) the test SHALL be skipped.

#### Scenario: Star cluster residues
- **WHEN** a candidate consists of residues of a group of reference stars and fills its line only in patches
- **THEN** it is classified "artefakt" with the note "Sternreste"

#### Scenario: Meteor crossing a star field
- **WHEN** a continuous trail (fill ≥ 0.5) crosses a dense star field
- **THEN** the star-residue test does not change its class

### Requirement: Neighbour frame along the extended line
A trail SHALL count as continued in an adjacent frame when a trail there has an angle within 4° and its centre lies within max(25 px, 0.05 × d) of the extended line, where d is the distance along the line between the two trail centres.

#### Scenario: Aircraft continues far along the line
- **WHEN** a trail in frame 1 lies 2000 px further along the extended line of a trail in frame 0, 90 px off the line, with 1° angle difference
- **THEN** both trails count as continued in the neighbour frame

#### Scenario: Unrelated parallel trail
- **WHEN** a trail in the adjacent frame is parallel but its centre is 300 px off the extended line at d = 500 px
- **THEN** it does not count as continuation

### Requirement: Strobe peaks
SSSS SHALL count the local peaks of the brightness profile along the trail axis above the noise threshold and store the number per trail. At least 3 peaks whose spacings vary by less than 30 % (coefficient of variation) count as strobes. Strobes alone SHALL NOT change the class; they SHALL add the note "Blinklicht?". Strobes together with a red trail SHALL give "flugzeug" (see Red colour hint). (On the 2026-12-13 run strobes alone cost one confirmed meteor for 4 extra false hits.)

#### Scenario: Continuous light with strobes
- **WHEN** a trail has a steady brightness with 4 narrow peaks 50 px apart and is not red
- **THEN** its class is not changed and its note contains "Blinklicht?"

#### Scenario: Irregular meteor flares
- **WHEN** a trail has 3 peaks with spacings of 20 px and 120 px
- **THEN** the strobe test does not classify it "flugzeug"

### Requirement: Red colour hint
For every colour trail SSSS SHALL measure the red share of its positive flux (`red_share`). A trail whose red share exceeds the median red share of all trails of the run by at least 0.25 SHALL count as red. A red trail with a neighbour-frame continuation or with strobe peaks SHALL be classified "flugzeug"; a red trail without such a finding SHALL keep its class and get the note "rot – Flugzeug?".

#### Scenario: Red trail continued in the next frame
- **WHEN** a red trail has a continuation in the adjacent frame
- **THEN** it is classified "flugzeug"

#### Scenario: Red trail alone
- **WHEN** a red trail has no continuation and no strobe peaks
- **THEN** its class is not changed by the colour and its note contains "rot – Flugzeug?"

### Requirement: Edge measure for validation
For every trail SSSS SHALL measure the ratio of negative to positive flux in a band around the trail in the difference image (`neg_ratio`), store it with the trail, write it to the CSV and show it in the review (column or tooltip). The edge measure SHALL NOT change the class or the selection.

#### Scenario: Shifted edge measured
- **WHEN** a candidate comes from a foreground edge that appears as a bright band next to a dark band
- **THEN** its stored `neg_ratio` is clearly above 0 and its class is decided by the other rules only

#### Scenario: Old state without measures
- **WHEN** a RAW-batch state from before this change is loaded
- **THEN** it loads without error and the missing measures are shown as empty

### Requirement: Line sharpness
For every trail SSSS SHALL measure how much brighter the trail axis is than the band next to it in the difference image (`line_contrast` = (core − side) / core, core = median along the axis, side = median in a band 2·width + 3 to 4·width + 8 px from the axis). A trail with `line_contrast` below a threshold SHALL be classified "artefakt" with the note "unscharf (Wolke/Dunst)". The threshold SHALL be a parameter chosen from the offline evaluation.

#### Scenario: Thin cloud band
- **WHEN** a candidate is a broad brightening whose side band is nearly as bright as its axis
- **THEN** it is classified "artefakt" with the note "unscharf (Wolke/Dunst)"

#### Scenario: Sharp meteor
- **WHEN** a trail is a narrow line on dark difference background
- **THEN** the sharpness test does not change its class

### Requirement: Brightened frame
For every frame with trails SSSS SHALL measure the overall brightening of its difference image (`frame_level`, median of the difference in noise units). Trails of a frame whose `frame_level` exceeds a threshold SHALL not be classified "meteor"; a trail that would be "meteor" SHALL become "unsicher" with the note "Bild aufgehellt". The threshold SHALL be a parameter.

#### Scenario: Torch light on the whole frame
- **WHEN** a frame is uniformly brighter than the reference and holds a candidate
- **THEN** the candidate is "unsicher" with the note "Bild aufgehellt"

### Requirement: Double line
Two trails of the same frame that are parallel (angle within 3°), lie close side by side (perpendicular distance of the centres at most max(20 px, 4 × width)) and overlap along the line SHALL both be classified "flugzeug" with the note "Doppellinie" (navigation lights of an aircraft).

#### Scenario: Red and white line side by side
- **WHEN** a frame holds two parallel trails 8 px apart that overlap along their length
- **THEN** both are classified "flugzeug" with the note "Doppellinie"

#### Scenario: Two meteors far apart
- **WHEN** a frame holds two parallel trails 300 px apart
- **THEN** the double-line test does not change their classes

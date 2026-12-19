## ADDED Requirements

### Requirement: Master mode
SSSS SHALL build the meteor master in one of two modes chosen by the user: "unregistriert" (camera geometry, crops at their frame position) and "registriert" (sky geometry of a reference frame). The output file name SHALL contain the mode.

#### Scenario: Unregistered master unchanged
- **WHEN** the user builds the master in mode "unregistriert"
- **THEN** the result equals the existing crop-based master

### Requirement: Per-frame plate solving with cache
For the registered mode, SSSS SHALL plate-solve every frame with a selected trail through Siril and store its WCS. A stored WCS SHALL be reused while the source file is unchanged. Original files SHALL never be modified.

#### Scenario: Cache reused
- **WHEN** the registered master is built a second time with one more selected trail
- **THEN** only the frame of the new trail is solved

### Requirement: Reference frame
The registered master SHALL use one solved reference frame as geometry and background. By default it SHALL be the solved hit frame with the most stars within the middle half of the night; the user SHALL be able to choose another frame.

#### Scenario: User-chosen reference
- **WHEN** the user chooses a frame as reference
- **THEN** that frame is solved and the master has its size and geometry

### Requirement: Crops warped into sky geometry
Each selected trail crop SHALL be resampled so that every pixel lands at the reference pixel of the same sky position (frame WCS to reference WCS), and the crops SHALL be max-combined over the reference background.

#### Scenario: Rotated sky
- **WHEN** a synthetic frame's WCS is rotated by 30° about the pole against the reference and contains a trail
- **THEN** the warped trail lies within 1 px of its expected position in the reference

#### Scenario: Meteors converge on the radiant
- **WHEN** synthetic trails from several rotated frames lie on great circles through one radiant
- **THEN** their extensions in the registered master meet within 2 px of the radiant's reference pixel

### Requirement: Fallback and skipped frames
If plate solving of a frame fails, SSSS SHALL use the WCS of the nearest solved frame, shifted in right ascension by the sidereal rotation between the two exposure times (fixed camera). Frames that can be aligned neither way SHALL be skipped and listed in the log with the reason.

#### Scenario: Unsolvable frame aligned by time
- **WHEN** a hit frame cannot be solved but a frame 10 minutes earlier was solved
- **THEN** its trails are placed with that frame's WCS shifted by 2.507° in right ascension

#### Scenario: Unsolvable frame
- **WHEN** a hit frame can neither be solved nor matched
- **THEN** the master is built without it and the log names the frame

### Requirement: Radiant assignment from per-frame WCS
When frames are solved, the shower and radiant distance SHALL be computed per trail with the WCS of its own frame.

#### Scenario: Batch trail gets a radiant distance
- **WHEN** the frame of a batch trail has a stored WCS
- **THEN** the list shows its radiant distance

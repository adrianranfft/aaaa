## ADDED Requirements

### Requirement: Star pattern per frame during detection
The RAW batch detection SHALL store for every detected frame its time and the positions of its brightest stars (up to 60, from the 4×4-binned luminance) in the batch state, without an extra file read.

#### Scenario: Pattern stored
- **WHEN** a batch is detected
- **THEN** the state holds a pattern with time, star count and star positions for each own frame of the batch

### Requirement: Setup change candidates from star patterns
Consecutive frames SHALL be compared by their star patterns. A pair SHALL be a change candidate if no consistent shift is found while both frames have at least 15 stars, or if the shift deviates from the expected sidereal drift of the neighbouring pairs by more than max(8 px, 50 %). Frames with fewer than 15 stars SHALL be marked cloudy and give no statement.

#### Scenario: Steady drift
- **WHEN** 20 frames drift by 3 px per frame
- **THEN** no change candidate is reported

#### Scenario: Camera bumped
- **WHEN** the pattern jumps by 60 px between frame 9 and 10
- **THEN** the pair (9, 10) is a change candidate

#### Scenario: Bumped and returned
- **WHEN** frames 9–11 are shifted by 60 px and frame 12 is back on the original drift
- **THEN** the pairs (8, 9) and (11, 12) are change candidates

### Requirement: Solve plan with anchors and binary search
In mode "Prüfbilder" the frames SHALL be split by time into windows of at most 15 minutes and at most 50 frames; in each window the frame with most stars SHALL be solved (up to 3 candidates). Two consecutive anchors SHALL be compared by their full pose (time-shifted WCS: centre within 0.05°, roll within 0.25°). If they disagree or a change candidate lies between them, the boundary SHALL be found by binary search on the frames between them.

#### Scenario: No change
- **WHEN** 200 frames of one setup over 60 minutes are planned
- **THEN** only the window anchors are solved and every frame gets a WCS derived from an anchor of its setup

#### Scenario: Change found by binary search
- **WHEN** the camera was moved between frame 117 and 118 and no star patterns exist
- **THEN** the plan solves at most the anchors plus about log2 of the window size extra frames and frames up to 117 and from 118 belong to different setups

#### Scenario: Candidate tried first
- **WHEN** a pattern candidate marks the pair (117, 118)
- **THEN** frames 117 and 118 are solved before any other frame between the anchors

#### Scenario: Cloudy anchor
- **WHEN** the best frame of a window does not solve
- **THEN** the next best frame of the window is tried

### Requirement: All frames mode
In mode "alle Bilder einzeln" every frame SHALL be solved. A frame that does not solve SHALL get the time-shifted WCS of the nearest solved frame of the same setup; if its setup cannot be decided it SHALL get none.

#### Scenario: Unsolvable frame inside a setup
- **WHEN** frame 50 does not solve and frames 49 and 51 agree
- **THEN** frame 50 gets the WCS of frame 49 or 51 shifted by the time difference

### Requirement: No derivation across setups
A frame SHALL only get a WCS derived from a solved frame of its own setup. Frames between two setups whose boundary cannot be determined SHALL get no WCS and SHALL be logged.

#### Scenario: Boundary in a cloudy stretch
- **WHEN** all frames between two disagreeing anchors are unsolvable and have no patterns
- **THEN** those frames get no WCS

### Requirement: Local mean pose
Every frame SHALL use the local mean pose of its solved frame (itself or the nearest solved frame of its setup): the solved frames of the same setup within ±30 minutes (at most 9, nearest in time) shifted to that frame's time, the median of pointing and CD matrix. If fewer than two solutions are in reach, the geometries differ or a solution deviates from the mean by more than the setup tolerance, the single solution SHALL be used and the number of such frames SHALL be logged.

#### Scenario: Noisy single solves
- **WHEN** the anchors of one setup carry roll errors of up to 0.15°
- **THEN** all frames of the setup get the mean pose and their corner error is clearly below that of the single solutions

#### Scenario: Slowly creeping mount
- **WHEN** the pointing creeps by 0.06° per hour over 3 hours without a jump between anchors
- **THEN** all frames stay in one setup, every frame gets a local mean pose and its error is below that of the nearest single solution

#### Scenario: Different geometry
- **WHEN** two solutions of one setup have different reference pixels or projection terms
- **THEN** no mean is formed and each frame uses the nearest single solution

### Requirement: Plan result and use
The plan result SHALL be stored per frame in `sky/frames.json` (WCS, solved, derived from, setup, mean or single pose). The registered master and the radiant assignment SHALL use it when present. The mode SHALL be selectable in the SSSS window ("Prüfbilder (15 min / 50 Bilder)" default, "alle Bilder einzeln", "nur Trefferbilder").

#### Scenario: Master uses the plan
- **WHEN** the registered master runs in mode "Prüfbilder"
- **THEN** the hit frames get their WCS from the plan and `frames.json` lists every frame

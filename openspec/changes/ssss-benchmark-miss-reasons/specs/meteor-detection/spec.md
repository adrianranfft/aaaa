## ADDED Requirements

### Requirement: Near misses recorded during detection
The detection SHALL record as near miss every connected component of the thresholded difference mask that fails exactly one of the shape rules minimum length, minimum elongation (length / width) and maximum width, by at most 30 % of the rule's limit (relative shortfall: `(limit − value) / limit` for length and elongation, `(value − limit) / limit` for width; the width rule only when a finite maximum width applies). A near-miss record SHALL hold the frame number, file name, end points, length, width, elongation, flux, the failed rule, the measured value and the limit. At most 5 near misses SHALL be kept per frame, those with the highest flux. Recording near misses SHALL NOT change the detected trails, their classification or the review.

#### Scenario: Slightly too short
- **WHEN** the minimum length is 25 px and a component of length 21 px and elongation 9 passes the width rule
- **THEN** it is recorded as near miss with rule "length", value 21 and limit 25, and it is not a trail

#### Scenario: Two rules failed
- **WHEN** a component is 21 px long with elongation 5 at a minimum length of 25 px and minimum elongation 6
- **THEN** it is not recorded as near miss

#### Scenario: Far too short
- **WHEN** a component is 15 px long at a minimum length of 25 px (shortfall 40 %)
- **THEN** it is not recorded as near miss

#### Scenario: Cap per frame
- **WHEN** a frame has 8 near misses
- **THEN** the 5 with the highest flux are kept

#### Scenario: Trails unchanged
- **WHEN** the same frames are detected with and without near-miss recording
- **THEN** both runs give the same trails

### Requirement: Near-miss file per run
A detection run SHALL write its near misses to `meteors/ssss_near_misses.json` with a format version; a new run SHALL replace the file. A RAW batch run SHALL keep the near misses of finished batches in its resume state, so that a resumed run writes the near misses of all batches. When a benchmark reference with picked frames exists at the start of the run, a small preview cutout (difference image, 8 bit) SHALL be stored for each near miss of a picked frame in `meteors/near_misses/`; without a reference no cutout SHALL be written. A missing or unreadable reference SHALL NOT stop the run.

#### Scenario: Resumed batch run
- **WHEN** a RAW batch run is cancelled after batch 2 of 5 and resumed
- **THEN** the near-miss file holds the near misses of all 5 batches

#### Scenario: Cutouts only for picks
- **WHEN** the reference lists DSC_3412.NEF as picked and DSC_3413.NEF is not picked, and both frames have near misses
- **THEN** cutouts exist for the near misses of DSC_3412.NEF only

#### Scenario: Parallel run
- **WHEN** the frames are detected on several worker processes
- **THEN** the near-miss file holds the same records as a sequential run of the same frames

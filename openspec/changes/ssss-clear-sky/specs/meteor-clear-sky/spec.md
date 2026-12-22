## ADDED Requirements

### Requirement: Clear-sky share per frame
During detection, SSSS SHALL measure the clear-sky share of every frame. The frame is divided into a grid of tiles (12 × 8 on the long × short side). A tile counts as clear when:
- it holds point-like stars (compact, roughly round local maxima of a plausible size) at a density above a minimum;
- its background varies little across the tile.

The share is the number of clear tiles over the number of tiles inside the valid image circle. SSSS SHALL store the share and the tile mask per frame in the run state. Measuring SHALL NOT decode the frame a second time.

#### Scenario: Clear frame
- **WHEN** a synthetic frame has stars on a smooth background everywhere
- **THEN** its clear-sky share is above 90 %

#### Scenario: Clouded frame with noise
- **WHEN** a synthetic frame has a bright, structured cloud layer with noise and stars only in one corner tile region
- **THEN** its clear-sky share is below 20 %, even though a plain peak count finds thousands of maxima

#### Scenario: Detection unchanged
- **WHEN** the same frames are detected with and without the measurement
- **THEN** the trails and their classes are identical

### Requirement: Plate solving skips clouded frames
The solve plan SHALL NOT hand frames with a clear-sky share below the threshold (default 30 %) to Siril. Among candidates, it SHALL try frames in order of clear-sky share. Skipped frames SHALL be treated like unsolvable frames, so they get a WCS derived from their setup where the plan allows it. The log SHALL name how many frames were skipped as clouded. Frames without a measured share (older runs) SHALL be handled as before.

#### Scenario: Clouded position
- **WHEN** a camera position has 200 frames, 190 of them below 30 % clear sky
- **THEN** at most the 10 clearer frames are handed to Siril, and the log says "190 Bilder bewölkt – nicht gelöst"

#### Scenario: Older run without measurement
- **WHEN** the run state holds no clear-sky shares
- **THEN** the plan behaves exactly as before

### Requirement: Clear-sky share in the review
The review SHALL show the clear-sky share of a trail's frame as a column. It SHALL offer a filter "nur Bilder mit mindestens N % klarem Himmel". The trail CSV SHALL contain the share. No trail SHALL be reclassified or hidden by default because of the share.

#### Scenario: Filter
- **WHEN** the user sets the filter to 50 %
- **THEN** only trails of frames with at least 50 % clear sky are listed, and clearing the filter shows all again

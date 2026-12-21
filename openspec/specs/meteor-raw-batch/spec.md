# meteor-raw-batch Specification

## Purpose
TBD - created by archiving change ssss-raw-batch-detection. Update Purpose after archive.
## Requirements
### Requirement: RAW folder input
SSSS SHALL accept a folder of camera RAW files (all formats Siril converts) as a third input type, next to a PPPP panel and a folder of registered FITS. Only files of one camera model and one image size SHALL be processed in one run; if the folder contains several groups (camera model or image size as reported by `camera_info`), SSSS SHALL stop before converting and list the groups.

#### Scenario: Mixed cameras
- **WHEN** the folder contains NEFs of a Z 7II (8288 × 5520) and a Z5 II (6064 × 4040)
- **THEN** SSSS converts nothing and the log lists both groups with their file counts

### Requirement: Batch processing
SSSS SHALL process the series in batches of N frames (default 40, adjustable). Consecutive batches SHALL overlap by M frames (default 4) so that every frame has neighbours for its reference. Per batch, SSSS SHALL convert the batch's RAW files with debayer, register them only if registration is switched on (see "Fixed tripod without registration"), detect trails, store the results and then delete the batch's converted and registered FITS. All Siril calls SHALL go through `siril_adapter`.

#### Scenario: Only one batch on disk
- **WHEN** a series of 427 frames is processed with N = 40
- **THEN** at no time are converted or registered FITS of more than one batch present in the work folder

### Requirement: Fixed tripod without registration
Registration SHALL be off by default for RAW folders. Without registration the frames stay in camera geometry: the batch median keeps the static foreground and removes the stars, which move from frame to frame; trail coordinates, crops and the meteor master are in camera geometry. The star FWHM SHALL then be measured on single frames (median of three frames of the batch, minor axis, so slightly trailed stars count with their width across the trail). With registration switched on (tracked exposures), all batches SHALL be registered against one common reference frame as described in "Reference frame selection" and "Common reference geometry".

#### Scenario: Foreground edge on a fixed tripod
- **WHEN** a night on a fixed tripod contains a tree line at the horizon
- **THEN** without registration the tree line produces no trail, while meteors in the same frames are found

#### Scenario: Whole night on a fixed tripod
- **WHEN** frames hours apart are processed without registration
- **THEN** no batch fails because frames cannot be aligned to a distant reference frame

#### Scenario: Trailed stars
- **WHEN** stars in a 10 s exposure are trailed to 1.5 × their width
- **THEN** the measured FWHM equals the width across the trail within 10 %

#### Scenario: Frame reported once
- **WHEN** a frame lies in the overlap of two batches
- **THEN** its trails appear exactly once in the result list

### Requirement: Reference frame selection
With registration switched on and unless the user sets one, SSSS SHALL choose the common reference frame by star count: it SHALL convert up to 12 candidate frames spread evenly over the middle half of the series, count the stars in each and take the frame with the most stars (on a tie the one closest to the middle). The counts and the choice SHALL be logged and cached in the work folder, so that a rerun on the same input does not convert the candidates again. If no candidate can be evaluated, the middle frame SHALL be used.

#### Scenario: Cloudy middle frame
- **WHEN** the middle frame of the series shows 2 stars and another candidate shows 800
- **THEN** the candidate with 800 stars becomes the reference and every batch is registered against it

#### Scenario: Cached choice
- **WHEN** a run is started again on the same RAW files
- **THEN** the reference frame is taken from the cache without converting candidates

### Requirement: Common reference geometry
With registration switched on, all batches SHALL be registered against one common reference frame of the whole series (see "Reference frame selection"), so that trail coordinates of all batches and the meteor master share one geometry. Without registration, the common geometry is the camera geometry.

#### Scenario: Coordinates comparable across batches
- **WHEN** the same star is measured in a registered frame of batch 1 and of batch 5
- **THEN** its pixel position differs by less than 1 px

### Requirement: Local reference per batch
The comparison image for a frame in batch processing SHALL be the median of the (registered or converted) frames of its batch, including the overlap frames. A batch SHALL contain at least 5 frames; a shorter last batch SHALL be merged into the previous one.

#### Scenario: Meteor not in its own reference
- **WHEN** a bright meteor is visible in frame k only
- **THEN** the reference at the meteor's pixels equals the sky background within the noise

#### Scenario: Short last batch
- **WHEN** 43 frames are processed with N = 40
- **THEN** there is one batch of 43 frames, not a batch of 3

### Requirement: Trail crops for list and master
For every reported trail, SSSS SHALL store the full-resolution difference crop (frame − batch reference, all channels) around the trail mask, with its position in the common geometry, before the batch's FITS are deleted. The result list cutouts and the meteor master SHALL be built from these crops, so no full frames need to be kept. Changing the selection or class of a trail after the run SHALL NOT require converting again.

#### Scenario: Master after batch run
- **WHEN** the batch run found 12 meteors and the user builds the master
- **THEN** the master has the size of the common reference frame and contains the 12 trails at their positions, built from the stored crops

#### Scenario: Reclassified trail
- **WHEN** the user changes an "unsicher" trail to "meteor" after the run and builds the master
- **THEN** that trail is included without any Siril call

### Requirement: Folder with meteor frames
After detection and again when the meteor master is built, SSSS SHALL place the source image (RAW file, or the input FITS for the other input types) of every frame with at least one selected trail into `meteors/meteor_frames/`, as a hard link or, if that is not possible, as a copy. Existing files there SHALL NOT be removed or overwritten. The number of placed files SHALL be logged.

#### Scenario: Frames after a run
- **WHEN** a batch run selects meteors in DSC_2504.NEF and DSC_2614.NEF
- **THEN** `meteors/meteor_frames/` contains DSC_2504.NEF and DSC_2614.NEF and the originals are unchanged

#### Scenario: Selection changed later
- **WHEN** the user selects an additional trail in DSC_2700.NEF and builds the master
- **THEN** DSC_2700.NEF is added to `meteors/meteor_frames/` and the files placed before remain

### Requirement: Resume and cancel
SSSS SHALL write a state marker per finished batch, including its results. A rerun on the same folder and output SHALL skip finished batches. Cancelling SHALL stop after the current Siril command and leave finished batches intact.

#### Scenario: Resume after cancel
- **WHEN** a run is cancelled during batch 6 and started again
- **THEN** batches 1–5 are not converted again and processing starts with batch 6

### Requirement: Originals untouched
RAW files SHALL never be modified, moved or deleted. Batch input SHALL be provided to Siril through links or copies in the work folder.

#### Scenario: Cleanup
- **WHEN** a batch is finished and cleaned up
- **THEN** all RAW files in the input folder still exist with unchanged size and modification time

### Requirement: Batch timings stored
For every finished batch the RAW-batch run SHALL store in the batch state the wall-clock seconds for conversion (including registration when switched on), batch median, detection and the whole batch, together with the number of frames of the batch and the worker count. The timings SHALL survive a restart of the run and SHALL be readable without Siril.

#### Scenario: Runtime per frame
- **WHEN** a run of 2433 frames has finished
- **THEN** the sum of the batch times divided by the number of frames gives the runtime per frame, split into conversion, median and detection

#### Scenario: Older run
- **WHEN** a run was made before timings were stored
- **THEN** reading its state works and the timings are reported as unknown


# meteor-detection Specification

## Purpose
TBD - created by archiving change meteors-tool. Update Purpose after archive.
## Requirements
### Requirement: Input sources
The tool SHALL accept a WFPPPP panel (registered images from step 300, regenerated without auto-delete if missing) or a folder of registered FITS with an optional solved image.

#### Scenario: Missing registered images
- **WHEN** a panel's step 300 output was auto-deleted
- **THEN** it is regenerated without enabling auto-delete

### Requirement: Difference-based detection
Detection SHALL compare each image to the panel stack (uncropped) or, otherwise, the median, evaluate the difference per image, and mask stars and foreground (sky mask).

#### Scenario: No stack available
- **WHEN** no panel stack exists
- **THEN** the median is used as comparison image

### Requirement: Streak finding
Elongated streaks SHALL be found by principal-axis analysis; dashed streaks SHALL be merged.

#### Scenario: Dashed trail
- **WHEN** a dashed trail spans several segments
- **THEN** it is reported as one candidate

### Requirement: Adjustable thresholds
Thresholds SHALL be adjustable per lens and ISO, with preview.

#### Scenario: Tuning
- **WHEN** the user changes a threshold
- **THEN** the preview shows the resulting detections

### Requirement: Classification
Each streak SHALL be classified as meteor, satellite (across the image or into the neighbouring frame), aircraft (dashed), or uncertain. Using the WCS it SHALL be assigned to a radiant (Geminids and other major showers) or marked sporadic.

#### Scenario: Geminid
- **WHEN** a streak's backward extension passes near the Geminid radiant
- **THEN** it is assigned to the Geminids with its radiant distance

### Requirement: Result list and export
The list SHALL show image, time, class, shower, length, radiant distance and a crop. Selection and class SHALL be editable. Export SHALL be CSV.

#### Scenario: Reclassify
- **WHEN** the user changes a streak's class
- **THEN** the list updates and exports reflect the change

### Requirement: Meteor master per panel
Selected streaks SHALL be combined from the difference images by maximum into one registered image with WCS, additionally in the stack's crop (same geometry as the export, for Hugin) and as TIFF via Siril. N panels produce N masters stored in `meteors/`.

#### Scenario: Five panels
- **WHEN** five panels have selected meteors
- **THEN** five masters exist, each in `meteors/` of its panel

### Requirement: Use as separate layer
The master SHALL serve as its own layer above the star-sky stack, stretchable separately and composited per panel like the stacks; the foreground comes from the foreground panel.

#### Scenario: Panorama layer
- **WHEN** masters are used in Hugin
- **THEN** they share the stack geometry and combine like the stacks


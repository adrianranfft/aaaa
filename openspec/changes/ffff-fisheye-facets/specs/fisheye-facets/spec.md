## ADDED Requirements

### Requirement: Facet geometry and lens model
FFFF SHALL describe each facet as a virtual rectilinear camera with an id, a width and height in pixels, a horizontal field of view below 180°, and a yaw, pitch and roll relative to the fisheye's optical axis. The rotation is R = Ry(yaw) · Rx(pitch) · Rz(roll); positive yaw turns right, positive pitch turns up, and positive roll turns clockwise in the preview. The lens model SHALL come from a DDDD lens profile when one matches the image geometry. Otherwise FFFF SHALL use an approximate equidistant or ZPN model and mark it as `approximate` in every output.

#### Scenario: Centre facet maps to the image centre
- **WHEN** a facet with yaw = pitch = roll = 0 is mapped
- **THEN** its centre pixel maps to the fisheye's optical centre and the facet is not mirrored

#### Scenario: Round trip of rays
- **WHEN** a ray inside the valid field is projected into the fisheye and back
- **THEN** the direction differs by less than 1e-5 rad

#### Scenario: No matching profile
- **WHEN** no DDDD profile matches the image size and camera
- **THEN** the approximate model is used and the manifest and log say "approximate"

### Requirement: Inverse mapping with validity mask
FFFF SHALL compute, for each facet pixel, the source position in the fisheye by inverse mapping (facet pixel → ray → fisheye pixel). It SHALL compute this map once per combination of lens model, source geometry and facet, and reuse it for all images. Every facet SHALL get a validity mask that separates missing data (outside the sensor or the model's valid angle) from dark sky. Colour channels SHALL be resampled together and without tone changes. The data type SHALL be kept (16-bit stays 16-bit, float stays float).

#### Scenario: A great circle stays straight
- **WHEN** a synthetic great-circle trail is reprojected into a facet
- **THEN** it is a straight line within 1 facet pixel

#### Scenario: Overlapping facets agree
- **WHEN** the same sky direction lies in two overlapping facets
- **THEN** both facets map it to the same fisheye position within 1e-5 rad

#### Scenario: Invalid area
- **WHEN** a facet pixel lies outside the sensor or beyond the valid angle
- **THEN** its value is 0 and its mask value is 0; it never holds NaN

### Requirement: Layout, preview and coverage
FFFF SHALL save a layout (lens model reference, facet defaults, list of facets) as JSON, separately from the lens profile. The preview SHALL draw each facet's real border, computed with the same mapping, onto a representative fisheye image. It SHALL show the facet ids and centres, and it SHALL show coverage (share of the valid fisheye with 0, 1 or 2+ facets).

The layout SHALL start from a grid from a full-frame-equivalent focal length (default 24 mm): as soon as an image or folder is chosen, FFFF SHALL create the grid from the first image and compute the preview, without a button press. It SHALL create the grid again when the image, the lens model or the focal length changes, as long as the user has not edited, loaded or otherwise replaced the grid by hand; a hand-made layout SHALL be kept. There SHALL be no fixed start layout; before an image is chosen the facet list is empty. After the regular grid, FFFF SHALL fill the remaining gaps of the valid area (or of the sky mask, when one is given) automatically with extra facets of the same size, each aimed at the centre of the largest uncovered region, until less than 1 % of the valid area is uncovered, no extra facet adds at least 0.5 % of it, or 12 extra facets are placed. The same gap fill SHALL be available for any layout through a button.

The facet list and the preview SHALL be linked: selecting a facet in the list SHALL highlight its border in the preview, and clicking into the preview SHALL select a facet that contains the clicked point in the list (the one whose centre is nearest; clicking the same spot again moves to the next facet there). The preview SHALL be computed automatically and recomputed after every change of image, lens model or layout, so that it never shows coverage of an earlier layout.

#### Scenario: Corners of a wide fisheye
- **WHEN** the 24 mm grid of a fisheye leaves the image corners without a facet
- **THEN** extra facets are added over the corners, the share of the valid area without a facet is below 1 % or no further facet would cover at least 0.5 %, and the log names the number of extra facets

#### Scenario: Grid without gaps
- **WHEN** the regular grid already covers the valid area
- **THEN** no extra facet is added

#### Scenario: Selection in the list
- **WHEN** the user selects a facet in the list while a preview is shown
- **THEN** that facet's border is drawn highlighted in the preview and every other border stays as it was

#### Scenario: Image chosen
- **WHEN** the user chooses an image or a folder and has not touched the layout
- **THEN** FFFF creates the grid for the chosen focal length with gaps filled, fills the facet list and shows the preview with coverage, without a further button press

#### Scenario: Hand-made layout kept
- **WHEN** the user has loaded or edited a layout and then chooses another image or focal length
- **THEN** the layout is kept and only the preview is recomputed for it

#### Scenario: Layout replaced after a preview
- **WHEN** a preview is shown and the user edits a facet, removes one or loads a layout
- **THEN** the preview and the coverage line show the new layout, not the earlier one

#### Scenario: Click into the preview
- **WHEN** the user clicks a point of the preview that lies in two facets
- **THEN** the facet with the nearer centre is selected in the list and its fields are filled; a second click on the same point selects the other facet

#### Scenario: Preview matches export
- **WHEN** the preview border of a facet is compared with the edge of its exported validity mask
- **THEN** they agree within 2 source pixels

#### Scenario: Invalid layout
- **WHEN** a layout has duplicate ids, a non-positive size or a field of view of 180° or more
- **THEN** FFFF refuses it with a German message before processing anything

### Requirement: Export, manifest and resume
FFFF SHALL export each facet of each image as a 16-bit TIFF or FITS. Files SHALL go to one folder per facet, named chronologically, so that each folder can be used as a Siril sequence. FFFF SHALL write the masks once per facet, plus a run config, the lens model, a manifest (JSONL: source, facet, time, output, layout hash, status, warnings) and a log. Originals SHALL never be modified. Files SHALL be written to a temporary name and renamed when complete. Resume SHALL skip only outputs listed as complete in the manifest with the same layout hash. FFFF SHALL NOT copy a WCS from the source; it writes a facet WCS only when one is derived or solved.

#### Scenario: Interrupted run
- **WHEN** a batch is cancelled and started again with the same layout
- **THEN** complete outputs are not computed again and partial outputs are replaced

#### Scenario: Layout changed
- **WHEN** the layout or lens model changes between runs
- **THEN** no earlier map or output is reused

### Requirement: FFFF tool and CLI
FFFF SHALL be a separate tool:
- launcher `FFFF_Fisheye_Facet_Flattening_Facility.py` in the project root;
- package `ffff/`;
- window title "FFFF – Fisheye Facet Flattening Facility";
- tkinter UI in German with English translation.

It SHALL offer `python -m ffff preview` and `python -m ffff split` (with `--dry-run` and `--resume`) on the CLI. Exit codes: 0 complete, 1 partial failure, 2 configuration error, 130 cancelled.

#### Scenario: Dry run
- **WHEN** `split --dry-run` runs on a folder
- **THEN** it lists files, facets and estimated disk space and writes nothing

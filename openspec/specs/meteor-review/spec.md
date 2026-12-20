# meteor-review Specification

## Purpose
TBD - created by archiving change ssss-review-overlay. Update Purpose after archive.
## Requirements
### Requirement: Full-frame overlay preview
SSSS SHALL show, in addition to the existing cutout preview, a full-frame preview of the frame of the selected trail with all trails of that frame outlined in red. The selected trail SHALL be highlighted, deselected trails SHALL be drawn differently from selected ones. The preview SHALL support zoom with the mouse wheel and pan by dragging; when zoomed in to at least preview resolution, the full-resolution trail crops SHALL be drawn at their positions.

#### Scenario: Overlay of all trails
- **WHEN** the user selects a trail in a frame that has three trails
- **THEN** the full-frame preview shows that frame with three red outlines, the selected one highlighted

#### Scenario: Cutout preview kept
- **WHEN** a trail is selected
- **THEN** the existing cutout preview is still shown unchanged

### Requirement: Stored preview images
For every frame with at least one trail, SSSS SHALL store a downscaled 8-bit preview image (default width 2000 px) and its scale factor. In batch runs it SHALL be written before the batch's intermediate files are deleted.

#### Scenario: Batch run keeps previews
- **WHEN** a batch with one hit frame finishes and its folder is deleted
- **THEN** a preview of the hit frame exists and no preview exists for frames without trails

### Requirement: Keyboard review
The review SHALL be fully usable with the keyboard, without the mouse. After a detection the trail list SHALL have the keyboard focus with the first row active. Keys:
- Up/Down: previous/next trail (both previews follow)
- Left/Right: first trail of the previous/next frame with trails
- X: toggle the selection of the active trail(s); Space does the same
- Shift+X: toggle all trails of the current frame
- P: select, U: deselect (explicit, like pick/unflag in photo tools)
- An option "Nach Auswahl weiter" (off by default): after X, P or U the next trail becomes active
- +/−: zoom the full-frame preview in/out around the trail, 0: fit
The keys SHALL be listed in a help line in the review area. In addition, a help window (button "Hilfe" and key F1 or ?) SHALL describe the operation: workflow from detection to master, all keys, the meaning of the classes, the selection column and the `meteor_frames/` folder. Its text SHALL be German with an English translation.

#### Scenario: Open help with F1
- **WHEN** the user presses F1 in the SSSS window
- **THEN** a help window with the description of the operation opens and can be closed with Escape

#### Scenario: Deselect with X
- **WHEN** a trail is active and selected and the user presses X
- **THEN** it is deselected, its row and overlay show that at once, and the list stays on that row

#### Scenario: Deselect a whole frame
- **WHEN** a frame has two selected trails and the user presses Shift+X
- **THEN** both trails are deselected

#### Scenario: Auto-advance
- **WHEN** "Nach Auswahl weiter" is on and the user presses X
- **THEN** the selection is toggled and the next trail becomes active

### Requirement: Language selection in SSSS
SSSS SHALL offer a language selector (Deutsch/English) in its window, like PPPP. Changing it SHALL save the language in the shared configuration and rebuild the window without a restart.

#### Scenario: Switch to English
- **WHEN** the user selects English
- **THEN** the window is rebuilt in English and the next start of any tool uses English

### Requirement: Synchronised meteor frames folder
SSSS SHALL keep `meteors/meteor_frames/` equal to the frames with selected trails. It SHALL record every file it creates there in a manifest and SHALL delete only manifest-listed files whose size and modification time still match, whose path lies inside `meteor_frames/` and differs from the source path. Files not created by SSSS and all original images SHALL never be modified or deleted.

#### Scenario: Deselected frame removed
- **WHEN** a frame exported earlier is deselected and the folder is synchronised
- **THEN** its file in `meteor_frames/` is removed and the original is unchanged

#### Scenario: Foreign file kept
- **WHEN** `meteor_frames/` contains a file the user put there
- **THEN** synchronisation does not touch it


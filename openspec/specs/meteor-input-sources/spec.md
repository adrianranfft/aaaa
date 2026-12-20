# meteor-input-sources Specification

## Purpose
TBD - created by archiving change ssss-projects. Update Purpose after archive.
## Requirements
### Requirement: Folder-only input sources
SSSS SHALL offer exactly two input sources: a folder of registered FITS (with an optional solved image for the radiant assignment) and a folder of RAW files. SSSS MUST NOT offer a PPPP panel or PPPP project as input, and MUST NOT load or create PPPP project data.

#### Scenario: Input choice
- **WHEN** the SSSS window opens without a project
- **THEN** the input section shows "Ordner mit registrierten FITS" (selected) and "Ordner mit RAW-Dateien", and no "PPPP-Panel" option

#### Scenario: No PPPP side effects
- **WHEN** a detection runs on either folder input
- **THEN** SSSS runs no PPPP pipeline step and writes its results only below `<input folder>/meteors/`

### Requirement: Master without stack crop
The meteor master SHALL be written in the geometry of the input frames (unregistered mode) or of the sky reference frame (registered mode). A cropped copy in PPPP stack geometry MUST NOT be produced.

#### Scenario: Master from FITS folder
- **WHEN** the user creates the meteor master from a FITS folder input
- **THEN** only the masters of the chosen mode are written, without a cropped variant

### Requirement: SSSS is not opened from PPPP
PPPP MUST NOT offer a button or menu entry that opens SSSS, and no module in `pppp/` SHALL import from `ssss/`. SSSS is opened through its launcher `SSSS_Shooting_Star_Streak_Scanner.py`.

#### Scenario: PPPP main window
- **WHEN** the PPPP main window is shown
- **THEN** there is no "SSSS …" button, while the "DDDD …" button remains


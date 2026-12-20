# ssss-project Specification

## Purpose
TBD - created by archiving change ssss-projects. Update Purpose after archive.
## Requirements
### Requirement: Project file per run
Every SSSS run SHALL be stored as a project file `ssss_project.json` in its output folder `<input folder>/meteors/`. The file SHALL contain a format version, the input type (FITS folder or RAW folder), the input folder, the optional solved image, the detection parameters and meteor shower, the worker count, the RAW batch settings (batch size, overlap, register, prefetch), the master mode, the reference frame, the frame list of the run and every trail with all its fields including `selected`. Paths inside the input folder SHALL be stored relative to the project file, so the input folder can be moved as a whole.

#### Scenario: Project after detection
- **WHEN** a detection on `D:/Geminiden` finishes
- **THEN** `D:/Geminiden/meteors/ssss_project.json` exists and holds the settings and all found trails

#### Scenario: Moved input folder
- **WHEN** the folder `D:/Geminiden` is moved to `E:/Archiv/Geminiden` and the project is opened there
- **THEN** input, crops and meteor frames are found at the new location

### Requirement: Automatic saving
SSSS SHALL save the project without a separate save action: after a detection, after a change of the selection (debounced together with the update of `meteor_frames`), after a change of master mode or reference frame, and after creating a master. Saving SHALL be atomic (temporary file, then replace), so an interrupted save leaves the previous file intact.

#### Scenario: Selection kept
- **WHEN** the user deselects three trails and closes the window
- **THEN** after reopening the project these three trails are still deselected

### Requirement: Open a project
The input section SHALL contain a row "SSSS-Projekt" with a list of the recently opened or created projects (at most 10, stored in the SSSS configuration, missing ones dropped) and a button "Öffnen …" that accepts a `ssss_project.json` or a folder containing one (directly or in `meteors/`). Opening SHALL restore all stored settings in the window and show the stored trail list with its selection, without running the detection. If frames or crops are missing, the list SHALL still open, and the affected previews SHALL show a notice instead of failing.

#### Scenario: Reopen a RAW run
- **WHEN** the user opens the project of a finished RAW run of 2000 frames
- **THEN** the list with all trails and their selection appears without converting or detecting anything, and the previews come from the stored crops

#### Scenario: Project of an unknown version
- **WHEN** the project file has a newer format version than SSSS supports
- **THEN** SSSS shows a message and opens nothing

### Requirement: Existing project on input choice
When the user chooses an input folder whose `meteors/` folder already contains a project, SSSS SHALL offer to open that project.

#### Scenario: Folder with project
- **WHEN** the user picks a RAW folder that was analysed before
- **THEN** SSSS asks whether to open the existing project; "Ja" opens it, "Nein" keeps only the folder choice

### Requirement: Re-detection in an opened project
When a project with trails is open, "Erkennen" SHALL ask for confirmation before the trail list and its selection are replaced. RAW runs SHALL keep their existing resume behaviour (finished batches are reused when the settings are unchanged).

#### Scenario: Re-detect with changed threshold
- **WHEN** the user changes a detection parameter in an opened project and clicks "Erkennen"
- **THEN** SSSS warns that the reviewed selection will be replaced and only continues after confirmation


## MODIFIED Requirements

### Requirement: Project file per run
Every SSSS run SHALL be stored as a project file `ssss_project.json` in its output folder `<input folder>/meteors/`. The file SHALL contain a format version, the input type (FITS folder or RAW folder), the input folder, the optional solved image, the detection parameters and meteor shower, the radiant tolerance, the shower filter of the master (on/off), the worker count, the RAW batch settings (batch size, overlap, register, prefetch), the master mode, the reference frame, the master file name entered by the user (empty = automatic), the master file format and TIF bit depth, the file name of the last registered master, the active step tab, the frame list of the run and every trail with all its fields including `selected`. Paths inside the input folder SHALL be stored relative to the project file, so the input folder can be moved as a whole. Project files without the shower filter or the active step tab SHALL open with the filter off and the step tab derived from the preconditions (review when trails exist).

#### Scenario: Project after detection
- **WHEN** a detection on `D:/Geminiden` finishes
- **THEN** `D:/Geminiden/meteors/ssss_project.json` exists and holds the settings and all found trails

#### Scenario: Moved input folder
- **WHEN** the folder `D:/Geminiden` is moved to `E:/Archiv/Geminiden` and the project is opened there
- **THEN** input, crops and meteor frames are found at the new location

#### Scenario: Older project file
- **WHEN** a project saved before this change is opened
- **THEN** it opens with the shower filter off, the stored radiant tolerance from its detection parameters, and the tab "3 Prüfung" shown

## ADDED Requirements

### Requirement: Step tabs in a fixed order
The SSSS window SHALL arrange its work in five step tabs in this fixed order: "1 Eingang", "2 Erkennung", "3 Prüfung", "4 Meteor-Master", "5 Kontrolle". The header (help, language) SHALL stay above the tabs, and the log panel SHALL stay below the tabs, visible in every step.

- **1 Eingang**: SSSS project (recent list, "Öffnen …"), input type and folder (registered FITS or RAW with batch, overlap, register, prefetch), optional solved image.
- **2 Erkennung**: detection parameters, strictness, worker count, RAM share, "▶ Erkennen" and "Abbrechen".
- **3 Prüfung**: class tabs, trail list, keys line, buttons for mark/unmark/select/class, cutout with master status, and full-frame overlay.
- **4 Meteor-Master**: master mode, reference frame, focal length, projection, DDDD lens, plate-solve plan, shower, radiant tolerance, shower filter, "Meteor-Master erstellen" and "Abbrechen".
- **5 Kontrolle**: radiant check view of the registered master (see `meteor-radiant-check`).

#### Scenario: Window opens
- **WHEN** SSSS starts without a project
- **THEN** the tab "1 Eingang" is shown and the log panel is visible below it

#### Scenario: Log stays visible
- **WHEN** the user switches from "2 Erkennung" to "3 Prüfung" during a running detection
- **THEN** the log keeps showing the detection's progress

### Requirement: Tabs unlock by preconditions
A step tab SHALL be selectable only when its preconditions are met; otherwise it SHALL be shown disabled. "2 Erkennung" requires an input folder (FITS or RAW). "3 Prüfung" and "4 Meteor-Master" require a trail list (from a detection or an opened project). "5 Kontrolle" requires a registered master of the current project (file present). A tab that was reachable SHALL stay reachable as long as its precondition holds, so any step can be repeated. A hint line above the tab bar SHALL name the missing precondition of the first disabled tab.

#### Scenario: Before detection
- **WHEN** the user has chosen a RAW folder but not yet run a detection
- **THEN** "1 Eingang" and "2 Erkennung" are selectable, "3 Prüfung", "4 Meteor-Master" and "5 Kontrolle" are disabled

#### Scenario: After detection
- **WHEN** a detection finishes with trails
- **THEN** "3 Prüfung" and "4 Meteor-Master" become selectable and SSSS switches to "3 Prüfung"

#### Scenario: Back to detection
- **WHEN** the user is in "4 Meteor-Master" and selects "2 Erkennung"
- **THEN** the detection settings are shown and can be changed and run again, with the existing confirmation before the trail list is replaced

#### Scenario: Opened project with registered master
- **WHEN** a project is opened whose output folder contains the registered master
- **THEN** all five tabs are selectable

### Requirement: Switch to the result after a step
After a step finishes successfully SSSS SHALL switch to the tab that shows its result: after a detection to "3 Prüfung", after a registered master to "5 Kontrolle". After an unregistered master SSSS SHALL stay in "4 Meteor-Master" and name the written files in the log.

#### Scenario: Registered master built
- **WHEN** "Meteor-Master erstellen" in registered mode finishes
- **THEN** SSSS shows "5 Kontrolle" with the new check view

### Requirement: Keys in the review tab only
The review keys (M, U, Shift+M, Shift+U, arrows, Strg+Tab for the class tabs and the others of `meteor-review`) SHALL act only while "3 Prüfung" is shown. Strg+1 … Strg+5 SHALL select step tab 1 … 5 when it is selectable.

#### Scenario: M outside the review
- **WHEN** the tab "4 Meteor-Master" is shown and the user presses M
- **THEN** no trail is marked

#### Scenario: Step shortcut
- **WHEN** a trail list exists and the user presses Strg+3
- **THEN** "3 Prüfung" is shown

### Requirement: Master file name in the master step
The master step SHALL have a field "Dateiname" for the file name of the master. Empty SHALL mean the automatic name `<name>_meteor_master_<mode>[_<shower>]` (shower suffix only with the shower filter). A given name SHALL be used as the file stem for the `.fit`, the `.tif` and the radiant check files; an extension `.fit`, `.fits` or `.tif` typed by the user SHALL be dropped, and characters not allowed in Windows file names (`<>:"/\|?*`) SHALL be replaced by `_`. Next to the field SSSS SHALL show the resulting file name, updated at once when the name, the mode, the shower or the shower filter changes. When a given name would overwrite an existing master file, SSSS SHALL ask before building; automatic names keep their current behaviour (replaced without asking).

#### Scenario: Automatic name
- **WHEN** the field is empty, the mode is registered and "Nur Spuren des Stroms" is on with shower Geminiden in project `Z5II`
- **THEN** the preview shows `Z5II_meteor_master_registriert_Geminiden.fit`

#### Scenario: Own name
- **WHEN** the user types `Geminiden 2026 Z5II.fit`
- **THEN** the preview shows `Geminiden 2026 Z5II.fit` and the master is written as `Geminiden 2026 Z5II.fit` and `.tif`, with the check image `Geminiden 2026 Z5II_radiantkontrolle.jpg`

#### Scenario: Existing file
- **WHEN** the given name already exists in the output folder
- **THEN** SSSS asks whether to overwrite it; "Nein" builds nothing

### Requirement: Master file format
The master step SHALL offer the file format "FIT + TIF" (default), "FIT" or "TIF", and for TIF the bit depth "16 Bit" (default) or "32 Bit (Float)". The TIF SHALL be written by SSSS itself, with or without Siril. The TIF SHALL be stored top row first (as Siril shows the image); 16 Bit SHALL scale the master's values linearly to 0–65535 (values in 0–1 by 65535, values above 1.5 taken as already in 0–65535; outside clipped), 32 Bit SHALL keep the values as 32-bit floats. A master with one colour channel SHALL become a greyscale TIF, with three channels an RGB TIF. With "TIF" only, no FIT SHALL be left in the output folder; the radiant check of a registered master SHALL still be created. The file name preview SHALL name every file that will be written. The bit depth selector SHALL be disabled when the format is "FIT".

#### Scenario: Without Siril
- **WHEN** SSSS runs without Siril and the user builds an unregistered master with "FIT + TIF" and 16 Bit
- **THEN** the output folder holds `<stem>.fit` and a 16-bit RGB `<stem>.tif`

#### Scenario: TIF only, 32 bit
- **WHEN** the user builds a registered master with "TIF" and "32 Bit (Float)"
- **THEN** the output folder holds `<stem>.tif` as 32-bit float TIF, `<stem>_radiantkontrolle.jpg` and `.json`, and no `<stem>.fit`; "5 Kontrolle" shows this master

#### Scenario: Preview
- **WHEN** the format is "FIT + TIF" with 16 Bit and the name is empty in project `Z5II`, registered mode
- **THEN** the preview reads `Z5II_meteor_master_registriert.fit` and `Z5II_meteor_master_registriert.tif` (16 Bit)

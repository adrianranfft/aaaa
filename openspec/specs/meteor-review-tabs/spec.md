# meteor-review-tabs Specification

## Purpose
TBD - created by archiving change ssss-review-class-tabs. Update Purpose after archive.
## Requirements
### Requirement: Class tabs in the review
The SSSS review SHALL show a row of tabs above the trail list in this order: "Kandidaten" (class meteor, selected, not confirmed; the class itself is still shown as "Meteor"), "Bestätigt" (confirmed meteors), "Abgelehnt" (class meteor, deselected, not confirmed), one tab for each further class in the order of the class list, then "Angewählt" (all selected trails) and "Alle" (all trails). Each tab title SHALL contain the number of trails it holds, e.g. "Satellit (96)". The list SHALL show only the trails of the active tab. After a detection or when a project is opened the "Meteor" tab SHALL be active with its first row focused (if it is empty: the first non-empty tab). A new class in the class list SHALL get its tab without further changes.

#### Scenario: Satellite tab
- **WHEN** a run has 119 meteors and 96 satellites and the user opens the "Satellit" tab
- **THEN** the list shows exactly the 96 satellite trails and the tab title reads "Satellit (96)"

#### Scenario: All tab
- **WHEN** the user opens the "Alle" tab
- **THEN** the list shows every trail of the run

#### Scenario: Reject in the Kandidaten tab
- **WHEN** the user presses U on a trail in the "Kandidaten" tab
- **THEN** the "Kandidaten" count drops by one, the "Abgelehnt" count rises by one and the trail keeps class "meteor"

#### Scenario: Rejected candidate marked again
- **WHEN** the user presses M on a trail in the "Abgelehnt" tab
- **THEN** it is selected and confirmed and listed in "Bestätigt"

### Requirement: Keys work within the tab
↑/↓, ←/→ (frame jump), M, U, Shift+M, Shift+U and the zoom keys SHALL work restricted to the rows of the active tab. Ctrl+Tab SHALL switch to the next tab and Ctrl+Shift+Tab to the previous one, from the list and from the full-frame preview. The full-frame preview SHALL still outline all trails of the frame, regardless of the tab.

#### Scenario: Frame jump inside a tab
- **WHEN** the "Flugzeug" tab is active and the user presses →
- **THEN** the first aircraft trail of the next frame that has an aircraft trail becomes active

#### Scenario: Switch tab with the keyboard
- **WHEN** the list has the focus on the "Kandidaten" tab and the user presses Ctrl+Tab
- **THEN** the next tab becomes active, its first row is focused and the list keeps the keyboard focus

### Requirement: Mark and unmark instead of toggling
The review SHALL have no toggle keys. Key M (marked) SHALL mark the active trail(s) as confirmed meteors: class "meteor", selected and confirmed; if the class was different, the note SHALL record the former class ("vorher: <class>"). Pressing M again SHALL change nothing. Key U (unmarked) SHALL deselect the active trail(s) and remove a confirmation; the class stays. Shift+M and Shift+U SHALL do the same for all trails of the active trail's frame. The keys X, Space and P SHALL no longer change the selection; the button "Auswahl an/aus" SHALL be replaced by "Markieren (M)" and "Abwählen (U)", and a double click on a row SHALL mark it. "Nach Auswahl weiter" SHALL apply after M and U. Changing the class with "Klasse ändern" SHALL remove the confirmation. The confirmation SHALL be stored with the trail in the SSSS project and the CSV (column "bestaetigt") and SHALL survive reopening the project. Later automatic classification steps (radiant assignment, future filters) SHALL NOT change the class or selection of a confirmed trail. This replaces the toggle keys (X, Space, Shift+X, P) of the keyboard requirement in change `ssss-review-overlay`.

#### Scenario: Mark in the Kandidaten tab
- **WHEN** the user presses M on a trail in the "Kandidaten" tab
- **THEN** it is selected and confirmed, the "Kandidaten" count drops by one and the "Bestätigt" count rises by one

#### Scenario: Meteor found among satellites
- **WHEN** the user presses M on a trail in the "Satellit" tab
- **THEN** its class is "meteor", it is selected and confirmed, its note says "vorher: Satellit", and it is listed in "Bestätigt"

#### Scenario: No toggle
- **WHEN** the user presses M twice on the same trail
- **THEN** it is still selected and confirmed

#### Scenario: Unmark a confirmed meteor
- **WHEN** the user presses U on a trail in the "Bestätigt" tab
- **THEN** it is deselected, no longer confirmed, and listed in "Kandidaten" after the tab is reopened

#### Scenario: Whole frame
- **WHEN** a frame has three trails and the user presses Shift+U on one of them
- **THEN** all three are deselected

#### Scenario: X no longer toggles
- **WHEN** the user presses X on a selected trail
- **THEN** its selection does not change

#### Scenario: Selection buttons keep confirmed meteors
- **WHEN** a confirmed meteor belongs to no shower and the user clicks "Nur Strom"
- **THEN** it stays selected and confirmed

#### Scenario: Confirmation survives reopening
- **WHEN** the user confirms three meteors, closes SSSS and opens the project again
- **THEN** the "Bestätigt" tab lists the three trails

### Requirement: Rows stay until the tab is switched
A trail whose class, selection or confirmation changes SHALL stay visible in the current tab, with its row updated, until the user switches or reopens the tab. The tab counts SHALL update immediately.

#### Scenario: Deselect in the Angewählt tab
- **WHEN** the "Angewählt" tab is active and the user deselects a trail with U
- **THEN** the row stays in place showing ☐, the title count drops by one, and the row is gone after switching tabs and back

### Requirement: Master status next to the cutout
To the right of the cutout preview SSSS SHALL show the master status of the active trail, colour-coded: green with "X" and "Master" when the trail is selected, red with "–" and "kein Master" when it is not. A confirmed meteor SHALL additionally show "bestätigt". The status SHALL update at once when the active trail or its selection changes (M, U, Shift+M, Shift+U, buttons). Without an active trail (e.g. empty tab) the status SHALL be neutral grey without text.

#### Scenario: Deselect while looking at the cutout
- **WHEN** the active trail is selected (green "X Master") and the user presses U
- **THEN** the status turns red and shows "– kein Master" without moving to another row

#### Scenario: Confirmed meteor
- **WHEN** the active trail is a confirmed meteor
- **THEN** the status is green and shows "X", "Master" and "bestätigt"


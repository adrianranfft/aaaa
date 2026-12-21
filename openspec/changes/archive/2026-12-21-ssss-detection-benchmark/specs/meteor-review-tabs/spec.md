## MODIFIED Requirements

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

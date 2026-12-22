## ADDED Requirements

### Requirement: Radiant check view of the registered master
After a registered master is built, SSSS SHALL create a radiant check view: the master, scaled down to at most 2000 px wide, with every trail that went into the master drawn at its position in master geometry. Trails that belong to the chosen shower SHALL be drawn green, others red. Each trail SHALL get its backward extension along its great circle (sampled, so the curvature of a fisheye projection is shown correctly) up to 70° from the trail end nearer to the radiant. The radiant of the chosen shower SHALL be marked and labelled when it lies inside the image. Red trails SHALL be labelled with the frame number of the file and their distance to the radiant in degrees.

#### Scenario: Geminid night
- **WHEN** the registered master of 2026-12-14 is built with shower Geminiden
- **THEN** the check view shows the green trails whose extensions meet at the marked radiant and the red sporadic trails with labels like "3674 54°"

#### Scenario: Radiant outside the image
- **WHEN** the radiant lies outside the master's field
- **THEN** the view has no radiant marker, the extensions still point towards it, and the summary says that the radiant is outside the image

### Requirement: Summary and list of off-radiant trails
The tab "5 Kontrolle" SHALL show the check view (scalable to the tab size), a summary line (trails in the master, of these within the tolerance, median distance to the radiant of the shower trails, separately for frames with an own plate solve and frames with a derived WCS) and a list of the trails off the radiant with file, time, distance and the kind of WCS (gelöst / abgeleitet). A double-click on a list entry SHALL show that trail in "3 Prüfung".

#### Scenario: Jump to a sporadic trail
- **WHEN** the user double-clicks the entry "DSC_3674.NEF 54°" in the list
- **THEN** SSSS switches to "3 Prüfung" and selects that trail in its class tab

#### Scenario: Registration doubt
- **WHEN** the median distance of the shower trails is below 2° for both solved and derived frames
- **THEN** the summary makes visible that solved and derived frames agree, so off-radiant trails are not explained by the registration

### Requirement: Saved check image
The check view SHALL be saved as `<master name>_radiantkontrolle.jpg` next to the master it belongs to and SHALL be recreated with every registered master. Opening a project whose output folder contains the check image SHALL show it in "5 Kontrolle" without recomputing; the summary and list SHALL be read from `<master name>_radiantkontrolle.json` beside the image, which holds the trails used and their results.

#### Scenario: Reopen
- **WHEN** a project with a registered master and its check image is opened
- **THEN** "5 Kontrolle" shows the stored image and the list without a new plate solve

### Requirement: Check geometry testable without Siril
The geometry of the check view (trail segments in master pixels, sampled great-circle extensions, radiant pixel, distances, summary) SHALL be computed by a function that needs only the trails, the frame WCS, the master WCS and the shower, without Siril and without Tk.

#### Scenario: Synthetic trails
- **WHEN** the function gets two synthetic trails, one on a great circle through the radiant and one at 30° from it
- **THEN** it returns the first as shower trail with distance near 0° and the second as off-radiant with distance near 30°

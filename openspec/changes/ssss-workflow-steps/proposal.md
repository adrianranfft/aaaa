## Why

The SSSS window shows everything at once: input, detection parameters, master mode, lens, plate-solve plan and the buttons "Erkennen" and "Meteor-Master erstellen" all sit in two frames above the review list. The order of the work (input → detection → review → master) is not visible, and building the master is hidden as one button in the detection frame. On 2026-12-14 (Z 7II, Geminids) the first registered master also showed that some trails do not come from the radiant. A manual check proved that these are sporadic meteors, not registration errors (154 of 173 confirmed meteors within 8° of the radiant, median 1.4°, solved and derived frames alike). That check should be part of SSSS, and the master should be able to keep only the trails of the chosen shower.

## What Changes

- The SSSS window becomes a workflow of five step tabs: **1 Eingang**, **2 Erkennung**, **3 Prüfung**, **4 Meteor-Master**, **5 Kontrolle**. A tab becomes available once its preconditions are met (input chosen, trails present, registered master built). Earlier tabs stay reachable, so a step can be repeated at any time. The log panel stays below all tabs.
- Building the master is its own step (tab 4) with all its settings: mode, reference frame, lens (focal length, projection, DDDD profile), plate-solve plan, radiant tolerance and the new shower filter.
- New option in the master step: **"Nur Spuren des Stroms"**. Only selected trails whose great circle passes within the radiant tolerance of the chosen shower's radiant (and that point away from it) go into the master. The user's selection is not changed. The filtered master gets its own file name with the shower name, so it does not overwrite the full master.
- New step tab **Kontrolle** for the registered master: a radiant check view of the master. It shows every trail in master geometry, coloured by shower membership, its backward extension along the great circle, the radiant marker, and the counts and median distance. A list names the trails off the radiant. A double-click on an entry jumps to the trail in the review. The view is saved as `<name>_radiantkontrolle.jpg` next to the master.
- The shower choice moves from the detection frame into the master step, because it is used there. The radiant tolerance moves along with it.

## Capabilities

### New Capabilities
- `ssss-workflow-steps`: step tabs of the SSSS window, their content, their unlock rules and the global log.
- `meteor-master-shower-filter`: the option to build the master from the trails of the chosen shower only.
- `meteor-radiant-check`: radiant check view of the registered master, its summary, list of off-radiant trails and the saved JPG.

### Modified Capabilities
- `ssss-project`: the project file also stores the shower filter (on/off) and the radiant tolerance; the active step tab is restored when a project is opened.

## Impact

- `ssss/app_ssss.py`: `_build` split into one builder per step tab; unlock logic; master settings and the shower filter in tab 4; new tab 5
- `ssss/radiant_check.py` (new): geometry of the check view (testable without Siril and without Tk) and rendering to JPG with PIL
- `ssss/sky_master.py`: `sky_master(..., keep=None)` filters the trails after the WCS of every frame is known and before warping
- `ssss/meteors.py`: helper for "trail belongs to shower" reused by filter and check
- `ssss/project.py`: new fields with defaults (older project files open unchanged)
- `i18n.py`: new UI texts
- tests: new `tests/test_radiant_check.py`, `tests/test_shower_filter.py`; project round trip
- Not affected: detection, classification, solve plan, the unregistered master's geometry

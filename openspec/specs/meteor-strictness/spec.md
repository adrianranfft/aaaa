# meteor-strictness Specification

## Purpose
TBD - created by archiving change ssss-strictness-levels. Update Purpose after archive.
## Requirements
### Requirement: Three strictness levels
SSSS SHALL offer the strictness levels "vorsichtig", "normal" and "streng" for the classification. Each level SHALL be a fixed set of `FilterParams` thresholds. "normal" SHALL be equal to the `FilterParams` defaults. The levels SHALL be ordered: on the same trails, every trail that a milder level takes out of the class meteor SHALL also be taken out by every stricter level. The level SHALL only affect the classification, not the detection or its stored results.

#### Scenario: Normal is the default
- **WHEN** no level is chosen
- **THEN** the classification uses the `FilterParams` defaults, and the result equals that of level "normal"

#### Scenario: Levels are ordered
- **WHEN** the same trails are classified with all three levels
- **THEN** the meteor-class trails of "streng" are a subset of those of "normal", and those of "normal" a subset of those of "vorsichtig"

### Requirement: Levels measured on the tuning sets
The thresholds of "vorsichtig" and "streng" SHALL be chosen with the benchmark on the tuning sets (2026-12-14 and 2026-12-13 Z 7II). "vorsichtig" SHALL lose no confirmed meteor there. "streng" SHALL remove clearly more rejected candidates than "normal", and its lost confirmed meteors SHALL be counted and named. For every level, the design SHALL record per tuning set: the rejected candidates removed, the confirmed meteors lost and the meteor-class count. The control set SHALL be measured once with the final values and not used for tuning.

#### Scenario: Numbers recorded
- **WHEN** the levels are fixed
- **THEN** the design holds a table with removed rejected candidates and lost confirmed meteors per level and tuning set

#### Scenario: Numbers shown to the user
- **WHEN** the user points at the level selection
- **THEN** the tooltip names the trade-off of each level with the measured numbers of the tuning sets and the data they come from

### Requirement: Level chosen in the app and stored in the project
The detection settings SHALL offer the level as a selection "Strenge" (vorsichtig / normal / streng), default "normal". A detection run SHALL classify with the chosen level. The project SHALL store the level under `strictness`. A project without this key SHALL load as "normal". The project version SHALL not change.

#### Scenario: Old project
- **WHEN** a project without `strictness` is loaded
- **THEN** the level shows "normal" and the project loads without a message

#### Scenario: Level stored
- **WHEN** the user picks "streng" and saves the project
- **THEN** the project file holds `strictness: "streng"`, and loading it again shows "streng"

### Requirement: Re-classification of a loaded project
Changing the level while a project is loaded SHALL re-classify its trails with the new level at once, without a new detection run, and SHALL refresh the tabs and counts. The log SHALL say how many trails changed class and how many candidates are left.

#### Scenario: Stricter level empties candidates
- **WHEN** a project is loaded and the user switches from "normal" to "streng"
- **THEN** the trails are re-classified, the "Kandidaten" count drops or stays, and the log names the number of changed trails

#### Scenario: No project loaded
- **WHEN** the level is changed without a loaded project
- **THEN** only the setting changes and it is used by the next detection run

### Requirement: Review decisions survive re-classification
A deselection by the user (key U, Shift+U, deselecting in the review) SHALL set `extra["rejected"]`. Confirming (key M) SHALL remove it. A manual class change SHALL set `extra["manual_cls"]`. Re-classification SHALL keep class and selection of confirmed trails, SHALL keep the class of trails with `extra["manual_cls"]`, and SHALL never select a trail with `extra["rejected"]`. A trail the user selected by hand outside the class meteor (bulk selection "Nur Strom") SHALL get `extra["picked"]` and stay selected. Every other trail SHALL be selected exactly when its new class is "meteor" and it is not rejected. Before the first re-classification of an older project, every deselected, unconfirmed trail of class "meteor" SHALL get `extra["rejected"]`. The tab "Abgelehnt" and the benchmark SHALL count a trail with `extra["rejected"]` as rejected, whatever its class.

#### Scenario: Rejection survives a round trip
- **WHEN** the user rejects a meteor candidate, switches to "streng" (the trail becomes `artefakt`) and back to "vorsichtig" (the trail becomes `meteor` again)
- **THEN** the trail is not selected and stays in the tab "Abgelehnt"

#### Scenario: Confirmed meteor unaffected
- **WHEN** a confirmed meteor would be taken out by "streng"
- **THEN** it keeps class "meteor" and stays selected

#### Scenario: Manual class kept
- **WHEN** the user sets a trail to class "flugzeug" by hand and then switches the level
- **THEN** the trail keeps class "flugzeug"

#### Scenario: New candidate after a milder level
- **WHEN** a trail of class `artefakt` that the user never touched becomes "meteor" under a milder level
- **THEN** it is selected and appears under "Kandidaten"

#### Scenario: Older project
- **WHEN** a project from before this change with deselected, unconfirmed meteor-class trails is re-classified
- **THEN** these trails get `extra["rejected"]` first and stay deselected

#### Scenario: Benchmark reads the flag
- **WHEN** a rejected trail has become class `artefakt` before the next `score`
- **THEN** `score` still takes it into the reference as "not a meteor"

### Requirement: What-if per level
`python -m ssss.benchmark whatif` SHALL accept `--stufe vorsichtig|normal|streng` and SHALL offer `--stufen` to print the figures of all three levels side by side. The figures are meteor-class count, rejected removed, confirmed lost and picks found. Nothing SHALL be written.

#### Scenario: Comparison of all levels
- **WHEN** `whatif --stufen` runs on a reviewed set
- **THEN** one table shows the three levels with removed rejected candidates and lost confirmed meteors, and the project, reference and benchmark folder are unchanged


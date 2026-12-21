# meteor-drifting-residues Specification

## Purpose
TBD - created by archiving change ssss-drifting-star-residues. Update Purpose after archive.
## Requirements
### Requirement: Drifting star-residue test
Classification SHALL count, for every trail, the OTHER frames within ±`drift_window` frames that hold a trail whose centre lies within `drift_radius` px of this trail's centre. A trail that is not confirmed, is at most `drift_max_len` px long, has a peak of at least `drift_min_peak` (difference image in noise units, as stored) and reaches at least `drift_min` such frames SHALL become class `artefakt` with the note "Sternreste – wandert mit dem Himmel" and SHALL not be preselected. The count SHALL be stored in `extra["drift_frames"]`. The rule SHALL be tested right after the "same place" rule and before all other rules. The thresholds SHALL live in `FilterParams`, not in `Params`, so stored RAW batch runs stay valid. `drift_min` = 0 SHALL switch the rule off.

#### Scenario: Pleiades residue in several frames
- **WHEN** short trails with peak 300 lie at centres 10–40 px apart in frames 100, 104 and 109, drift_radius = 60, drift_window = 30, drift_min = 2, drift_min_peak = 30
- **THEN** each of the three trails counts 2 frames and becomes `artefakt` with the note "Sternreste – wandert mit dem Himmel"

#### Scenario: Same spot much later
- **WHEN** two trails lie at the same centre in frames 100 and 400, drift_window = 30
- **THEN** neither counts the other and the rule does not apply

#### Scenario: Meteor alone
- **WHEN** a meteor trail has no other trail within drift_radius in the frames around it
- **THEN** its count is 0 and it keeps class `meteor`

#### Scenario: Long trail unaffected
- **WHEN** a trail longer than drift_max_len has company in 3 frames
- **THEN** the rule does not apply to this trail

#### Scenario: Faint trail unaffected
- **WHEN** short trails with peak 12 lie close together in frames 100, 104 and 109 and drift_min_peak = 30
- **THEN** they keep class `meteor`

#### Scenario: Confirmed meteor keeps its class
- **WHEN** a trail with `extra["confirmed"]` has company in 3 frames
- **THEN** it keeps class `meteor` and stays selected

#### Scenario: Rule switched off
- **WHEN** drift_min = 0
- **THEN** no trail is classified by this rule

### Requirement: Thresholds tuned on the tuning sets
The default values of `drift_radius`, `drift_window`, `drift_min`, `drift_max_len` and `drift_min_peak` SHALL be chosen on the tuning sets (2026-12-14 and 2026-12-13 Z 7II) with the benchmark. The goal is no lost confirmed meteor and as many rejected candidates removed as possible. The chosen values, the figures behind them and every remaining lost meteor SHALL be recorded in the design. The control set SHALL only be measured with the final values.

#### Scenario: Values recorded
- **WHEN** the thresholds are chosen
- **THEN** the design lists per tuning set the confirmed meteors lost, the rejected candidates removed and the open candidates removed

#### Scenario: Control set not used for tuning
- **WHEN** the control set is measured
- **THEN** its figures are reported, and the thresholds are not changed because of them in this change


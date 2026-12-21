# meteor-benchmark Specification

## Purpose
TBD - created by archiving change ssss-detection-benchmark. Update Purpose after archive.
## Requirements
### Requirement: Reference per data set
For every input folder (one night, one camera) SSSS SHALL keep a reference file `ssss_reference.json` in its output folder `meteors/`, outside `work/`, so that a new run or a restarted run does not remove it. The file SHALL contain a format version, the picked frames (file name, source folder, date added) and the trail verdicts. A trail verdict SHALL hold the file name, the trail end points, the geometry the coordinates refer to ("camera" or the reference frame of a registered run), the verdict ("meteor" or "kein") and its source and date. The reference SHALL only grow or be changed by an explicit user decision; scoring alone SHALL NOT remove entries.

#### Scenario: New run keeps the reference
- **WHEN** the user starts a new SSSS run on an input folder that has a reference
- **THEN** `ssss_reference.json` is unchanged after the run

#### Scenario: Newer format
- **WHEN** the reference file has a newer format version than the tool supports
- **THEN** the benchmark stops with a message and does not change the file

### Requirement: Import of picked frames
`init` SHALL create or extend the reference from a folder of picked frames by matching file names (case-insensitive, extension-independent) against the files of the input folder. Picked files that are not in the input folder SHALL be listed and ignored. The picked folder and its files SHALL NOT be modified.

#### Scenario: Picks matched
- **WHEN** the folder `Meteore/` holds 35 NEF files that all exist in the input folder
- **THEN** the reference lists 35 picked frames and the folder `Meteore/` is unchanged

#### Scenario: Unknown pick
- **WHEN** a picked file has no counterpart in the input folder
- **THEN** it is reported as unknown and not added

### Requirement: Picks are uncertain
A picked frame SHALL count as "meteor expected in this frame", not as a certain meteor. A picked frame without any trail of class "meteor" in a run SHALL be reported as "missed pick" with the trails of other classes in that frame, so the user can see whether SSSS did not detect it or classified it wrongly. `withdraw` SHALL remove a picked frame from the reference and record the withdrawal, so that a later `init` does not add it again.

#### Scenario: Missed but detected
- **WHEN** a picked frame has one trail of class "satellit" and none of class "meteor"
- **THEN** the report lists the frame as missed pick with "satellit" as the class found

#### Scenario: Withdrawn pick
- **WHEN** the user withdraws DSC_6018.NEF and runs `init` with the same folder again
- **THEN** DSC_6018.NEF is not a picked frame

### Requirement: Matching trails to verdicts
A trail of a run SHALL match a stored verdict when the file name and the geometry are the same, the distance of the trail midpoint to the stored line is at most max(20 px, 3 × trail width) and the directions differ by at most 5° (direction of travel ignored). A stored verdict SHALL be able to match several trails (a meteor split into segments). A trail matching verdicts "meteor" and "kein" SHALL count as conflict and be listed.

#### Scenario: Same meteor in a new run
- **WHEN** a run with changed thresholds finds a trail on DSC_3412.NEF whose end points differ by 6 px from a stored "meteor" verdict
- **THEN** the trail counts as confirmed meteor

#### Scenario: Other geometry
- **WHEN** the stored verdict comes from a run in camera geometry and the new run was registered
- **THEN** the verdict does not match and the trail counts as not reviewed

### Requirement: Scoring a run
`score` SHALL compare the trails of an SSSS project with the reference and report for the data set:
- picked frames: found (at least one trail of class "meteor" in the frame), missed (with the classes found instead), and the hit rate found / picked;
- trails of class "meteor": confirmed, rejected, not reviewed;
- precision on the reviewed trails (confirmed / (confirmed + rejected)) and the lower bound confirmed / all trails of class "meteor", always together with the number not reviewed;
- confirmed meteors outside class "meteor" (meteors the classification lost);
- frames, trails and runtime per frame when the run records them.
The report SHALL be written as text and as a CSV row; it SHALL NOT count not-reviewed trails as false positives.

#### Scenario: Unreviewed trails shown
- **WHEN** a run has 120 trails of class "meteor", 30 confirmed, 10 rejected and 80 not reviewed
- **THEN** the report states precision 30 / 40 on the reviewed trails, lower bound 30 / 120 and 80 not reviewed

### Requirement: Doubt sheets
`score` SHALL write contact sheets only for the open doubts: missed picks (preview of the frame with the trails of other classes, or the whole preview if there is no trail) and trails of class "meteor" without verdict. Trails and frames with a verdict SHALL NOT appear again.

#### Scenario: Second round
- **WHEN** the user has given verdicts for all doubts of the first round and runs `score` again on the same run
- **THEN** no doubt sheets are written and the report says that nothing is open

### Requirement: Verdict exchange with the review
`apply` SHALL write the known verdicts into the SSSS project: a matched "meteor" verdict SHALL make the trail confirmed (class "meteor", selected), a matched "kein" verdict SHALL deselect it and remove a confirmation; the class of a "kein" trail SHALL stay. Each applied verdict SHALL be stored in the trail (`extra["ref_verdict"]`). Before writing, a backup of the project file SHALL be made. `collect` SHALL take the user's review decisions back into the reference: a confirmed trail SHALL become a "meteor" verdict, a deselected, unconfirmed trail of class "meteor" SHALL become a "kein" verdict; a decision that differs from the applied `ref_verdict` SHALL replace the stored verdict (the newer user decision wins). `score` SHALL run `collect` first.

#### Scenario: Review only the new candidates
- **WHEN** the reference holds verdicts for 60 of 120 meteor candidates and the user runs `apply` and opens the project in SSSS
- **THEN** the tab "Kandidaten" holds the 60 candidates without verdict

#### Scenario: User changes a verdict
- **WHEN** a trail was applied as "meteor" and the user presses U on it in the review and runs `score`
- **THEN** the reference holds "kein" for this trail and the change is listed in the report

#### Scenario: Project open in SSSS
- **WHEN** `apply` writes the project file
- **THEN** a backup `ssss_project.json.bak` exists and the report reminds the user to reopen the project in SSSS

### Requirement: Summary over data sets
`summary` SHALL read a list of data sets (input folder, label, image quality, role "tuning" or "control") and print one table with the figures of `score` per data set and the sums per role. Data sets without a project or reference SHALL be listed as missing, not skipped silently.

#### Scenario: Tuning and control
- **WHEN** the list holds two tuning and two control sets
- **THEN** the table shows four rows and one sum row each for "tuning" and "control"

### Requirement: What-if evaluation of a stored run
`python -m ssss.benchmark whatif <input>` SHALL load the stored project, classify a copy of its trails in memory with the current rules and print the benchmark figures side by side: the stored run, the run re-classified with the drifting rule off, and the run re-classified with the current rules. The review stored in the project SHALL be taken into an in-memory copy of the reference first, so the figures show the latest review. The figures are hit rate of the picks, the counts of the class meteor, confirmed, rejected and open, and lost meteors. It SHALL also print how many rejected, open and confirmed candidates the drifting rule moved out of the class meteor. The thresholds of the drifting rule SHALL be settable on the command line. The re-classification SHALL ignore the confirmation mark of the trails, as a new detection run would, so confirmed meteors that a rule takes out of the class meteor show up as lost; the verdicts still come from the reference. Nothing SHALL be written: not the project, the reference, the report nor the history.

#### Scenario: Rule removes rejected candidates
- **WHEN** a project holds 10 rejected and 5 confirmed meteor candidates and the current rules turn 4 of the rejected into artefacts
- **THEN** whatif prints 4 rejected candidates moved out, 0 confirmed moved out, and the class meteor count drops by 4

#### Scenario: Rule takes a confirmed meteor
- **WHEN** a confirmed meteor lies among drifting residues and is short enough for the rule
- **THEN** whatif counts it as confirmed moved out and as lost in the re-classified column

#### Scenario: Nothing written
- **WHEN** whatif runs on a project
- **THEN** the project file, the reference file and the benchmark folder are unchanged afterwards


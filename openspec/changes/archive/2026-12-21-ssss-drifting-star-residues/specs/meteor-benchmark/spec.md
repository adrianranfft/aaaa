## ADDED Requirements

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

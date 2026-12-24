## ADDED Requirements
### Requirement: Structured panorama import
The importer SHALL isolate numbered panel folders before applying normal EXIF and time grouping, including optional LIGHTS children. It SHALL keep each Softstar or Softstart file separate and unchecked and leave meteor TIFFs unchecked in a structured night.

#### Scenario: Continuous sequence
- **WHEN** identically exposed images span two numbered panel folders and a Softstart folder
- **THEN** the panels stay separate and each overlay remains individually selectable

### Requirement: Solved overlay assignment
After quick solving, the importer SHALL suggest the nearest solved numbered RGB group within 3 degrees only when the runner-up is at least 0.5 degrees farther. Uncertain overlays SHALL remain unassigned.

#### Scenario: Wrong source label
- **WHEN** the overlay centre clearly matches a different numbered panel
- **THEN** its suggestion identifies the measured panel and keeps the source file unchanged

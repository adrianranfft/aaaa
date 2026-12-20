# meteor-review-file Specification

## Purpose
TBD - created by archiving change ssss-review-file-column. Update Purpose after archive.
## Requirements
### Requirement: Source file shown in the review
The SSSS review list SHALL show a column "Datei" right after the frame number with the file name (without folder) of the frame the trail was found in. The caption of the cutout preview SHALL show the same file name.

#### Scenario: Trail from a RAW file
- **WHEN** a trail was found in `F:/…/DSC_1285.NEF` (frame number 1286)
- **THEN** its row shows "1286" in "Bild" and "DSC_1285.NEF" in "Datei", and the cutout caption contains "DSC_1285.NEF"

#### Scenario: English UI
- **WHEN** the UI language is English
- **THEN** the column heading reads "File"


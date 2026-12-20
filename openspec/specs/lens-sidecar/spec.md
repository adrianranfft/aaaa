# lens-sidecar Specification

## Purpose
TBD - created by archiving change lens-sidecar. Update Purpose after archive.
## Requirements
### Requirement: Lens file per image folder
An image folder MAY contain a file `aaaa_lens.json`. It SHALL hold user values (`focal_mm`, `projection` one of `""`, `rectilinear`, `fisheye`, `lens` = id or name of a DDDD equipment lens) and a section `measured` (`scale_arcsec_px` at full resolution in the image centre, `projection`, `zpn_c3` radial coefficient, `source`, `date`). Reading a missing or invalid file SHALL give empty values and never raise. Writing SHALL only create or replace this file; image files SHALL NOT be changed.

#### Scenario: Missing file
- **WHEN** a folder has no `aaaa_lens.json`
- **THEN** the effective values are focal 0, projection "" and no scale

#### Scenario: Measured values do not overwrite user values
- **WHEN** the file has `focal_mm` 11 set by the user and a solve records a measured scale of 62.8″/px and projection fisheye
- **THEN** `focal_mm` stays 11 and the measured section holds 62.8 and fisheye

### Requirement: Effective lens values
The effective projection SHALL be the user projection, else the measured one, else "". The effective plate scale SHALL be computed from the user focal length and the pixel size if the user focal length is > 0, else it SHALL be the measured scale, else unknown (the caller falls back to header/EXIF).

#### Scenario: User focal length wins
- **WHEN** the user focal length is 14 and the measured scale is 70
- **THEN** with a pixel size of 4.34 µm the effective scale is 206.265 × 4.34 / 14 ≈ 63.9″/px

#### Scenario: Measured scale used without user focal length
- **WHEN** the user focal length is 0 and the measured scale is 62.8
- **THEN** the effective scale is 62.8″/px

### Requirement: SSSS uses the lens file for the plate scale
The SSSS detection SHALL take the plate scale from the lens file of the folder of the reference image (FITS or RAW) before FITS header and EXIF, and log the source.

#### Scenario: Wrong EXIF corrected by the lens file
- **WHEN** the EXIF says 20 mm and the lens file has focal 14 mm
- **THEN** the detection logs a scale computed with 14 mm and source "Objektivdatei"

### Requirement: SSSS lens fields
The SSSS window SHALL offer "Brennweite (mm, 0 = auto)" and "Projektion" (auto / normal / Fisheye) with tooltips. When the input folder changes they SHALL show the user values of that folder's lens file. When detection or the meteor master starts, changed values SHALL be written to the lens file of the input folder.

#### Scenario: Values stored for the folder
- **WHEN** the user enters 11 and Fisheye for a RAW folder and starts detection
- **THEN** that folder's `aaaa_lens.json` contains `focal_mm` 11 and `projection` "fisheye"


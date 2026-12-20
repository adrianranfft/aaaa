# lens-profiles Specification

## Purpose
TBD - created by archiving change wfpppp-lensprofiles. Update Purpose after archive.
## Requirements
### Requirement: Equipment database
The system SHALL manage cameras (sensor size, pixel size, EXIF identity, SPCC sensor, SPCC cut filter), lenses, and filters (SPCC filter, narrowband flag, assigned color: Hα → red, OIII → teal). Values SHALL be readable from an image via FITS header, libraw, or EXIF ("Aus Bild lesen").

#### Scenario: Read equipment from image
- **WHEN** the user reads equipment data from a NEF file
- **THEN** camera, lens and focal length fields are prefilled from EXIF/libraw

#### Scenario: Narrowband filter color
- **WHEN** a filter is flagged narrowband with Hα
- **THEN** its assigned color is red and no SPCC filter is required

### Requirement: Profile measurement
The system SHALL fit a distortion profile from one or more images jointly (radial k1–k3, optional tangential terms) and write a SIP `.wcs` for Siril plus Hugin parameters a/b/c.

#### Scenario: Multi-image fit
- **WHEN** several images of the same camera/lens/focal length/focus/filter combination are selected
- **THEN** one common profile is fitted and both outputs (`.wcs`, a/b/c) are produced

#### Scenario: Import existing wcs
- **WHEN** the user imports an existing `.wcs`
- **THEN** it is stored as a profile for the chosen combination

### Requirement: Profile quality indication
The system SHALL display coverage, residual error and edge correction for each measured profile.

#### Scenario: Poor coverage
- **WHEN** the star coverage of the fit is low
- **THEN** the profile is marked "unsicher" in the overview

### Requirement: Profile status overview
The overview SHALL list combinations grouped by camera with one of the statuses: present (with date, residual, coverage), missing, uncertain, size mismatch, Stage 2 (fisheye). It SHALL allow adding a combination ("+ Kombination", new filter typed directly) and removing it from the list without deleting the profile.

#### Scenario: Remove from list
- **WHEN** the user chooses "Aus Liste entfernen"
- **THEN** the combination disappears from the list and the profile files remain on disk

#### Scenario: Image size differs
- **WHEN** an image's pixel size differs from the profile's
- **THEN** the status shows "Größe passt nicht"

### Requirement: Portable profile storage
Profiles SHALL be stored in a configurable `profiles` folder containing `equipment.json` and one folder per profile; the folder SHALL be transferable to another machine. Older measurements SHALL be moved to `_archive`.

#### Scenario: Re-measure
- **WHEN** a profile is measured again for an existing combination
- **THEN** the previous measurement is moved to `_archive`

### Requirement: Focus distance caveat
Profiles are measured at infinity. The system SHALL warn that extreme close-focus shots (esp. foreground panels) may not match the profile precisely.

#### Scenario: Foreground panel warning
- **WHEN** a foreground panel uses a profile
- **THEN** a close-focus hint is shown


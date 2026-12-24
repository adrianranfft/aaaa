# export-stars Specification

## Purpose
TBD - created by archiving change wfpppp-export-hugin. Update Purpose after archive.
## Requirements
### Requirement: Export formats
Step 700 SHALL support linear FIT and TIFF and stretched TIFF. RGB sky panels SHALL use adaptive luminance GHS with a shared recorded model for joint exports after overlap correction. Linear data SHALL remain unchanged. Foreground and extracted channels SHALL retain individual autostretch.

#### Scenario: Panorama export
- **WHEN** multiple RGB sky panels request stretched TIFF
- **THEN** the same fitted stages apply to all participants

#### Scenario: Single export
- **WHEN** one RGB sky panel requests stretched TIFF
- **THEN** its sky samples determine the GHS curve and each pixel receives one common RGB gain

### Requirement: Star separation
Step 800 SHALL run StarNet linearly (`-stretch`, optionally upscaled) to produce a starless layer and a star layer with identical geometry and color so they can be stretched and rendered separately in Hugin.

#### Scenario: Layers match
- **WHEN** star separation finishes
- **THEN** both layers have the same dimensions and color calibration

### Requirement: Swappable star separation
The star separation implementation SHALL be replaceable (e.g. StarXTerminator later).

#### Scenario: Alternative tool
- **WHEN** another separation tool is configured
- **THEN** the step uses it without changes elsewhere

### Requirement: Sky overlap balance
During joint RGB export PPPP SHALL compare matching sky regions in linear space and apply a robust validated per-channel correction to display copies before the shared stretch. Original and linear outputs SHALL remain unchanged. Images with no reliable solution SHALL retain their original curve inputs.

#### Scenario: Uneven panels
- **WHEN** solved panels overlap with different colour backgrounds
- **THEN** a correction is accepted only if held-out overlap errors improve and coefficients are recorded

#### Scenario: Missing geometry
- **WHEN** reliable sky matches are absent
- **THEN** shared stretching proceeds without a photometric correction

### Requirement: PPPP processing log
PPPP SHALL emit application log entries in the current language and keep commands, user data and earlier timestamped entries intact.
#### Scenario: Switch during use
- **WHEN** the interface switches from German to English or back
- **THEN** prior entries remain unchanged and new messages use the selected language


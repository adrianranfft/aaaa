# meteor-detection-filters Specification

## Purpose
TBD - created by archiving change ssss-raw-batch-detection. Update Purpose after archive.
## Requirements
### Requirement: Plate scale
SSSS SHALL determine the plate scale (arcsec per pixel) as 206.265 × pixel size [µm] × binning / focal length [mm]. Pixel size, binning and focal length SHALL be read from the FITS header (`XPIXSZ`, `XBINNING`, `FOCALLEN`). If `XPIXSZ` is missing, the pixel size SHALL come from `camera_info` (EXIF focal plane resolution or sensor table) and, failing that, be derived from EXIF as (36 mm / (FocalLengthIn35mmFilm / FocalLength)) / image width in pixels. If neither source is available, the scale SHALL be reported as unknown and all settings that need it SHALL be disabled with a log message.

#### Scenario: Scale from Siril FITS header
- **WHEN** a frame has `XPIXSZ = 4.34`, `XBINNING = 1` and `FOCALLEN = 20`
- **THEN** the plate scale is 44.8 ± 0.1 arcsec/px

#### Scenario: Scale from EXIF fallback
- **WHEN** `XPIXSZ` is missing, EXIF has FocalLength 20 and FocalLengthIn35mmFilm 20, and the image is 8288 px wide
- **THEN** the pixel size is 4.34 ± 0.01 µm

#### Scenario: Scale unknown
- **WHEN** neither header nor EXIF provide the needed values
- **THEN** the minimum length in degrees is disabled and the log says why

### Requirement: Width limit from star FWHM
Trails whose width (2 × minor-axis sigma + 1) exceeds the maximum width SHALL be rejected. The maximum width SHALL be `1 + k × FWHM`, where FWHM is the median star FWHM of the series in pixels, taken from the Siril registration data if available, otherwise measured on the reference image. The own measurement SHALL fit an elliptical Gaussian with a constant offset to each isolated star and use the minor axis, so that a bright or noisy sky does not widen the result. The factor `k` SHALL be adjustable (default 5). A manual maximum width SHALL override the computed value. The FWHM and the resulting limit SHALL be shown in the log.

#### Scenario: Wide cloud band rejected
- **WHEN** the star FWHM is 2.46 px and a candidate is 50 px wide
- **THEN** the candidate is not reported

#### Scenario: Bright meteor kept
- **WHEN** the star FWHM is 2.46 px and a candidate is 8.0 px wide and 146 px long
- **THEN** the candidate is reported

#### Scenario: Manual override
- **WHEN** the user sets a manual maximum width of 12 px
- **THEN** that value is used instead of `1 + k × FWHM`

### Requirement: Minimum length in degrees
The minimum trail length SHALL optionally be given in degrees. It SHALL be converted to pixels with the plate scale. The pixel minimum length SHALL remain available.

#### Scenario: Degrees to pixels
- **WHEN** the plate scale is 44.8 arcsec/px and the minimum length is 0.5°
- **THEN** candidates shorter than 40 px are rejected

### Requirement: Validity mask
Pixels SHALL NOT be evaluated if they are empty (zero or non-finite in all channels) in the current frame or in the reference image. The mask SHALL be eroded by a margin so that the border itself produces no trails.

#### Scenario: Registration border
- **WHEN** a registered frame has an empty wedge at its border after sky rotation
- **THEN** no candidate lies on the edge of that wedge

#### Scenario: Partial coverage in the reference
- **WHEN** a pixel has data in only some of the frames used for the median
- **THEN** the median is computed from the frames with data only, and pixels covered by fewer than 3 frames are invalid

### Requirement: Large-scale background removal
Before thresholding, SSSS SHALL subtract a large-scale background estimate from the difference image so that clouds and gradients that change between frames do not exceed the threshold. The scale of the background filter SHALL be larger than the maximum trail width and adjustable.

#### Scenario: Moving cloud band
- **WHEN** a smooth brightness band of 300 px width differs between frame and reference
- **THEN** it produces no candidate, while a thin trail crossing the band is still found

#### Scenario: Meteor inside cloud structure
- **WHEN** a thin trail crosses cloud structure of 20–100 px scale that differs between frame and reference
- **THEN** the trail's measured width is not inflated by the cloud pixels (structures wider than the top-hat window are removed before thresholding)


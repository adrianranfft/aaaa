# widefield-stacking Specification

## Purpose
TBD - created by archiving change wwww-widefield-stacking. Update Purpose after archive.
## Requirements
### Requirement: Stack folder and calibration variants
WWWW SHALL work on one stack folder that contains a `lights` subfolder and, depending on the selected variant, `darks`, `biases` and `flats` subfolders. It SHALL offer these variants, matching Siril's standard OSC scripts:

| Variant (UI) | Required folders | Siril reference script |
|---|---|---|
| „Ohne DBF · nur Lights“ | lights | `OSC_Preprocessing_WithoutDBF.ssf` |
| „Mit DBF · Darks, Bias und Flats“ | lights, darks, biases, flats | `OSC_Preprocessing.ssf` |
| „Mit Flats und Bias · ohne Darks“ | lights, biases, flats | `OSC_Preprocessing_WithoutDark.ssf` |
| „Ohne Flats · nur Darks“ | lights, darks | `OSC_Preprocessing_WithoutFlat.ssf` |

Before starting, WWWW SHALL check that every required folder exists and holds supported image files (at least 2 lights, at least 1 frame per calibration folder), and SHALL name the missing folder otherwise. WWWW SHALL preselect the variant that matches the folders found.

#### Scenario: Missing flats folder
- **WHEN** the variant „Mit DBF · Darks, Bias und Flats“ is selected and the stack folder has no `flats` folder
- **THEN** the run does not start and the message names the missing `flats` folder

#### Scenario: Variant preselection
- **WHEN** a stack folder with `lights` and `darks` only is chosen
- **THEN** the variant „Ohne Flats · nur Darks“ is preselected

### Requirement: Masters and calibration like the standard scripts
WWWW SHALL build the masters and calibrate the lights with the same Siril options as the reference script of the selected variant: bias master and dark master stacked with rejection 3/3 and no normalisation; flats calibrated with the bias master and stacked with multiplicative normalisation; lights calibrated with the available masters, `-cc=dark` when a dark master is used, `-cfa` and `-equalize_cfa` when a flat is used, and `-debayer` always. Originals SHALL NOT be modified or deleted; intermediate files SHALL go to `process/` and masters to `masters/` inside the stack folder.

#### Scenario: Darks-only calibration
- **WHEN** the variant „Ohne Flats · nur Darks“ runs
- **THEN** the lights are calibrated with the dark master, `-cc=dark`, `-cfa` and `-debayer`, and no flat or bias master is built

#### Scenario: Originals untouched
- **WHEN** a run finishes or fails
- **THEN** the files in `lights`, `darks`, `biases` and `flats` are unchanged

### Requirement: Reference frame
WWWW SHALL use one calibrated frame as registration reference and set it with `setref`. The default SHALL be the middle frame of the sequence; the user SHALL be able to choose the first frame or a frame number instead.

#### Scenario: Default reference
- **WHEN** a sequence of 21 lights is processed with default settings
- **THEN** frame 11 is set as reference

### Requirement: Distortion source
WWWW SHALL offer two distortion sources for registration:
- „Referenzbild lösen“ (default): the reference frame is plate-solved with local Astrometry.net, position blind, scale from the automatically determined focal length and pixel size (see below), SIP order 3 (selectable 2–5), whole field (`-nocrop`), and the distortion is written to `distortion.wcs`; the solved reference is saved as `reference_solved.fit` in `process/`, so the calibrated sequence stays untouched.
- „Objektivprofil (DDDD)“: an existing DDDD lens profile `.wcs` is used as distortion file; the reference frame is still solved for the stack WCS, but a failed solve SHALL NOT stop registration and stacking.

If the reference solve fails with „Referenzbild lösen“, WWWW SHALL stop before registration and report the failure in the log.

#### Scenario: Solve succeeds
- **WHEN** the reference frame is solved with „Referenzbild lösen“
- **THEN** `distortion.wcs` exists in `process/` and registration uses it

#### Scenario: Solve fails with lens profile
- **WHEN** the source is „Objektivprofil (DDDD)“ and the reference solve fails
- **THEN** registration and stacking run with the profile, and the result is saved without WCS and with a warning

#### Scenario: Solve fails without lens profile
- **WHEN** the source is „Referenzbild lösen“ and the reference solve fails
- **THEN** no registration is started and the log names the failed solve

### Requirement: Focal length and pixel size
WWWW SHALL determine focal length and pixel size automatically at run time, without user input. The image size SHALL come from the calibrated reference frame (not from EXIF, whose size can belong to an embedded preview). Each value SHALL be taken from the first available source:

- focal length: manual override (> 0) → DDDD profile (lens) matching EXIF camera, lens and image size → EXIF focal length of the first light → `FOCALLEN` of the calibrated reference
- pixel size: manual override (> 0) → DDDD profile (camera) → `XPIXSZ` of the calibrated reference → EXIF focal-plane resolution → known sensor width of the EXIF camera model divided by the long image side → 35 mm equivalent focal length

Values outside 1–5000 mm or 1–30 µm SHALL be discarded as implausible. WWWW SHALL log each value with its source. If either value stays unknown, the reference SHALL be solved blind over all scales (`-blindres`) instead of refusing the run. The UI fields SHALL be optional overrides with 0 = automatic.

#### Scenario: Nikon Z 5 without profile
- **WHEN** the lights are NEFs of a NIKON Z 5 with EXIF focal length 16 mm, no DDDD profile exists and the calibrated reference is 6048 px wide
- **THEN** WWWW solves with focal length 16 mm and pixel size 35.9 mm / 6048 px ≈ 5.94 µm and logs "EXIF" and "Sensorbreite" as sources

#### Scenario: Implausible EXIF size
- **WHEN** the EXIF image size belongs to a 160 × 120 px preview
- **THEN** that size is not used and the pixel size comes from the calibrated reference's width

#### Scenario: Scale unknown
- **WHEN** neither focal length nor pixel size can be determined
- **THEN** the reference is solved with `-blindres` and the log says that the solve is slower

#### Scenario: Manual override
- **WHEN** the user enters 16.5 mm and leaves pixel size at 0
- **THEN** the solve uses 16.5 mm and the automatically determined pixel size

### Requirement: Distortion-aware registration
WWWW SHALL register all calibrated frames to the reference with `register -disto=file <distortion file>`. Registration SHALL NOT use drizzle.

#### Scenario: Registration command
- **WHEN** registration runs with source „Referenzbild lösen“
- **THEN** the Siril command contains `-disto=file` and the path of `distortion.wcs`, and no `-drizzle`

### Requirement: Stack geometry follows the reference
WWWW SHALL stack the registered sequence with rejection 3/3, `-norm=addscale`, `-output_norm`, `-rgb_equal` and 32-bit output, with the framing of the reference frame. It MUST NOT use drizzle, min/max/cog framing, crop or `mirrorx`, so the stack has the size and orientation of the reference frame.

#### Scenario: Stack size
- **WHEN** stacking finishes
- **THEN** the stack has the same width, height and row order as the reference frame

### Requirement: WCS transfer to the stack
After stacking, WWWW SHALL copy the WCS keywords of the solved reference frame into the stack and add a `HISTORY` entry naming the reference. The transfer SHALL refuse when width, height or row order differ, and SHALL remove old WCS keywords from the stack first. Whether SIP keywords are copied SHALL follow the design decision recorded for this change (see design, "WCS on an undistorted stack").

#### Scenario: Size mismatch
- **WHEN** the stack and the reference differ in width
- **THEN** no WCS is written and the log explains that framing, crop or drizzle changed the geometry

#### Scenario: Transfer succeeds
- **WHEN** the stack and reference match
- **THEN** the stack carries the reference WCS and a `HISTORY` line „WCS copied from <reference>“

### Requirement: Result and log
WWWW SHALL save the result as `result_<total exposure>s.fit` in the stack folder and write a log file of all Siril commands and messages next to it. At the end it SHALL load the result in Siril and report the file name.

#### Scenario: Finished run
- **WHEN** a run with 30 × 20 s lights finishes
- **THEN** `result_600s.fit` and a log file exist in the stack folder and the result is open in Siril

### Requirement: Run in Siril
WWWW SHALL run inside Siril through sirilpy with all Siril commands passing through `siril_adapter`, so the command sequence can be checked with `DryRunner` without Siril. The run SHALL be cancellable between Siril commands and SHALL report the current step and progress.

#### Scenario: Dry run
- **WHEN** the pipeline is run with `DryRunner` for the variant „Mit DBF · Darks, Bias und Flats“
- **THEN** the recorded commands follow the order masters → calibrate → setref → solve → register → stack, and no Siril connection is needed


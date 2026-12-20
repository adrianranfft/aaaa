## ADDED Requirements

### Requirement: Centre-crop plate solving
For each hit frame the solver SHALL bin the luminance 2×2, cut a square crop of 25 % of the binned width around the image centre, write it as FITS with DATE-OBS and plate solve it through Siril (order 1). The solved crop WCS SHALL be converted to full-resolution pixel coordinates of the frame. The cache record SHALL keep the crop solution.

#### Scenario: Crop WCS mapped back to the frame
- **WHEN** the crop of a frame with a known true WCS is solved
- **THEN** the resulting frame WCS maps the image centre and a pixel 10 % off-centre to the true sky positions within 1 binned pixel

### Requirement: Scale hint order
The solver SHALL pass a scale hint from, in this order: a scale found by a blind retry in the same run, the matching DDDD profile, the lens file (user focal length with pixel size, measured scale), the converted frame's focal length and pixel size; without any it SHALL solve with blind scale. A failed hinted solve SHALL be retried blind while no frame of the folder has been solved.

#### Scenario: Scale hint from the lens file
- **WHEN** the lens file of the frame folder has a measured scale of 62.8″/px
- **THEN** the platesolve command carries focal length and pixel size that give 125.6″/px for the binned crop

#### Scenario: EXIF hint first
- **WHEN** there is no profile and no lens file and the frame header says 16 mm and 5.95 µm
- **THEN** the first solve uses that hint and no blind solve runs if it succeeds

#### Scenario: Wrong EXIF hint
- **WHEN** the EXIF hint fails and the blind retry solves at 63″/px
- **THEN** the next frame of the folder is solved with the 63″/px hint

### Requirement: Lens geometry from a DDDD profile
If a DDDD profile matches the frame (camera from EXIF, lens from the lens file's DDDD lens or from EXIF, same image size), the frame WCS SHALL be the profile's ZPN WCS with the rotation fitted to the crop solution. No test crop SHALL be solved.

#### Scenario: Fisheye profile used
- **WHEN** a fisheye profile exists for the camera and the lens file names its lens
- **THEN** the frame WCS matches the true mapping at the image corners within 1 px and the log names the profile

#### Scenario: Lens unknown
- **WHEN** the EXIF lens is empty and the lens file names no DDDD lens
- **THEN** no profile is used

### Requirement: Measured radial coefficient without a profile
Without a matching profile and without a measured coefficient, the solver SHALL solve a second crop centred about 50 % of the half width right of the centre (scale hint 0.85 × centre scale) once per folder, compute c3 of R = ψ + c3·ψ³ from it, and record c3, the label (normal for c3 ≥ 0.1, else fisheye) and the centre scale in the lens file. The frame WCS SHALL be ZPN with PV2_1 = 1 and PV2_3 = c3. The log SHALL recommend measuring a DDDD profile once per folder.

#### Scenario: Fisheye measured
- **WHEN** the true mapping is equidistant
- **THEN** c3 is within 0.03 of 0 and the lens file records label fisheye

#### Scenario: Rectilinear with barrel distortion
- **WHEN** the true mapping is R = ψ + 0.13·ψ³
- **THEN** c3 is within 0.03 of 0.13 and the label is rectilinear

#### Scenario: Geometry found after earlier frames
- **WHEN** the test crop fails for the first frame and succeeds for a later one
- **THEN** the earlier frame's WCS is rebuilt from its crop solution with the measured c3, without solving again

### Requirement: User projection as fallback
If the test crop cannot be solved, the user projection of the lens file SHALL be used (fisheye → ZPN with c3 = 0, normal → TAN); without one TAN SHALL be used.

#### Scenario: Test crop unsolvable
- **WHEN** the test crop fails twice and the lens file has the user projection fisheye
- **THEN** the frame WCS is ZPN with PV2_3 = 0

### Requirement: SSSS lens selection
The SSSS window SHALL offer "Objektiv (DDDD)" with "automatisch (EXIF)" and the lens names of the DDDD equipment. The chosen lens id SHALL be stored in the lens file of the input folder when detection or the meteor master starts.

#### Scenario: Manual lens chosen
- **WHEN** the user picks "TTArtisan 11 mm" for a RAW folder and starts the meteor master
- **THEN** that folder's lens file has `lens` = the id of that equipment lens

### Requirement: Cache compatibility and rebuild
Cache records of earlier methods SHALL be solved again if they failed or lack the crop solution. A solved record whose geometry key differs from the folder's current geometry SHALL be rebuilt from its crop solution without Siril.

#### Scenario: Old failure retried
- **WHEN** the cache holds a failed record of the old method for an unchanged file
- **THEN** the frame is solved again

#### Scenario: Profile added later
- **WHEN** a frame was solved with measured c3 and a matching DDDD profile is added afterwards
- **THEN** the next run rebuilds its WCS from the profile without a Siril call

### Requirement: No time fill across pointing jumps
When an unsolved frame lies between two solved frames whose pointing differs by more than 2° (declination of the centre, or right ascension after removing the sidereal rotation), the frame SHALL NOT get a time-shifted WCS and SHALL be logged and skipped.

#### Scenario: Camera moved during the night
- **WHEN** solved frames before and after an unsolved frame point 12° apart in declination
- **THEN** the unsolved frame gets no WCS

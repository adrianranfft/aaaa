## ADDED Requirements

### Requirement: Sky mask of a frame
SSSS SHALL compute a sky mask of a frame without Siril: a coarse mask from the star density per block, refined to pixel level at the silhouette by the background brightness. The side with the higher background brightness at the border SHALL count as sky. If sky and foreground do not differ by at least 3 noise sigmas at the border, the coarse border SHALL stay. For the reference frame, a user PNG `meteors/sky/sky_mask.png` (white = sky, top row first, size of the reference) SHALL take precedence; the automatic mask of the reference SHALL be written to `meteors/sky/sky_mask_auto.png`.

#### Scenario: Silhouette against glowing sky
- **WHEN** a frame has a dark foreground under a brighter, star-filled sky
- **THEN** the mask separates them within a few pixels of the silhouette, not only at block size

#### Scenario: Manual mask
- **WHEN** `meteors/sky/sky_mask.png` exists with the size of the reference
- **THEN** it is used for the reference frame and the log says "manual"

#### Scenario: Manual mask with the wrong size
- **WHEN** `meteors/sky/sky_mask.png` has a different size than the reference
- **THEN** it is ignored, the automatic mask is used, and the log says why

### Requirement: Foreground mode of the registered master
The registered master SHALL have a foreground mode with the technical keys `keep`, `clip` and `fill`; the default SHALL be `keep`.
- `keep`: the master SHALL be built exactly as before.
- `clip`: the trail layer SHALL be multiplied by the reference sky mask (soft edge of about 1.5 px); the background stays the reference image.
- `fill`: the sky behind the reference foreground SHALL be filled from other frames of the night, and the foreground SHALL become transparent.

#### Scenario: Default unchanged
- **WHEN** the mode is `keep`
- **THEN** the master files are the same as before this change

#### Scenario: Trail behind the hill, single image
- **WHEN** the mode is `clip` and a warped trail lands on the reference foreground
- **THEN** the trail is not visible over the foreground, its part over the sky stays, and the log names how many trails were cut

### Requirement: Sky fill from other frames
In mode `fill`, SSSS SHALL:
- choose fill frames with a WCS from the solve plan, without the reference frame and without frames known to be clouded, solved frames first, spread over the night including both ends; the number SHALL be configurable (default 6, 2–12);
- load one fill frame at a time and delete its converted file after use;
- warp each fill frame through its WCS into the reference geometry, sampling only the reference foreground and a seam band into the reference sky;
- use only fill pixels that lie in the fill frame's own sky and at least a minimum distance from its own silhouette (default 5°, configurable);
- match the brightness of each fill frame to the reference sky by a plane per channel fitted where both overlap;
- blend overlapping fill frames by weights that rise with the distance from their silhouette, and blend the fill into the reference sky across the seam band.

#### Scenario: Rising sky fills the hill
- **WHEN** the reference foreground covers a sky region that a later fill frame shows well above its own horizon
- **THEN** that region of the master shows the sky from the fill frame, matched in brightness to the reference sky

#### Scenario: Region never above the horizon
- **WHEN** no fill frame shows a region of the reference foreground above the minimum horizon distance
- **THEN** that region stays empty (value 0, mask 0), and the log names the share of the foreground that stayed empty

#### Scenario: No plan over the whole night
- **WHEN** mode `fill` is chosen but the solve plan has no frames other than the reference with a WCS
- **THEN** SSSS writes the master like `clip`, and the log says that no fill frames were available

### Requirement: Output of a filled master
A filled master SHALL be written with:
- the image (reference sky, fill, trails where the result has sky; 0 elsewhere);
- a coverage mask `<stem>_himmelsmaske.png` (8 bit, white = sky or filled, top row first);
- for the TIF an alpha channel from the coverage mask;
- for the FITS three channels without alpha and the header keys `SKYFILL = T` and `SKYMASK` (`auto` or `manual`) plus a HISTORY line naming the fill frames.

Trails that lie outside the coverage SHALL be named in the log.

#### Scenario: TIF for Hugin
- **WHEN** a filled master is written as TIF
- **THEN** the TIF has an alpha channel that is 0 exactly where the coverage mask is 0

#### Scenario: FIT for Siril
- **WHEN** a filled master is written as FIT
- **THEN** the FIT keeps the reference WCS and recording data and has `SKYFILL = T`

### Requirement: Foreground settings in step 4 and in the project
Step 4 "Meteor-Master" SHALL offer a dropdown "Vordergrund" with the keys `keep`, `clip`, `fill` and translated labels, and two number fields "Füllbilder" and "Horizontabstand (°)" that are enabled only for `fill`. The settings SHALL be stored in the project as `master.foreground`, `master.fill_frames` and `master.horizon_deg`; missing or invalid values SHALL fall back to `keep`, 6 and 5. The foreground mode SHALL only apply to the registered master.

#### Scenario: Stored and restored
- **WHEN** the user picks `fill` with 8 frames and 4° and reopens the project
- **THEN** step 4 shows `fill`, 8 and 4° again

#### Scenario: English interface
- **WHEN** the interface is English and the user picks the label for `clip`
- **THEN** the master uses the key `clip`

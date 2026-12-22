## ADDED Requirements

### Requirement: Shower and radiant tolerance in the master step
The master step SHALL hold the meteor shower (list of the known showers) and the radiant tolerance in degrees (default 8°). Both SHALL be used for the radiant assignment of the trails (column "Radiant °" and "Strom") and for the shower filter.

#### Scenario: Change of the tolerance
- **WHEN** the user sets the radiant tolerance to 5° and builds a registered master
- **THEN** the column "Strom" names the shower only for trails whose great circle passes within 5° of its radiant

### Requirement: Master from the trails of the shower only
The master step SHALL offer a checkbox "Nur Spuren des Stroms" (default off). When it is on, only selected trails that belong to the chosen shower SHALL go into the master. A trail belongs to the shower when the WCS of its frame is known, its great circle passes within the radiant tolerance of the shower's radiant, and it points away from the radiant (the same rule as the radiant assignment). Selected trails without a known WCS SHALL be left out. The filter SHALL NOT change the selection (`selected`) of any trail. The log SHALL name how many selected trails went in and how many were left out (off the radiant, without WCS).

#### Scenario: Geminids only
- **WHEN** 188 trails are selected, 154 of them within 8° of the Geminid radiant, 19 off the radiant and 15 without WCS, and the user builds a registered master with "Nur Spuren des Stroms" and shower Geminiden
- **THEN** the master contains the 154 Geminid trails, the log names 154 used, 19 off the radiant and 15 without WCS, and all 188 trails stay selected

#### Scenario: Filter off
- **WHEN** the checkbox is off
- **THEN** every selected trail with a known WCS goes into the registered master, as before

### Requirement: Shower key independent of the UI language
The shower list SHALL show the shower names in the UI language, but SSSS SHALL use the shower's key (the German name of the radiant table) for the radiant assignment, the filter, the file name and the project file. A project that stores a translated shower name SHALL open with the matching shower.

#### Scenario: English interface
- **WHEN** the interface is English, the user picks "Geminids" and builds a registered master with the shower filter
- **THEN** the Geminid trails go into the master, the file is named `<name>_meteor_master_registriert_Geminiden.fit`, and the radiant check is created

### Requirement: No master without trails after the filter
When no selected trail is left after the shower filter, SSSS SHALL write no master and SHALL show a message naming the shower.

#### Scenario: Nothing on the radiant
- **WHEN** the filter leaves 0 of 63 selected trails
- **THEN** SSSS shows the message and no master file is written or overwritten

### Requirement: Radiant assignment before warping
In registered mode the radiant assignment SHALL be computed after the WCS of every hit frame is known and before the trail crops are warped, so the filter uses the WCS of the current run.

#### Scenario: First registered master of a night
- **WHEN** no frame of the night has been plate-solved yet and the user builds a registered master with the filter on
- **THEN** SSSS solves the frames, assigns the radiant and then warps only the shower trails, in one run

### Requirement: Filter in unregistered mode
In unregistered mode the filter SHALL use the radiant distances known from an earlier registered run or from the optional solved image. If no trail has a known radiant distance, SSSS SHALL show a message that the filter needs a registered master or a solved image first, and build nothing.

#### Scenario: No radiant known
- **WHEN** the filter is on, the mode is unregistered and no plate solve exists for the project
- **THEN** SSSS shows the message and writes no master

### Requirement: Own file name for the filtered master
A master built with the filter on SHALL get the shower name in its file name, for example `<name>_meteor_master_registriert_Geminiden.fit` and `.tif`. The master without filter SHALL keep its existing file name, so both can exist side by side.

#### Scenario: Both masters
- **WHEN** the user builds the registered master once without and once with the filter for Geminiden
- **THEN** the output folder contains `<name>_meteor_master_registriert.fit` and `<name>_meteor_master_registriert_Geminiden.fit`

### Requirement: Registered master FIT carries the reference frame's data
The FIT of a registered master SHALL carry, besides the WCS of the reference frame, the recording data of the reference frame (all keywords of its FITS header except the WCS, the array layout keywords `SIMPLE`, `BITPIX`, `NAXIS*`, `EXTEND`, `BZERO`, `BSCALE`, `BLANK`, the display levels `DATAMIN`, `DATAMAX`, `MIPS-*`, and `FILENAME`, `STACKCNT`), so `DATE-OBS`, `EXPTIME`, `FOCALLEN`, `INSTRUME`, `ISOSPEED`, `XPIXSZ`, `YPIXSZ` and `ROWORDER` are kept. It SHALL set `PLTSOLVD = T`, `PROGRAM = 'SSSS'`, `DATE` to the time of writing, `REFFRAME` to the file name of the reference frame, and HISTORY lines naming the number of trails and that the WCS and `DATE-OBS` belong to the reference frame. The image data SHALL be written as 32-bit float without scaling.

#### Scenario: Master of 2026-12-14 Z 7II
- **WHEN** the registered master is built with reference frame `DSC_4174.NEF`
- **THEN** its FIT header holds `DATE-OBS = '2026-12-15T00:03:53'`, `EXPTIME = 10`, `FOCALLEN = 20`, `INSTRUME = 'Nikon Z 7_2'`, `PLTSOLVD = T`, `REFFRAME = 'DSC_4174.NEF'` and the ZPN WCS, and no `BZERO`

#### Scenario: Reference frame without header data
- **WHEN** the reference header is not available
- **THEN** the FIT holds the WCS and `PLTSOLVD = T` as before

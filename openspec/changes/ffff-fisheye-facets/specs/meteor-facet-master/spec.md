## ADDED Requirements

### Requirement: Optional facet split of the registered meteor master
SSSS SHALL offer, as an option that is off by default, splitting the registered meteor master of a project (one night, one camera) into facets with FFFF, after the master has been created. Each facet SHALL get a TAN WCS derived from the master WCS and the facet geometry, without a new plate solve. The facets SHALL be written next to the master, in `meteors/facets/`, with the layout and manifest. The facet field of view SHALL be chosen per project as a full-frame-equivalent focal length:
- horizontal 2·atan(36/(2f)), vertical 2·atan(24/(2f)), 3:2;
- the UI shows the focal length together with both angles;
- presets 14, 20, 24, 28, 35 and 50 mm, plus a free value; the default is 24 mm.

The facet pixel size SHALL follow from the master's central pixel scale, so that the facet centre has the master's resolution. The facets SHALL form a grid with about 25 % overlap that covers the master's valid sky area; gaps the regular grid leaves (e.g. the corners) SHALL be filled with extra facets as FFFF does. A layout file chosen in the project SHALL take precedence over the grid.

#### Scenario: 24 mm equivalent
- **WHEN** the user picks 24 mm for a master with a central scale of 0.0337°/px
- **THEN** each facet covers 73.7° × 53.1° and is about 2550 × 1700 px, and the log names the focal length, the angles and the number of facets

#### Scenario: Option off
- **WHEN** the option is off
- **THEN** the master run writes exactly the same files as before

#### Scenario: Facets of the master
- **WHEN** the option is on and the registered master is created
- **THEN** `meteors/facets/` holds one TIFF or FITS per facet with a TAN WCS and a validity mask, and the log names the facets and their coverage

#### Scenario: Derived WCS matches the master
- **WHEN** the sky position of a facet pixel is computed from the facet WCS and from the master WCS via the mapping
- **THEN** they differ by less than 0.5 master pixels inside the valid area

#### Scenario: A meteor crosses facet borders
- **WHEN** a confirmed meteor trail is not fully inside any facet
- **THEN** the log names it with the facets it touches; it is not cut silently

### Requirement: Facets take over the master's sky mask
When the registered master has a sky mask (filled master of change `ssss-sky-fill`, file `<stem>_himmelsmaske.png`), each facet's mask SHALL be its validity mask AND the master's sky mask, resampled with the same mapping (nearest neighbour, no grey values). The facet TIFF SHALL then carry this mask as alpha channel. Facets with no sky at all SHALL be skipped, and the log SHALL name every facet with its sky share. Without a sky mask the facets SHALL behave as before.

#### Scenario: Filled master split
- **WHEN** the registered master was filled (`fill`) and is split into facets
- **THEN** each facet mask is 0 where the master mask is 0 or the facet pixel is invalid, the facet TIFF has this mask as alpha, and the log names the sky share per facet

#### Scenario: Facet only in the foreground
- **WHEN** a facet of a filled master lies entirely where the master mask is 0
- **THEN** no file is written for it and the log says so

#### Scenario: Master without sky mask
- **WHEN** the master has no `<stem>_himmelsmaske.png`
- **THEN** the facet masks are the validity masks only, as before

## ADDED Requirements

### Requirement: Completeness verified
The built-in wcs2pto SHALL be verified as functionally equal to the standalone original, and every difference SHALL be recorded.

#### Scenario: Diff result
- **WHEN** both versions are compared
- **THEN** the differences (docstring language, Siril start guard) are listed and judged harmless or fixed

### Requirement: Standalone tool MMMM
wcs2pto SHALL remain available as its own tool named **MMMM** ("Mosaic Match Marker Maker") with a Siril dialog and a command line, using the same core code as PPPP and with no second copy of that code.

#### Scenario: Start from Siril
- **WHEN** the user starts `MMMM_Mosaic_Match_Marker_Maker.py` in Siril
- **THEN** the dialog for creating control points for a Hugin project opens

#### Scenario: Command line
- **WHEN** MMMM is run from the command line with a `.pto` file
- **THEN** it writes the project with control points exactly as the dialog would

#### Scenario: Naming rule
- **WHEN** the tool is added
- **THEN** its name MMMM, folder `mmmm/` and launcher follow the naming rule and the layout test lists them

### Requirement: No duplicated helpers
Helper functions that exist in both wcs2pto and shared code (`background`, `mad_sigma`, `detect_stars`) SHALL exist only once in `common/`, with identical behavior verified by tests.

#### Scenario: Single implementation
- **WHEN** wcs2pto and the stars module are checked
- **THEN** star detection is implemented once and both use it

### Requirement: Separable tasks
The module SHALL be split into units with one job each where that reduces coupling (pto handling, star detection, pair matching/control-point selection, sky masks, previews, UI/CLI), without changing results.

#### Scenario: Regression
- **WHEN** the split is done
- **THEN** control points for a reference project are identical to the output before the split

### Requirement: Geometry tests kept
The `.pto` geometry tests with Hugin's `pano_trafo` SHALL keep passing after any change.

#### Scenario: Test run
- **WHEN** the tests run
- **THEN** `tests/test_pano.py` passes

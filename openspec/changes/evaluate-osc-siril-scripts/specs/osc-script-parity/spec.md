## ADDED Requirements

### Requirement: Step-by-step comparison
The change SHALL document, for each step of both scripts, whether PPPP covers it identically, differently or not at all.

#### Scenario: Comparison table
- **WHEN** the evaluation is complete
- **THEN** a table in `design.md` lists every script step with PPPP equivalent and verdict

### Requirement: Distortion source clarified
The evaluation SHALL state how each script obtains the distortion (blind solve of the first frame vs. a fixed `.wcs` file) and how PPPP obtains it (stored lens profile), and SHALL name the preferred approach.

#### Scenario: Fixed lens file
- **WHEN** a measured lens `.wcs` exists
- **THEN** the evaluation confirms that PPPP uses it via `register -disto=file` instead of re-solving per run

### Requirement: Useful settings preserved
Settings proven in the scripts that PPPP lacks (candidates: `platesolve -nocrop`, `mirrorx -bottomup` before the final solve, `-rgb_equal` in stack, `-order=3` vs `-order=4` for 16 mm) SHALL each be either adopted in PPPP or rejected with a reason.

#### Scenario: Orientation of the solved result
- **WHEN** the script mirrors the stack before solving
- **THEN** the evaluation states whether PPPP needs the same orientation fix and records the decision

### Requirement: Scripts live in scripts/
The two `.ssf` scripts SHALL be kept as independent Siril scripts in the folder `scripts/` in the project root and MUST NOT be imported by or listed as launchers of the Python tools. They are exempt from the four-identical-letters naming rule, which applies to Python tools only.

#### Scenario: Folder content
- **WHEN** the project root is listed
- **THEN** `scripts/` contains the `.ssf` scripts and `archive/` no longer contains them

### Requirement: Lights Solver uses the stored lens profile
The Lights Solver script SHALL register with a stored lens profile (`register -disto=file`) when a profile `.wcs` is configured, and SHALL blind-solve the first frame only as a fallback when none is configured.

#### Scenario: Profile configured
- **WHEN** the script's profile path variable points to an existing `.wcs`
- **THEN** registration uses that file and the blind solve of the first frame is skipped

#### Scenario: No profile
- **WHEN** no profile path is set
- **THEN** the first frame is blind-solved and its distortion saved, as before

### Requirement: Decision on each script
Each script SHALL be assigned one of: keep as standalone (with target folder), absorb into PPPP, or retire. Retired scripts SHALL move to an archive location, not be deleted.

#### Scenario: Retire
- **WHEN** a script is retired
- **THEN** it is moved to an archive folder and noted in the README

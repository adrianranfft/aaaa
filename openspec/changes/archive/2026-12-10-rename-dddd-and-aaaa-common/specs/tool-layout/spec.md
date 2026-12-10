## MODIFIED Requirements

### Requirement: Tool names
The system SHALL provide the tools **PPPP** (Pano Panel Pre-Processor), **SSSS** (Shooting Star Streak Scanner), **TTTT** ("Tweak The Tiny Twinklers") and **DDDD** ("Distortion Dossier & Data Depot", the lens profile tool, UI wording "Objektivprofile"). User-visible texts SHALL use these names; the names WFPPPP and LensProfiles MUST NOT appear in the UI.

#### Scenario: Window titles
- **WHEN** a tool is started
- **THEN** its window title and Siril menu entry show its own four letters and meaning

#### Scenario: Lens profile tool
- **WHEN** the lens profile tool is started from Siril or from the PPPP menu
- **THEN** it appears as DDDD

### Requirement: Launchers in the project root
Each tool SHALL have exactly one launcher script in the project root (`AAAA/`). Siril shows the file name in its script menu, so the launcher file name SHALL consist of the four-letter tool name followed by the four-word meaning, separated by underscores: `PPPP_Pano_Panel_Pre_Processor.py`, `SSSS_Shooting_Star_Streak_Scanner.py`, `TTTT_Tweak_The_Tiny_Twinklers.py`, `DDDD_Distortion_Dossier_Data_Depot.py`. Launchers MUST NOT exist inside tool or shared folders.

#### Scenario: Root listing
- **WHEN** the project root is listed
- **THEN** it contains one launcher per tool and no launcher exists in any subfolder

#### Scenario: Siril menu
- **WHEN** the script folder is loaded in Siril
- **THEN** each tool appears with its four letters first and the long meaning after them, so tools sort together by name

### Requirement: One folder per tool
Tool-specific code SHALL live in a dedicated subfolder named after the tool in lowercase (`pppp/`, `ssss/`, `dddd/`, `tttt/`). A tool folder MUST NOT import from another tool folder; shared code goes to `aaaa_common/`.

#### Scenario: Dependency direction
- **WHEN** imports are checked
- **THEN** tool folders import only from `aaaa_common/` and themselves, except the documented allowance below

#### Scenario: PPPP opens other tool windows
- **WHEN** PPPP opens the SSSS or the DDDD window from its menu
- **THEN** only these two window imports from `pppp/` into `ssss/` and `dddd/` are allowed, and the dependency test lists them explicitly

## RENAMED Requirements

- FROM: `### Requirement: Shared code in common`
- TO: `### Requirement: Shared code in aaaa_common`

## MODIFIED Requirements

### Requirement: Shared code in aaaa_common
Code used by more than one tool (e.g. `i18n`, `ui_common`, `siril_adapter`, `exif`, star detection, image operations, profile store) SHALL live in `aaaa_common/`. The folder name MUST be unlikely to clash with other Python packages available in Siril's environment.

#### Scenario: Profile store
- **WHEN** PPPP and DDDD both need the profile store
- **THEN** it is imported from `aaaa_common/`

#### Scenario: No generic package name
- **WHEN** the project root is listed
- **THEN** no folder named `common` exists

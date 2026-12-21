# tool-layout Specification

## Purpose
Defines how the tools of AAAA – Adrian's Awesome Astro Apps are named and laid out: four-identical-letter tool names, long launcher file names in the project root (shown by Siril as menu text), one code folder per tool plus `common/`, the dependency direction between them, and compatibility with projects and settings created under the old names. Created by archiving the change `rename-tools-pppp-ssss`.
## Requirements
### Requirement: Four identical letters
Every tool name SHALL consist of exactly four identical letters (e.g. PPPP, SSSS). The meaning of each letter SHALL be an acronym of four words starting with that letter. No two tools MAY share a name, so each letter is used by at most one tool.

#### Scenario: New tool
- **WHEN** a new tool is added
- **THEN** it receives a four-identical-letter name with an unused letter and a four-word expansion

#### Scenario: Unique letters
- **WHEN** the tool names are listed
- **THEN** every name uses a different letter

### Requirement: Tool names
The system SHALL provide the tools **PPPP** (Pano Panel Pre-Processor), **SSSS** (Shooting Star Streak Scanner), **TTTT** ("Tweak The Tiny Twinklers"), **DDDD** ("Distortion Dossier & Data Depot", the lens profile tool, UI wording "Objektivprofile") and **WWWW** ("Widefield WCS Workflow Wizard", wide-field stacking with reference-frame solve). User-visible texts SHALL use these names; the names WFPPPP and LensProfiles MUST NOT appear in the UI.

#### Scenario: Window titles
- **WHEN** a tool is started
- **THEN** its window title and Siril menu entry show its own four letters and meaning

#### Scenario: Lens profile tool
- **WHEN** the lens profile tool is started from Siril or from the PPPP menu
- **THEN** it appears as DDDD

#### Scenario: Wide-field stacking tool
- **WHEN** WWWW is started from Siril
- **THEN** its window title reads "WWWW – Widefield WCS Workflow Wizard"

### Requirement: Launchers in the project root
Each tool SHALL have exactly one launcher script in the project root (`AAAA/`). Siril shows the file name in its script menu, so the launcher file name SHALL consist of the four-letter tool name followed by the four-word meaning, separated by underscores: `PPPP_Pano_Panel_Pre_Processor.py`, `SSSS_Shooting_Star_Streak_Scanner.py`, `TTTT_Tweak_The_Tiny_Twinklers.py`, `DDDD_Distortion_Dossier_Data_Depot.py`, `WWWW_Widefield_WCS_Workflow_Wizard.py`. Launchers MUST NOT exist inside tool or shared folders.

#### Scenario: Root listing
- **WHEN** the project root is listed
- **THEN** it contains one launcher per tool and no launcher exists in any subfolder

#### Scenario: Siril menu
- **WHEN** the script folder is loaded in Siril
- **THEN** each tool appears with its four letters first and the long meaning after them, so tools sort together by name

### Requirement: One folder per tool
Tool-specific code SHALL live in a dedicated subfolder named after the tool in lowercase (`pppp/`, `ssss/`, `dddd/`, `tttt/`, `wwww/`). A tool folder MUST NOT import from another tool folder; shared code goes to `aaaa_common/`.

#### Scenario: Dependency direction
- **WHEN** imports are checked
- **THEN** tool folders import only from `aaaa_common/` and themselves, except the documented allowance below

#### Scenario: PPPP opens other tool windows
- **WHEN** PPPP opens the DDDD window from its menu
- **THEN** only this window import from `pppp/` into `dddd/` is allowed, and the dependency test lists it explicitly; `pppp/` MUST NOT import from `ssss/`

### Requirement: Standalone tools migrated
The tools formerly in `others/` SHALL be moved into the new structure: StarBeautifier into its tool folder (`tttt/`); files whose future is undecided (the `.ssf` scripts and the standalone `wcs2pto.py`) into `archive/`. The folder `others/` MUST NOT remain.

#### Scenario: Others folder
- **WHEN** the migration is done
- **THEN** `others/` no longer exists and the undecided files are in `archive/`

#### Scenario: Archive is not part of the code
- **WHEN** imports and launchers are checked
- **THEN** nothing in `archive/` is imported or listed as a launcher

### Requirement: Existing projects keep working
Projects created with the name WFPPPP (`created_with` / `saved_with`) SHALL open without recomputation. The tool name in project metadata SHALL change to PPPP on the next save, and the migration rules of project versioning SHALL apply if the schema changes.

#### Scenario: Open old project
- **WHEN** a project saved by WFPPPP 0.2.0 is opened in PPPP
- **THEN** it opens, nothing is recomputed, and the next save records PPPP as `saved_with`

### Requirement: Existing configuration is taken over
The configuration folder formerly named `siril-wfpppp` SHALL be read and copied to the new location on first start, without deleting the old one.

#### Scenario: First start
- **WHEN** the new configuration folder does not exist but `siril-wfpppp` does
- **THEN** settings (language, profile root, GraXpert path, etc.) are taken over

### Requirement: Naming convention retained
File, folder, module and function names, comments and docstrings SHALL stay English; UI texts stay German with English translation.

#### Scenario: Module names
- **WHEN** modules are renamed
- **THEN** names are English and descriptive (e.g. `app_pppp`, `app_ssss`)

### Requirement: Shared code in aaaa_common
Code used by more than one tool (e.g. `i18n`, `ui_common`, `siril_adapter`, `exif`, star detection, image operations, profile store) SHALL live in `aaaa_common/`. The folder name MUST be unlikely to clash with other Python packages available in Siril's environment.

#### Scenario: Profile store
- **WHEN** PPPP and DDDD both need the profile store
- **THEN** it is imported from `aaaa_common/`

#### Scenario: No generic package name
- **WHEN** the project root is listed
- **THEN** no folder named `common` exists


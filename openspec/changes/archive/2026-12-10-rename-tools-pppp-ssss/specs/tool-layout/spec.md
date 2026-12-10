## ADDED Requirements

### Requirement: Four identical letters
Every tool name SHALL consist of exactly four identical letters (e.g. PPPP, SSSS). The meaning of each letter SHALL be an acronym of four words starting with that letter. No two tools MAY share a name, so each letter is used by at most one tool.

#### Scenario: New tool
- **WHEN** a new tool is added
- **THEN** it receives a four-identical-letter name with an unused letter and a four-word expansion

#### Scenario: Unique letters
- **WHEN** the tool names are listed
- **THEN** every name uses a different letter

### Requirement: Tool names
The system SHALL provide the tools **PPPP** (Pano Panel Pre-Processor), **SSSS** (Shooting Star Streak Scanner), the star tool (**TTTT**, "Tweak The Tiny Twinklers") and the lens profile tool (name pending, proposals **LLLL** or **DDDD**; until confirmed it keeps the working name LensProfiles, UI: "Objektivprofile"). User-visible texts SHALL use these names; the name WFPPPP MUST NOT appear in the UI.

#### Scenario: Window titles
- **WHEN** a tool is started
- **THEN** its window title and Siril menu entry show its own name

### Requirement: Launchers in the project root
Each tool SHALL have exactly one launcher script in the project root (`AAAA/`). Siril shows the file name in its script menu, so the launcher file name SHALL consist of the four-letter tool name followed by the four-word meaning, separated by underscores: `PPPP_Pano_Panel_Pre_Processor.py`, `SSSS_Shooting_Star_Streak_Scanner.py`, `TTTT_Tweak_The_Tiny_Twinklers.py`. The lens profile tool keeps `LensProfiles.py` until its name is decided. Launchers MUST NOT exist inside tool or common folders.

#### Scenario: Root listing
- **WHEN** the project root is listed
- **THEN** it contains one launcher per tool and no launcher exists in any subfolder

#### Scenario: Siril menu
- **WHEN** the script folder is loaded in Siril
- **THEN** each tool appears with its four letters first and the long meaning after them, so tools sort together by name

### Requirement: One folder per tool
Tool-specific code SHALL live in a dedicated subfolder named after the tool (e.g. `pppp/`, `ssss/`, `lensprofiles/`, and the star tool folder). A tool folder MUST NOT import from another tool folder; shared code goes to `common/`.

#### Scenario: Dependency direction
- **WHEN** imports are checked
- **THEN** tool folders import only from `common/` and themselves, except the documented allowance below

#### Scenario: PPPP opens other tool windows
- **WHEN** PPPP opens the SSSS or the lens profile window from its menu
- **THEN** only these two window imports from `pppp/` into `ssss/` and `lensprofiles/` are allowed, and the dependency test lists them explicitly

### Requirement: Shared code in common
Code used by more than one tool (e.g. `i18n`, `ui_common`, `siril_adapter`, `exif`, star detection, image operations, profile store) SHALL live in `common/`.

#### Scenario: Profile store
- **WHEN** PPPP and LensProfiles both need the profile store
- **THEN** it is imported from `common/`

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

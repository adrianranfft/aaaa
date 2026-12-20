## MODIFIED Requirements

### Requirement: One folder per tool
Tool-specific code SHALL live in a dedicated subfolder named after the tool in lowercase (`pppp/`, `ssss/`, `dddd/`, `tttt/`). A tool folder MUST NOT import from another tool folder; shared code goes to `aaaa_common/`.

#### Scenario: Dependency direction
- **WHEN** imports are checked
- **THEN** tool folders import only from `aaaa_common/` and themselves, except the documented allowance below

#### Scenario: PPPP opens other tool windows
- **WHEN** PPPP opens the DDDD window from its menu
- **THEN** only this window import from `pppp/` into `dddd/` is allowed, and the dependency test lists it explicitly; `pppp/` MUST NOT import from `ssss/`

## ADDED Requirements

### Requirement: Hub window lists all tools
The AAAA launcher SHALL open a window with one card per tool showing the four letters, the four-word meaning, a one-line description in the UI language, and a start button.

#### Scenario: Window content
- **WHEN** the AAAA launcher is started
- **THEN** cards for PPPP, SSSS, TTTT and DDDD are shown

### Requirement: Start tools from the hub
Pressing a card's start button SHALL open that tool's window in the same Siril connection without closing the hub. Only the existing public window entry points of the tools MAY be used.

#### Scenario: Open a tool
- **WHEN** the user presses start on the SSSS card
- **THEN** the SSSS window opens

### Requirement: Tools remain independent
Every tool SHALL remain startable on its own from the Siril menu; the hub MUST NOT be required.

#### Scenario: Stand-alone start
- **WHEN** PPPP is started from the Siril menu
- **THEN** it works without the hub

### Requirement: Hub follows the layout rules
The hub SHALL obey the naming and layout rules: launcher in the project root, code in `aaaa/`, tool imports limited to a documented list in the dependency test.

#### Scenario: Layout test
- **WHEN** the layout test runs
- **THEN** the hub's imports of tool windows are explicitly allowed and nothing else crosses tool folders

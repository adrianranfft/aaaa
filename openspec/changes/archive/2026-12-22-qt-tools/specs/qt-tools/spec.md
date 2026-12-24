## ADDED Requirements
### Requirement: PySide6 user interfaces
All six tool starters SHALL default to PySide6 and project rules SHALL require PySide6 for future UI work.

#### Scenario: Standard launch
- **WHEN** a tool starts normally
- **THEN** it uses Qt widgets and preserves access to its existing scientific workflow

#### Scenario: Existing configuration
- **WHEN** a translated selection is made
- **THEN** its technical key remains language independent

#### Scenario: Headless imports
- **WHEN** scientific modules are imported without Qt
- **THEN** processing remains independent of the GUI

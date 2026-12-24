## ADDED Requirements

### Requirement: Lens type selection
DDDD SHALL offer only rectilinear and fisheye in a non-editable localized lens type dropdown.

#### Scenario: New lens
- **WHEN** a user adds a lens
- **THEN** rectilinear is selected by default

#### Scenario: Edit lens
- **WHEN** a user edits a lens
- **THEN** the saved type is selected and saving writes the selected technical key

### Requirement: SPCC filter selection
DDDD SHALL provide a read-only SPCC dropdown using installed Siril OSC filter names.
#### Scenario: Choose a filter
- **WHEN** a user adds or edits a filter
- **THEN** the list offers the Siril default and available OSC filters without camera LPFs
- **AND** an unavailable saved name remains selectable

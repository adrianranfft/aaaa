## ADDED Requirements

### Requirement: Common brightness normalization
Because star reduction is nonlinear, panels SHALL be normalized to equal brightness before star processing, using a factor derived from common stars in the overlaps.

#### Scenario: Overlapping panels
- **WHEN** two panels overlap
- **THEN** a normalization factor is computed from shared stars

### Requirement: StarBeautifier workflow
Stars SHALL be separated linearly (`starnet -stretch`); StarBeautifier SHALL be applied to the star layer with identical parameters for all panels (tuned once on linear data); starless and star layers SHALL then be rendered in Hugin with identical geometry and merged.

#### Scenario: Same parameters
- **WHEN** StarBeautifier runs on several panels
- **THEN** every panel uses the same parameter set

### Requirement: Per-panel star processing with preview dialog
Star processing SHALL run per panel. A dialog SHALL let the user tune the parameters on one panel, preview the result on every other panel one at a time with ◀ ▶ buttons (in a popup), apply the parameter set to other panels (this panel, marked panels or all panels), and afterwards fine-tune each panel individually.

#### Scenario: Tune once, preview others
- **WHEN** the user has tuned the parameters on one panel and steps through the other panels with ◀ ▶
- **THEN** each panel shows the preview with the current parameter set

#### Scenario: Apply and refine
- **WHEN** the user applies the set to all panels and then opens one panel again
- **THEN** that panel's parameters can be changed without affecting the others

#### Scenario: Brightness precondition
- **WHEN** the dialog is opened
- **THEN** the panels are normalized to equal brightness first, because the reduction is nonlinear

### Requirement: Configurable GraXpert and replaceable tools
GraXpert installation path and AI models SHALL be configurable in settings; GraXpert denoising SHALL be an optional step between color (600) and export (700) that can be switched off per panel; star separation tools (StarNet, later StarXTerminator) SHALL be interchangeable.

#### Scenario: Settings
- **WHEN** the user sets the GraXpert path
- **THEN** background and denoising steps use that installation

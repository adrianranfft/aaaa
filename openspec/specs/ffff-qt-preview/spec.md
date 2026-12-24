# ffff-qt-preview Specification

## Purpose
TBD - created by archiving change ffff-qt-preview. Update Purpose after archive.
## Requirements
### Requirement: Optional Qt workflow
FFFF SHALL offer an independent bilingual Qt window with zoom, pan, coverage preview, settings and asynchronous export without requiring Qt for the original launcher.

#### Scenario: Preview a source
- **WHEN** a user selects an image or directory and generates a grid
- **THEN** the window displays the first image with facet outlines and coverage and allows fitting and zooming

#### Scenario: Export a previewed grid
- **WHEN** a user chooses an output folder and starts export
- **THEN** the existing splitter receives the previewed layout and reports progress and results in a collapsible log while the UI remains responsive

#### Scenario: Settings change
- **WHEN** the user changes grid parameters
- **THEN** export is unavailable until a matching preview succeeds


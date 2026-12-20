# background-removal Specification

## Purpose
TBD - created by archiving change wfpppp-background-color. Update Purpose after archive.
## Requirements
### Requirement: Two-stage removal
Background removal SHALL be mild per panel (step 550, before SPCC) and final on the finished panorama.

#### Scenario: Per-panel step
- **WHEN** step 550 runs on a sky panel
- **THEN** a mild removal (polynomial degree 1 by default) is applied before color calibration

### Requirement: Methods
The system SHALL support Siril polynomial, RBF, and GraXpert (via Siril's GraXpert `pyscript`, without sky mask).

#### Scenario: GraXpert
- **WHEN** GraXpert is chosen
- **THEN** it is invoked through Siril's script and no sky mask is used

### Requirement: Background dialog
The "Hintergrund einstellen" dialog SHALL allow tuning on a stacked panel with before/after preview, stepping through panels with ◀ ▶, creating parameter sets (default "mild"), per-panel sets (also later), and applying to this panel, marked panels or all panels.

#### Scenario: Apply to all
- **WHEN** the user chooses "alle Panels"
- **THEN** the set is assigned to every panel

### Requirement: Sky mask
The sky mask SHALL be estimated automatically from star density, correctable by click, and saved as `sky_mask.json`. Sample points SHALL lie only in the sky.

#### Scenario: Manual correction
- **WHEN** the user clicks to correct the mask
- **THEN** `sky_mask.json` is updated and samples respect it

### Requirement: Final removal on panorama
The same dialog SHALL offer "Finale Entfernung am Panorama …".

#### Scenario: Final removal
- **WHEN** the user starts the final removal
- **THEN** the chosen method runs on the panorama

### Requirement: Mild per-panel removal rationale
Per-panel removal MUST stay mild because different gradient removal per panel can cause brightness jumps in overlaps.

#### Scenario: Default parameter set
- **WHEN** no set is chosen
- **THEN** the "mild" set is used


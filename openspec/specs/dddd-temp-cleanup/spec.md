# dddd-temp-cleanup Specification

## Purpose
TBD - created by archiving change dddd-temp-cleanup. Update Purpose after archive.
## Requirements
### Requirement: DDDD temporary files
DDDD SHALL clean its unique workspace on success, error or cancellation by default and offer an unchecked bilingual retention option.

#### Scenario: Measurement ends
- **WHEN** a conversion job exits normally or exceptionally
- **THEN** DDDD attempts to remove only its workspace and reports any cleanup failure without masking the original outcome

#### Scenario: Retention selected
- **WHEN** the user enables retention before starting
- **THEN** DDDD preserves intermediate and solved files and logs the directory

#### Scenario: FITS input
- **WHEN** all selected images are FITS
- **THEN** DDDD uses them directly without creating or removing a workspace


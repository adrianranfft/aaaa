## MODIFIED Requirements
### Requirement: Export formats
Step 700 SHALL support linear 32-bit FIT, linear 16-bit TIFF and auto-stretched TIFF from the selected channel. For each requested stretched TIFF, Siril SHALL compute the stretch separately for each panel and independently for each RGB channel, leaving linear outputs unchanged.

#### Scenario: Export all formats
- **WHEN** step 700 completes with all formats selected
- **THEN** FIT, linear TIFF and stretched TIFF exist for the panel

#### Scenario: Independent channel stretch
- **WHEN** two RGB panels are exported with stretched TIFFs
- **THEN** each panel runs autostretch without -linked on its own linear image before saving its stretched TIFF

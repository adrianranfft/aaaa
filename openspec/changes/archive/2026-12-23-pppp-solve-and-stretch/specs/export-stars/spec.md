## MODIFIED Requirements
### Requirement: Export formats
Step 700 SHALL support linear 32-bit FIT, linear 16-bit TIFF and stretched TIFF. When at least two RGB sky panels request stretched TIFF in one run, PPPP SHALL derive one curve from the participating linear images and apply identical Siril MTF parameters to all channels of all participants. Linear outputs SHALL remain unchanged. Single, foreground and extracted channel exports SHALL retain individual autostretch.

#### Scenario: Panorama export
- **WHEN** two RGB sky panels with different backgrounds are exported together
- **THEN** both stretched TIFFs use the same recorded curve and the same linear value maps to the same display value

#### Scenario: Single export
- **WHEN** only one panel requests a stretched TIFF
- **THEN** Siril autostretch is used

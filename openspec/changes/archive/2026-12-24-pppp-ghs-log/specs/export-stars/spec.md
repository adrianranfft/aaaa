## MODIFIED Requirements
### Requirement: Export formats
Step 700 SHALL support linear FIT and TIFF and stretched TIFF. RGB sky panels SHALL use adaptive luminance GHS with a shared recorded model for joint exports after overlap correction. Linear data SHALL remain unchanged. Foreground and extracted channels SHALL retain individual autostretch.

#### Scenario: Panorama export
- **WHEN** multiple RGB sky panels request stretched TIFF
- **THEN** the same fitted stages apply to all participants

#### Scenario: Single export
- **WHEN** one RGB sky panel requests stretched TIFF
- **THEN** its sky samples determine the GHS curve and each pixel receives one common RGB gain

## ADDED Requirements
### Requirement: PPPP processing log
PPPP SHALL emit application log entries in the current language and keep commands, user data and earlier timestamped entries intact.
#### Scenario: Switch during use
- **WHEN** the interface switches from German to English or back
- **THEN** prior entries remain unchanged and new messages use the selected language

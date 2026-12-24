## Why
Windows can retain a Siril directory handle after a failed registration, blocking a repeat from conversion.
## What Changes
Move Siril to the project root before pipeline cleanup of existing step directories.
## Capabilities
### New Capabilities
### Modified Capabilities
- `step-control`: release working directories before cleanup.
## Impact
PPPP pipeline and regression tests.

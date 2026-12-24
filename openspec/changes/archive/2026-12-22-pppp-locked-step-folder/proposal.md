## Why
WinError 32 can persist even after Siril changes its directory.
## What Changes
Reuse an empty step directory when Windows blocks only its final removal.
## Capabilities
### New Capabilities
### Modified Capabilities
- `step-control`: handle locked empty step directories.
## Impact
Project cleanup, including automatic and manual intermediate removal.

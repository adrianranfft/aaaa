## Why
Failed or cancelled profile measurements can leave gigabytes of temporary images behind.
## What Changes
Clean each new DDDD workspace on exit unless the user selects retention.
## Capabilities
### New Capabilities
- `dddd-temp-cleanup` Per-run storage lifecycle.
### Modified Capabilities
None.
## Impact
DDDD measurement, translations and tests. Existing workspaces are untouched.

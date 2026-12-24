## Why
A cached cone cannot serve a new field offline.
## What Changes
Install all Hipparcos positions and magnitudes once and filter locally for DDDD.
## Capabilities
### New Capabilities
None.
### Modified Capabilities
- `hipparcos-retrieval` Prefer a full local catalogue for profile fitting.
## Impact
Shared lookup, DDDD cache, tests and installation notes. No solver changes.

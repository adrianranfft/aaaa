## Why
A VizieR HTTP 404 aborts profile measurement after solving.
## What Changes
Retry failed Hipparcos transport requests once via Harvard.
## Capabilities
### New Capabilities
- `hipparcos-retrieval` Reliable profile catalogue lookup.
### Modified Capabilities
None.
## Impact
aaaa_common/stars.py and offline tests. No new dependencies.

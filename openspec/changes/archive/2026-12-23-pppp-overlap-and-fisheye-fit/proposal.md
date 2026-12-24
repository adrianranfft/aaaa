## Why
A common display curve exposes colour and background seams. The Geminid master has internally consistent facets but a poor sky reference beyond the centre.

## What Changes
- Balance RGB panorama previews using robust sky overlap measurements before the common curve.
- Refine the fisheye sky mapping from local catalogue stars and a compatible DDDD model before facet generation. Keep the existing mapping if checks fail.

## Capabilities
### New Capabilities
- `meteor-master-refinement` validates catalogue fits for the FFFF handoff.
### Modified Capabilities
- `export-stars` adds overlap matching to the joint RGB stretch.

## Impact
PPPP export, SSSS facet generation, shared math and tests. Preserve input data and linear outputs. No change to native PTGui support.

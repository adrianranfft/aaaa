## Why

PPPP already places exported panels in Hugin. PTGui users need the same starting geometry and measured star pairs without manual re-entry. Local legacy conversion attempts have no confirmed import.

## What Changes

- Add an independent step 900 action for legacy text .pts projects using the existing experimental format, with version-specific acceptance tests.
- Share panel selection, geometry and point generation with Hugin. Preserve the existing Hugin action and outputs.
- Report omissions and compatibility limits explicitly. Require native reopen evidence before claiming support.

## Capabilities

### New Capabilities
- `ptgui-handoff` — Editable PTGui projects from PPPP TIFF exports.

### Modified Capabilities

None.

## Impact

PPPP panorama processing, step 900 UI, translations, tests and documentation. No installation of PTGui required for writing. Native verification requires suitable PTGui versions.

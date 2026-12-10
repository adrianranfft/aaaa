## Why

Stage 1 and 1b (0.2.0) are implemented but untested with real data. Several core assumptions about Siril behavior are unverified and could invalidate parts of the pipeline.

## What Changes

- Run WFPPPP and Meteors against real test data (NEFs of a Viltrox 16 mm panel, profile-measurement images, flats/darks/bias, Geminid series).
- Verify each assumption listed in the risk section of the source spec and record outcome.
- Define and implement the Python undistortion fallback if Siril rejects the self-generated `.wcs`.

## Capabilities

### New Capabilities
- `siril-integration`: verified behavior of Siril commands the pipeline depends on, with fallback.

### Modified Capabilities

## Impact

- Code: `siril_adapter`, `siril_cmds`, `profile_fit`, possibly new Python undistortion in `imgops`.
- Source: `specs/WFPPPP-Anforderungen.md` sections 8, 9.

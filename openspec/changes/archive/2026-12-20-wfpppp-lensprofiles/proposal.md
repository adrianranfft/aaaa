## Why

Lens distortion belongs to the lens (camera + lens + focal length + focus + filter), not to a panel. WFPPPP needs a reusable, measured distortion profile per equipment combination so that registration with `-disto` yields undistorted stacks, and Hugin gets correct a/b/c parameters.

## What Changes

- New tool **LensProfiles** (UI: "Objektivprofile", start script `LensProfiles.py`; renamed to DDDD in `rename-dddd-and-aaaa-common`) to measure and manage distortion profiles.
- Equipment database (cameras, lenses, filters incl. SPCC sensor/filter and narrowband data).
- Joint multi-image profile fit (radial k1–k3, optional tangential) with SIP `.wcs` output for Siril and Hugin a/b/c.
- Quality display, import of existing `.wcs`, status overview, portable profile storage with archive.

## Capabilities

### New Capabilities
- `lens-profiles`: equipment management, profile measurement/fit, quality metrics, status overview, storage.

### Modified Capabilities

## Impact

- Code: `lensmodel`, `profile_fit`, `profile_check`, `profiles`, `exif`, `app_profiles`, `LensProfiles.py`.
- Data: `profiles/` folder with `equipment.json` and one folder per profile, `_archive`.
- Consumed by: WFPPPP registration (`-disto`), SPCC step, Hugin export.
- Source: `specs/WFPPPP-Anforderungen.md` sections 1, 2.

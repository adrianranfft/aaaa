## 1. Test data

- [ ] 1.1 Collect NEFs of a Viltrox 16 mm panel, zenith images for profile, flats/darks/bias
- [ ] 1.2 Collect Geminid series for Meteors

## 2. Registration

- [ ] 2.1 `register -disto=file` with the self-generated `.wcs`
- [ ] 2.2 Best-image reference (`-2pass` + `seqapplyreg`) with `-disto`
- [ ] 2.3 Drizzle with `-disto`
- [ ] 2.4 `-disto` on export and foreground extrapolation
- [ ] 2.5 Extreme wide angle (Laowa 10 mm): SIP order and edge accuracy
- [ ] 2.6 Implement Python undistortion fallback if 2.1 fails

## 3. Later steps

- [ ] 3.1 Background: `set_bgsamples` orientation, `subsky -existing`
- [ ] 3.2 SPCC names (Z5 astromod, CLS-CCD) and local Gaia catalog
- [ ] 3.3 StarNet output file names
- [ ] 3.4 `setref` counting, paths with spaces, Astrometry.net index files
- [ ] 3.5 Meteors: memory/runtime at 2000–3000 frames
- [ ] 3.6 Stack solve: decide SIP order (PPPP uses 2, the OSC script 3) from real star counts and residuals
- [ ] 3.7 Stack solve orientation: decide whether `mirrorx -bottomup` (OSC script) is needed in PPPP; check against the Hugin control points
- [ ] 3.8 Check how Siril shows the long launcher file names in its script menu
- [ ] 3.8a Check whether Siril lists the module files in the subfolders (`aaaa_common/`, `pppp/`, ...) as scripts in its menu; if yes, find a way to hide them
- [ ] 3.8b Deploy: the Siril script folder `Siril_Scripts` still holds the old files (`PanelStack.py`, `panelstack/`, `StarBeautifier.py`, `Objektivprofile.py`, `wcs2pto.py`, `OSC_*.ssf`, `tests/`); remove them when the new structure is copied there, otherwise the menu shows duplicates
- [ ] 3.8c Start each of the four tools once inside a running Siril (dry-run tests passed with Siril's own Python 3.12 and sirilpy 1.0.10; TTTT stops at the Siril connection when Siril is not running)
- [ ] 3.9 Record all outcomes in `specs/WFPPPP-Anforderungen.md` section 8

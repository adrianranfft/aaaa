## Context

The source is the handoff "Fisheye Panel Splitter" (21.12.2026); this design adapts it to the project. Facts already in the project:

- `aaaa_common/lensmodel.py` has the fisheye `LensModel` (equidistant ψ with Kannala–Brandt radial terms, `FISHEYE_MAX_PSI` = 100°), `zpn_wcs` and `radec_to_vec`/`vec_to_radec`.
- `aaaa_common/crop_solve.py` solves a 2×2-binned 25 % centre crop. It turns the result into a full-frame local, ZPN (c3) or profile WCS.
- `ssss/sky_master.py` (`SkySolver`, cache `meteors/sky/wcs.json` with `method`) and `ssss/solve_plan.py` build the registered master.
- 2026-12-14 Z7II: frames 8288×5520, ZPN scale 0.0337°/px. 80 of 852 cached solves failed, with star counts like the solved ones.

## Goals / Non-Goals

**Goals:**
- An exact, tested facet mapping that uses DDDD profiles.
- Use A, the master split for Hugin/PTGui, with a WCS derived per facet.
- Use B, a facet solve that rescues frames the centre crop does not solve.
- Both uses are optional in SSSS and off by default.

**Non-Goals:**
- Lens calibration (DDDD).
- Exporting facets of every single frame from SSSS.
- Direct reprojection into the panorama (handoff M5).
- Stacking.

## Decisions

### D1 Separate tool FFFF, shared core
`ffff/geometry.py` holds rays, rotation, facet camera and lens projection, with no Siril and no UI. `ffff/mapping.py` holds the maps, masks, resampling and map cache. On top of these sit `ffff/layout.py` (JSON, validation, grid and gap fill, coverage, preview) and `ffff/export.py` (TIFF/FITS, manifest, resume), then `ffff/app_ffff.py` and `ffff/__main__.py` (CLI). SSSS imports `ffff.geometry`, `ffff.mapping` and `ffff.layout` directly (the only cross-tool imports besides PPPP → DDDD, checked by `tests/test_layout.py`). A shared package is simpler than copying, and FFFF stays usable on its own. Alternative rejected: a module only in `aaaa_common` (the user chose a separate tool).

### D2 Lens model: reuse `LensModel`, no second model
Projection goes through the existing `LensModel` (DDDD profile). Without a profile, FFFF uses the ZPN c3 measured by SSSS (as in `crop_solve`, R = ψ + c3·ψ³). If there is none either, it uses equidistant with f = hypot(W−1, H−1)/π, marked `approximate`. This guarantees that facet geometry and SSSS WCS use the same model. Using a separate θ-polynomial as in the handoff would risk two diverging conventions.

### D3 Resampling
The inverse maps are float32 and are computed once per (model hash, source shape, facet). The resampler is `cv2.remap` with Lanczos4 if `cv2` imports in Siril's Python. Otherwise it is a numpy bicubic resampler, and the facet is processed in tiles to keep within the memory budget. The default is bicubic for both, because Lanczos ringing on stars is a known risk. The interpolation is recorded in the manifest. A pixel is valid only if its whole interpolation neighbourhood lies inside the source mask.

### D4 Use A: derived WCS instead of a new solve
The master already has a full-frame WCS. Each facet gets a TAN WCS:
- CRVAL = sky direction of the facet centre via the master WCS;
- CD from the facet focal length and the facet's sky rotation, taken from the master WCS at the facet centre.

It is checked against the master WCS on a grid (spec: < 0.5 master px), and a facet that fails the check is written without a WCS and logged. Solving each facet would be slower and could fail.

### D5 Use B: facet solve as fallback in `SkySolver`
Only frames where the centre crop failed are tried. Facets are 30° wide (3:2) at full resolution: the facet pixel scale is the frame's central scale, about 900 px at 0.034°/px, with no binning. They cover the whole valid field in a fixed grid that is tried centre first, then outwards.

The search stops when 3 well-spread facets have solved (pairwise ≥ 40° apart), or when all facets have been tried. Facets with foreground, horizon or clouds simply fail and are skipped.

Combining the solved facets into one camera pose:
- every solved facet gives star rays in the fisheye camera frame (through the facet geometry) and their sky directions (through the facet solution);
- one rotation is fitted to all of them together (Kabsch / `lensmodel.kabsch`);
- the full-frame WCS is then built from the lens model and that rotation, as `profile_frame_wcs` does.

Consistency check: the pose from each solved facet alone may differ from the combined pose by at most the measured setup tolerance. If one does not agree, it is dropped as a false solve and logged. Without a DDDD profile (approximate or ZPN model), at least 2 solved facets ≥ 40° apart are required, because a single facet says little about the far edge when the model is uncertain. With a profile, 1 facet is enough. The cache entry gets `method="facet"` and `facet=<id>`. The plan needs no change: solved is solved. A check against frames that both methods solve guards the folding-back step.

### D5b Use A: field of view chosen by full-frame focal length
The user picks the facet field of view for the master split as a full-frame-equivalent focal length, so that facets match the other panels of the panorama (e.g. 24 mm). Horizontal field of view α = 2·atan(36 / (2·f)), vertical β = 2·atan(24 / (2·f)), 3:2 landscape. The UI shows both values, e.g. "24 mm ≙ 73,7° × 53,1°". Presets are 14, 20, 24, 28, 35 and 50 mm, plus a free value. The facet pixel size follows from the master's central pixel scale s, so the facet centre is neither upsampled nor reduced: width = 2·tan(α/2) / tan(s), e.g. about 2550 px at 24 mm and 0.034°/px. The facet layout follows from the chosen field of view: a grid with about 25 % overlap that covers the valid sky area of the master, shown in the preview before writing.

Gap fill (added 2026-12-22): rows by pitch with a yaw step widened by 1/cos(pitch) leave the diagonal corners of a wide fisheye uncovered (24 mm on the 2026-12-14 master: 20 % without facet). After the grid, the uncovered valid points (32 px grid) are split into connected regions; an extra facet of the grid's size is aimed at the normalised mean ray of the largest region (yaw = atan2(x, z), pitch = asin(y), roll 0) and kept when it covers at least 0.5 % of the valid area that was still open. Repeat until under 1 % is open, nothing useful can be added, or 12 extra facets (ids `g01` …). Simple and deterministic; an optimal cover is not the aim, overlap is cheap.

Automatic grid and preview (added 2026-12-22): the fixed 5-facet start layout (2400 × 1600 px, 70°, independent of the image scale) is gone. FFFF creates the grid as soon as an image is chosen and keeps doing so on changes of image, lens model or focal length while the layout is "automatic"; editing, loading or adding facets makes it hand-made and from then on it is only re-previewed. The CLI uses the 24 mm grid when neither `--layout` nor `--focal` is given.

### D5c Use A: sky mask of a filled master
A master filled by change `ssss-sky-fill` comes with `<stem>_himmelsmaske.png`. The split resamples it with the facet map by nearest neighbour and ANDs it with the validity mask; the facet TIFF gets the result as alpha (Hugin and PTGui respect alpha). Facets without sky are skipped. Hugin then composites the panorama foreground over the sky facets, and meteors behind the panorama's silhouette disappear there, not at the fisheye's silhouette.

### D6 Settings and storage
- SSSS project keys:
  - `facets.master` (bool),
  - `facets.solve` (bool),
  - `facets.layout` (path or null);
  - `facets.focal_mm` (full-frame-equivalent focal length for the master split, default 24).
- Facet output of the master goes to `meteors/facets/`.
- FFFF's own config goes to `ffff_layout.json` next to its output.
- UI texts are German with English in `aaaa_common/i18n.py`.

## Risks / Trade-offs

- **[Approximate model gives wrong facets]** Without a DDDD profile the edges are uncertain. → Mark `approximate` everywhere. Use A derives its WCS from the master, so the WCS is still correct; only straightness suffers.
- **[Facet solve does not help]** If those frames fail for another reason (e.g. star trailing, haze), facets will fail too. → Task 6 measures it on the 2026-12-14 gap before the option is advertised.
- **[cv2 not available in Siril's Python]** → numpy fallback, tested.
- **[Memory]** One 8288×5520 RGB 16-bit master is about 275 MB, and maps for 5 facets are about 2400×1600×8 B each. → Process facets one after another; reuse the maps.

## Open Questions

- Which panorama projection the user's Hugin/PTGui project uses (needed only for M5, out of scope).

## Findings before implementation

2026-12-13 Z7II, first camera position (21:31–00:57): about 110 solve attempts, 1 solved. The embedded preview of `DSC_1600` shows a sky almost fully covered by clouds lit by light pollution, with stars only in small gaps. The user confirms many clouds. The second position (03:28–04:22, `DSC_2700`) is clear apart from a cloud bank at the horizon and solves almost every frame. The failures are therefore weather, not lens model or plan. For use B on this night, expect at best a partial gain from frames with larger cloud gaps; task 6.1 measures it. Every extra solved frame of the fixed first position strengthens the pose for all its frames.

## Findings during implementation (2026-12-22)

- 2026-12-14 Z7II: the central scale of the solved frames is 62.4″/px = 0.0173°/px. The value 0.0337 quoted above is
  the ZPN coefficient c3, not the scale. At the real scale a 24 mm facet is about 4900 × 3270 px (scenario numbers
  in the spec stay a pure calculation example). For the probe of task 6.1, 30° facets are 1771 × 1181 px.
- SSSS imports `ffff.layout` too (grid layout for the master split), see D1.
- The FFFF window got a language switch like SSSS (user request).

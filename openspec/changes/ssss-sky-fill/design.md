## Context

- `ssss/sky_master.py` builds the registered master: trail crops are warped through each frame's WCS into the reference geometry and max-combined, then added to the reference image (`sky/sky_ref.fit`).
- The solve plan (`sky/frames.json`) holds a WCS (solved or derived by sidereal shift) for all frames of the night, and the RAW sources are known (`plan["sources"]`).
- `aaaa_common/imgops.sky_mask_auto` gives a coarse block mask from the star density (used by PPPP).
- Frames are 8288×5520 RGB float32 (≈ 550 MB). The memory budget (spec `meteor-memory-budget`) forbids keeping several full frames.
- Real data 2026-12-14 Z7II: silhouette luminance ≈ 1010, sky 1050–1400 (glow on the left), the reference frame DSC_4174 at 00:03.

## Goals / Non-Goals

**Goals:** trails behind the foreground hidden for a single image (`clip`); a sky layer without foreground and with a mask for the panorama (`fill`); default unchanged (`keep`).

**Non-Goals:** a horizon model from site coordinates; refraction correction of the WCS; filling the foreground with landscape; star-exact seams below 5° from the horizon.

## Decisions

### D1 Sky mask: block star density, refined at the silhouette
`sky_fill.sky_mask(data)`:
1. coarse mask from `imgops.sky_mask_auto` (blocks with stars, largest connected area, holes filled);
2. refinement in a band of ±2 blocks around the coarse border: background luminance (4× binned, median filtered, stars removed); threshold halfway between the sky and foreground medians inside the band; the side with the higher median is sky (silhouette against glow). If the two medians differ by less than 3 noise sigmas, the coarse border stays;
3. opening, holes filled, largest area, back to full size.

A manual PNG `meteors/sky/sky_mask.png` (white = sky, top row first, size of the reference) takes precedence for the reference frame. The automatic mask of the reference is written to `meteors/sky/sky_mask_auto.png` so that the user can correct a copy. Alternative rejected: a horizon from coordinates (needs site and refraction; the silhouette is local anyway).

### D2 `clip`: soft mask on the trail layer
The trail layer (max-combined warped crops) is multiplied by the reference sky mask blurred by 1.5 px. The background stays the reference image unchanged.

### D3 `fill`: fill frames
- **Choice:** frames with a WCS from the plan, the reference excluded, clouded frames (clear share below `CLEAR_SOLVE_MIN`) excluded when known; solved frames preferred. K frames (default 6, 2–12) chosen by time: the two ends of the night first, then evenly in between, so that rising and setting sky are covered.
- **Loading:** one frame at a time converted through Siril into `meteors/sky/work/fill/` and deleted after use (memory and disk).
- **Mapping:** reference pixel → sky → frame pixel on a coarse grid (16 px) and bilinear in between, as `_grid_map`. Only target pixels are sampled: reference foreground (mask 0) plus a seam band of 24 px into the reference sky.
- **Validity:** the frame pixel lies inside the frame, inside the frame's own sky mask, and at least `margin` from its own silhouette. `margin` = minimum distance from the horizon in degrees (default 5°) divided by the frame's central scale. This keeps the zone of strong refraction and extinction out.
- **Weight:** w = clip((d − margin) / feather, 0, 1), d = distance from the frame's silhouette in px (distance transform), feather = 3° in px. Overlapping fill frames are blended by weighted mean.
- **Brightness matching:** per fill frame and channel, a plane a + b·x + c·y is fitted to (reference − frame) in 64 px blocks (median per block, stars suppressed) where the reference sky and the valid frame overlap, and added to the frame. With fewer than 20 blocks only the median offset is used.
- **Seam:** inside the 24 px band the result goes linearly from the reference sky to the fill.

### D4 Output of `fill`
- Image = reference sky where mask = 1, fill where a fill frame covers, 0 elsewhere; plus the trail layer where the result has sky.
- Coverage mask (sky or filled) is written as `<stem>_himmelsmaske.png` (8 bit, top row first) and, for the TIF, as alpha channel (16-bit RGBA or float RGBA).
- The FITS stays three channels without alpha. The header gets `SKYFILL = T`, `SKYMASK = 'auto' | 'manual'` and a HISTORY line with the fill frames.
- Trails that lie outside the coverage are logged.

### D5 Settings
Project key `master.foreground` ∈ {`keep`, `clip`, `fill`} (default `keep`), `master.fill_frames` (default 6), `master.horizon_deg` (default 5). In the UI: a KeyCombo "Vordergrund" with the three keys, and two number fields that are enabled only for `fill`. All dropdowns read keys (rule `dropdown-keys`).

### D6 Where it runs
`sky_fill.py` holds mask, refinement, mapping, weights, matching and compositing without Siril. `sky_master.sky_master()` gets `foreground` and `fill` arguments; loading fill frames goes through the solver's Siril runner (`convert`), like the reference image. `build_sky_master` gets `sky=None | dict(mask, fill)` so that tests can pass synthetic data.

## Risks / Trade-offs

- **[Automatic mask wrong at trees or lit clouds]** → manual PNG takes precedence; the auto PNG is written for correction; the log names the sky share.
- **[Seams between fill frames]** → brightness plane per frame, feathered weights. Stars may double where the WCS of fill frames disagree (derived WCS near a setup change). → solved frames preferred.
- **[Runtime]** K full conversions and mappings; default 6. → only target pixels are sampled; frames one at a time.
- **[Refraction below the margin]** → margin default 5°, configurable.

## Open Questions

- Whether a single gain per frame is needed besides the plane offset (transparency changes). Decided after real data.

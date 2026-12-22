## Context

- Detection loads each frame (binned luminance) and already stores star patterns per batch in `meteors/work/state.json` (`patterns`, with `n` = number of stars). `solve_plan.MIN_STARS` = 15 marks a frame cloudy.
- On 2026-12-13 Z7II the clouded frames had 2500–5000 counted stars, so a count does not measure clouds.
- `sky_master.SkySolver` hands frames to Siril through `crop_solve`; `solve_plan.Plan._rank` already orders tries (cloudy last, then by star count).

## Goals / Non-Goals

**Goals:** a cheap, robust clear-sky share per frame and tile; no Siril calls for clouded frames; visible in the review; tile mask for FFFF.

**Non-Goals:** changing detection or classification; cloud masks per pixel; weather statistics.

## Decisions

### D1 Measure on the detection data, per tile
On the binned luminance already in memory:
1. Subtract a coarse background (median filter at about 1/16 of the short side).
2. In each tile, measure two values:
   - the background roughness, the robust spread of the coarse background inside the tile;
   - point sources, the local maxima above 5 σ of the residual whose second moments are compact and roughly round (size within the PSF range of the frame).
3. A tile is clear when its point-source density is at least a minimum and its roughness is at most a maximum.

Point shape and smooth background together tell stars from noise and lit cloud edges. Alternatives rejected:
- a star count alone, which fails as shown on 2026-12-13;
- brightness alone, which is affected by light pollution and the moon.

### D2 Thresholds from real data
The thresholds come from labelled tiles of three frames:
- `DSC_1600` and `DSC_2700` of 2026-12-13;
- one clear frame of 2026-12-14.

They are recorded in the design. The solve threshold defaults to 30 % and is a constant, not a UI setting, until data shows the need.

### D3 Storage
Run state per frame: `clear` (0–1) and `clear_tiles` (a bit string of the 12 × 8 grid). Projects also carry it in the trail CSV. Old runs without these keys behave as before.

### D4 Plan
`Plan._rank` sorts by (clear below threshold, −clear, cloudy, −stars, distance). Frames below the threshold are never tried. Anchor search falls through to the next window as today when a window has no clear frame.

## Risks / Trade-offs

- **[Thin haze passes as clear]** Stars visible through haze may still not solve. → That only costs the old amount of Siril time; no wrong data.
- **[Thresholds tuned on one camera]** → Recorded and kept as constants. Recheck with the Z5II.
- **[Extra time in detection]** Tile statistics on binned data are cheap. → Measured in the benchmark; the target is under 5 % of detection time.

## Chosen values (task 1.3)

Prototype on rawpy luminance, 4×4-binned like the star pattern, 12 × 8 tiles:
- background: grey opening 7 px, then Gaussian σ = 2 (0.11 s; a 9 px median filter took 2.4 s);
- stars: peaks above 6 σ of the tile noise and above 3 × the local 9 × 9 mean;
- a tile is clear with ≥ 3 stars per 10 000 binned px (≈ 10 per tile) and background roughness ≤ 1.0 × tile noise.

Clouded tiles had 0–15 stars and clear sky tiles 20–200; foreground and horizon glow show roughness 1.3–21. The global star count (`star_pattern.n`) is no cloud measure: 389–603 on the clouded frames.

| Frame | Situation | Clear share |
|---|---|---|
| 2026-12-13 `DSC_1600` | clouded (user) | 1 % |
| 2026-12-13 `DSC_1650` | clouded | 0 % |
| 2026-12-13 `DSC_2700` | clear, cloud bank at the horizon | 81 % |
| 2026-12-13 `DSC_2900` | dawn | 13 % |
| 2026-12-14 `DSC_4000` | clear | 87 % |

Cost: 0.33 s per frame (single thread, binned 2072 × 1380). Its share of the detection time is not measured yet (task 2.2).

## Context

The registered master (`ssss/sky_master.py`, `build_sky_master`) warps each selected trail crop into the reference geometry and max-combines it over the reference image. The crops are difference crops (frame − reference, `meteors.diff_crop`). Today each crop is cut with `trail_mask` (binary, dilated by `max(3, 1.5·width)` px) and clipped at 0:

```
part = np.where(mask, clip(crop, 0), 0)
```

Over the sky this hardly shows, because the cut edge sits on sky of similar brightness. On black, three effects become visible:

1. **Noise band with a hard edge**: inside the mask, clipped noise has a positive mean (about 0.4 σ for Gaussian noise); outside it is 0. The mask outline shows as a faint band with a sharp border.
2. **Background offset**: sky glow and transparency change between the frame and the reference; the difference crop has an offset and a gradient that fill the whole mask.
3. **Star residues**: stars that drift or twinkle between frame and reference leave positive spots inside the mask.

The WCS of the reference is already in the composite header (`master_header`), so the meteor-only file only needs the same header.

## Goals / Non-Goals

**Goals:**
- A meteor-only file on exact black, with WCS, from the same run as the composite.
- A transition from meteor to black without step, ring or band, verifiable on synthetic data.
- The composite stays identical with the default `composite`.

**Non-Goals:**
- Changing the composite's trail layer (it could later use the clean layer too; separate decision).
- A meteor-only output for the unregistered master.
- Alpha channel or premultiplied output; black plus *Screen*/*Add* is the intended blend.
- Removing star residues that lie exactly on the trail.

## Decisions

### 1. Clean layer = background-free crop × gate × envelope, all continuous

New module `ssss/meteor_layer.py`, `clean_layer(crop, trail) -> layer` on the crop grid (before warping):

1. **Background**: robust plane per channel (`a + b·x + c·y`) fitted to the crop pixels outside a wide exclusion zone around the trail (`envelope radius + 4 px`) and with |v| < 3 σ (iterated once, excludes star residues). Subtract it. *Alternative*: median only. Rejected because a sky glow gradient across a 300 px crop would leave a tilted residue.
2. **Noise**: σ of the luminance from the MAD of the same pixels.
3. **Profile gate**: the trail is cut into sections of 8 px along its direction. Per section the cross profile (luminance against distance from the segment, 0.5 px steps) is the **median** over the section, so star residues and single noise pixels do not move it. From it: the visible half width `w` (first distance where the profile drops below 2 sigmas of the median) and the strength `s` (profile peak in sigmas). A section is widened to the mean of its neighbours if they are wider (a flare widens, never narrows).
4. **Gate** `g(d, t) = smoothstep((w(t) + 1 − d)/2 + 0.5) · smoothstep((s(t) − 2)/(5 − 2))`, with `w` and `s` interpolated linearly along the trail (`t` clamped to the segment, so the caps take the end sections). smoothstep has zero slope at both ends, so there is no kink. The gate depends only on the geometry and the section profiles, not on single pixels: off the trail it is exactly as closed as the profile says, noise cannot open it.
5. **Envelope** `e(d)`: `d` = distance of a pixel to the trail segment (with round caps at both ends). `e = 1` for `d ≤ r_in`, raised-cosine fall to 0 at `r_out`, `0` beyond. `r_in = max(3, 1.5·width)` (today's mask radius), `r_out = r_in + max(4, width)`. A wider fall-off than today keeps the faint meteor halo; the gate makes sure no noise comes with it.
6. **Layer** `= max(v − plane, 0) · g · e` per channel, with `g` and `e` shared by all channels (no colour fringe). All factors are continuous and `e` is exactly 0 beyond `r_out`, so the layer is exactly 0 there.

*Alternative*: feathered binary mask only (blur the mask). Rejected: it softens the edge but keeps the noise band and the background offset inside.
*Alternative (tried first)*: per-pixel gate on a line signal (luminance smoothed along the trail, or a grey opening with a line along the trail). Rejected after synthetic tests: the gate opens on random noise lines, so values up to 0.5–1 σ reached the outer edge of the envelope and a star beside the trail passed with up to 27–39 % of its flux. The profile gate brings both to 0 there.
*Alternative*: hard threshold at k·σ. Rejected: it produces a visible step at the threshold contour and eats the faint ends of the trail.

### 2. Warp and combine unchanged

`warp_crop` already uses bilinear interpolation with `cval = 0`. Bilinear interpolation of a layer that is 0 at the crop border stays 0 there and stays continuous; max of continuous layers is continuous. The foreground factor (`soft` sky mask or fill coverage) is continuous too. So no new warping code; only the input layer changes.

### 3. One run, two layers

`build_sky_master` gets `content` (`composite` | `meteors` | `both`). For `meteors`/`both` it builds a second accumulator `acc_m` from the clean layers in the same trail loop (same WCS, same `warp_crop` box). For `meteors` alone the composite accumulator and background are not built. The foreground factor is applied to both accumulators. With `fill` and `meteors` alone the sky fill still runs, because its coverage decides where trails stay; this costs the fill time.

### 4. File, header and naming

- Name: `<stem>_meteors.fit` / `.tif`, with the master stem (`master_stem`). For `meteors` alone the composite name is not written.
- Header: `master_header(...)` (reference WCS with SIP via `to_header(relax=True)`), plus `LAYER = 'meteors'` and `HISTORY Meteor layer only, background is black (0)`.
- TIF: written by `_finish_master` like the composite with the chosen depth, without alpha. 0 maps to 0 in 16 bit, so black stays exact.
- Radiant check: drawn over the composite when it exists, else over the meteor-only file.
- FFFF facet split: from the composite when it exists, else from the meteor-only file (the facet code is content-agnostic).

### 5. Optional asinh stretch of the meteor-only TIF

`meteor_layer.stretch_asinh(data, k=STRETCH_K)`: `s` = 99.5th percentile of the luminance over pixels > 0; `y = clip(asinh(k·x/s) / asinh(k), 0, 1)`, the same scale for all channels (colours keep their ratio). `k` is a constant (start value 30).
- f(0) = 0 and the curve is continuous and rising, so exact black and the soft edge survive. The steep start lifts the faint fringe, so the gate (decision 1) must really remove the noise; the synthetic edge test also runs on the stretched layer.
- *Alternative*: Siril-like MTF with auto shadows. Rejected: auto shadows set a black point above 0 and cut the faint fringe hard, the exact edge the clean layer avoids.
- *Alternative*: normalise by the maximum. Rejected: one bright fireball would make every other trail dark.
- Only the meteor-only TIF; the FIT stays linear for registration and combining with linear data.

### 6. UI and project

- Step 4: `KeyCombo` "Inhalt" with `(composite, "Himmel mit Sternschnuppen")`, `(meteors, "Nur Sternschnuppen (schwarzer Hintergrund)")`, `(both, "Beides")`, read with `key()`; disabled for the unregistered mode, like the foreground setting. Tooltip explains *Screen*/*Add* and the WCS.
- Step 4: `KeyCombo` "TIF gestreckt" with `(linear, "linear")`, `(asinh, "asinh (für gestreckte Bilder)")`, enabled only when content is `meteors` or `both` and the format writes a TIF.
- Project: `master.content` and `master.stretch`, validated in `project.master_settings` (defaults `composite`, `linear`).

## Risks / Trade-offs

- [Faint meteor ends fall below the gate and get shorter] → The section median adds up a section's pixels, so a 2 σ trail still opens it; thresholds are constants in `meteor_layer.py` and covered by synthetic tests. Tune on the Geminids 2026 data before claiming real-data quality.
- [Star residue directly on the trail or in its visible wings stays] → Non-goal; it was in the composite as well. Visible as a bright spot on the trail, not at the edge.
- [A flare shorter than a section, wider than the trail] → Its core stays; its halo beyond the section width is cut softly, widened by the neighbour rule.
- [Clipped noise inside the visible width adds a little flux to very faint trails] → +3–15 % for 2–4 σ trails in the synthetic tests; it lies inside the trail, not at the edge.
- [Very wide, bright fireballs with a long glow extend beyond `r_out`] → The envelope uses the measured trail width; the glow is cut softly, not hard. Note in the log is not planned.
- [Trail with a curved path or a flare at the end] → Envelope distance is to the straight segment; `r_out` covers small deviations. Strongly curved trails are rare in short exposures.
- [`fill` with `meteors` alone costs the fill time] → Accepted; `clip` is the cheap choice and is explained in the tooltip.
- [Real-data behaviour untested] → Tests are synthetic; the change does not claim verified real-data quality.

## Open Questions

- Should the composite also use the clean layer later (cleaner edges over the sky as well)? Left for a separate change, because it changes the default output.

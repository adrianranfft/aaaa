## Context
The eleven RGB stacks have WCS and strong edge falloff. The meteor master carries an approximate ZPN solution and has independent sky geometry.
## Goals / Non-Goals
Improve consistency of the sky before display stretching and use one physical lens model for all facets. No edits to sources, linear products or persistent DDDD profiles. Do not invent missing foreground, flatten real sky features or warp individual trails.
## Decisions
Compare local median colours at corresponding sky positions in linear FITS. Fit regularized per-channel offsets and radial terms jointly with robust outlier rejection. Reserve spatial samples for acceptance and fall back to unchanged exports when coverage or validation fails. Keep the common curve.
Use the local Hipparcos cache and existing DDDD model fitting on a training subset. Score a separate subset and verify the resulting ZPN mapping before generating all facets in a single frame. Skip unsupported inputs. Save fit diagnostics and validate on the 15 December dataset separately from production files.
## Risks / Trade-offs
Background matching cannot distinguish all spatial gradients from lens shading. Sparse stellar coverage and wrong profiles require conservative rejection. Projected residuals are distinct from source pixel errors.

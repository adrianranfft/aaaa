## Context

The planner uses ordered step ids and expects internal output markers.

## Goals / Non-Goals

Reuse finished sky panels. No automatic stacking of single exposures or conversion of existing Lights panels.

## Decisions

Add a separate Qt FITS import action creating a sky panel. Store an absolute read-only source and detected WCS state. Use it as the initial image without synthetic markers. Default legacy projects to Lights. Validate before processing.

## Risks / Trade-offs

External paths must remain accessible. A usable celestial transformation cannot establish astrometric accuracy.

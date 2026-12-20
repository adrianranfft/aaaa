## Context

Registered images make stars static, so a difference to the stack or median isolates transient streaks. Memory and runtime matter at 2000–3000 frames.

## Goals / Non-Goals

**Goals:** robust detection, editable results, one master per panel.

**Non-Goals:** very faint meteors lost in noise; detection on unregistered frames.

## Decisions

- **Separate tool** with its own UI, core in UI-free `meteors` module for testing.
- **Maximum combine on difference images** (background already subtracted).
- **Use sky only** when not tracked, since foreground smears in registered frames.

## Risks / Trade-offs

- Registration interpolation softens streaks slightly (same interpolation as the stack).
- Detection on unregistered images is sharper but median comparison needs registered images.
- Memory/time with 2000–3000 frames: median computed in strips, one full frame in memory per image.

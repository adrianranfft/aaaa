## Context
Controller headers differ and two views lack a language choice.
## Goals / Non-Goals
Keep the selector compact and visible at the top right of standalone main windows. Leave nested dialogs in the parent's language.
## Decisions
Share a native Qt combo with stable language keys. Anchor it using layouts. Preserve existing callbacks and translate WWWW and the compact editor without discarding input.
## Risks / Trade-offs
Test narrow and wide layouts after rebuilding controls.
## Migration Plan
No configuration format changes.

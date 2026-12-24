## Context
Five existing controllers mix processing, callbacks and Tk layout declarations. FFFF has a native Qt pilot.
## Goals / Non-Goals
Make Qt the standard without duplicating scientific logic. Do not remove the legacy implementation until interactive validation.
## Decisions
Use PySide6 widgets behind a shared adapter for existing controller declarations. Keep one starter per tool. Use stable keys and existing translations. New UI code must use PySide6 directly. Preserve explicit --tk recovery only.
## Risks / Trade-offs
Geometry, events and canvas rendering need real Qt smoke tests. Siril still needs interactive verification.
## Migration Plan
Install essentials in Siril. Use the existing FFFF pilot by default and retain the full editor through the adapted controller.

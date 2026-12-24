## Context
Panel numbers and optional LIGHTS directories coexist with unstructured nights.
## Goals / Non-Goals
Preserve EXIF separation and ordinary imports. No changes to stacking or the project schema.
## Decisions
Use the nearest explicit numbered panel ancestor as a partition. Recognize Softstar and Softstart as independent overlays. After solving, compare unit-sphere distances within 3 degrees with a 0.5 degree uniqueness margin, preserving file identities. Leave overlays unchecked. Keep meteor TIFFs visible but unchecked in structured nights.
## Risks / Trade-offs
Unsolved or ambiguous matches need review. A measured centre is a candidate for registration, not proof of alignment.

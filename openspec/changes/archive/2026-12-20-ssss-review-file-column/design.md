## Context

`Trail.file` holds the base name of the source frame for every trail (folder and RAW-batch input). The list (`ttk.Treeview` in `MeteorWindow`) is built from the `cols` tuple and `_values(t)`; the cutout caption is drawn in `_show`.

## Goals / Non-Goals

**Goals:** make the RAW file of a trail visible in the list and in the cutout.
**Non-Goals:** renaming or changing the meaning of the frame number; sorting by column.

## Decisions

- D1: New column `file` ("Datei", 110 px, left-aligned) after `frame`. The frame number stays, because keys (←/→) and the full-frame caption use it.
- D2: Only the base name is shown (`os.path.basename`), so long paths do not widen the list.
- D3: The cutout caption becomes `#id · Bild n · <file> · class shower`.

## Risks / Trade-offs

- [Wider list] → the note column stretches and absorbs it; file column has a fixed width.

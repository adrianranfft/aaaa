## Context
FFFF already provides model, layout and export functions independent of Tk.
## Goals / Non-Goals
Test a dark bilingual preview and export workflow. Full manual facet editing stays in Tk.
## Decisions
Use --qt on the existing launcher to preserve one launcher per tool, Qt graphics view and background QThread with queued signals. Keep source selection immutable during work. Render through the existing preview function in a private temporary directory.
## Risks / Trade-offs
Large grids can take time. Disable conflicting actions and closing until workers finish. Qt is optional and isolated from Tk imports.
## Migration Plan
Install PySide6-Essentials for the optional mode only. Omit --qt to return to Tk.

## Context

Siril lists scripts by file name, so the long launcher names already group tools. The hub is a convenience, not a necessity; it should stay small.

## Goals / Non-Goals

**Goals:** one entry point with short descriptions.
**Non-Goals:** a plug-in system, shared project state between tools, replacing the Siril menu entries.

## Decisions

- **Tool list as data** (`aaaa/tools.py`): name, meaning, description key, import path, window class. The hub reads it, no tool code changes.
- **tkinter cards**, same theme and `ui_common` helpers as the other tools.
- **Allowed cross imports** are the hub's lazy imports of the window classes, listed in `tests/test_layout.py`.

## Risks / Trade-offs

- Another cross-tool dependency that has to be maintained when a tool is added.
- Siril may handle several Python windows in one process differently; to be verified at the first real run.

## Open Questions

- Should the hub also show the status of the profile folder and the last PPPP project?

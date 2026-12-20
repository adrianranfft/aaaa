## Context

The review (`MeteorWindow` in `ssss/app_ssss.py`) has one `ttk.Treeview` (`self.tv`) filled by `_fill()` with all trails; keys are bound on the list and the full-frame canvas (`_bind_keys`); `_changed()` updates single rows. Classes come from `M.CLASSES`.

## Goals / Non-Goals

**Goals:** per-class review in tabs with counts, keyboard-only use kept, confirmed meteors that need no second review.

**Non-Goals:** changing classification, hiding trails from state/CSV/master, persisting the active tab in the project file.

## Decisions

### D1: One list, a tab bar as filter
A `ttk.Notebook` with empty frames serves only as tab bar above the existing Treeview; switching a tab refills the one list with a filter. *Alternative:* one Treeview per tab – duplicates bindings, selection handling and row updates five to seven times.

### D2: Tab definitions as a pure function
`review_tabs(trails, classes)` in `ssss/review_tabs.py` returns `[(key, title, predicate)]` and `tab_counts()`; no Tk, so it is unit-tested. Keys: the class names, `"_sel"`, `"_all"`. Titles use the existing class texts (`CLS_TXT`, with a fallback to the class name for classes without text).

### D3: Stable rows
`_changed()` only updates the rows and the tab titles; the list is refilled only on tab switch, new detection, project open and language switch. So pressing U in "Angewählt" or M in "Satellit" does not make the cursor jump.

### D4: Mark (M) and unmark (U) instead of toggles
Two explicit keys replace X/Space (toggle), Shift+X (toggle frame) and P (select): M = marked (`mark_meteor`: class "meteor", selected, `extra["confirmed"] = True`, note `vorher: <old class>` on a class change), U = unmarked (`unmark`: deselected, confirmation removed, class kept); Shift+M / Shift+U for the whole frame. A second M changes nothing – an explicit key never flips a decision by accident, which matters when going through hundreds of rows fast. M does both rescue (from another tab) and final confirmation (in "Meteor"), because both are the same decision. Stored in `Trail.extra` (saved in the project via `asdict`, no format change). "Klasse ändern" calls `unconfirm`; `_select_where` ("Nur Meteore", "Nur Strom") keeps confirmed trails selected; `assign_radiant(set_class=True)` skips confirmed trails. Both honour "Nach Auswahl weiter". The button "Auswahl an/aus" becomes "Markieren (M)" and "Abwählen (U)", a double click marks.
This supersedes the toggle keys of the unarchived change `ssss-review-overlay` (its spec and design still describe X/P); when both are archived, this change's requirement is the current one.
*Alternatives:* keep X as toggle next to M/U – two ways to the same result, and a toggle can silently undo a decision; separate keys for rescue (M) and confirmation (F) – two keys for one decision.

### D5: Tab switching keys
Ctrl+Tab / Ctrl+Shift+Tab bound on the list and the canvas (Tk's built-in notebook traversal works only when the notebook itself has the focus). After switching, the first row is focused and the list gets the keyboard focus. On Windows Shift+Tab arrives as `<Control-Shift-Tab>` or `<Control-ISO_Left_Tab>` depending on the keyboard: both are bound.

## Risks / Trade-offs

- [The "Kandidaten" tab is empty after a detection with no meteors] → the first non-empty tab in tab order is opened instead.
- [A class change via "Klasse ändern" makes a row "wrong" for its tab until refilled] → intended (D3); the class column shows the new class.

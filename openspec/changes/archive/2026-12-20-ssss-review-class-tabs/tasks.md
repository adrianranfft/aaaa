## 1. Tab logic

- [x] 1.1 `ssss/review_tabs.py`: `review_tabs(classes, cls_txt)` -> list of (key, title, predicate) with "Kandidaten", "Bestätigt", other classes, "Angewählt", "Alle"; `tab_counts`, `tab_title`, `first_tab`, `confirm_meteor` (key M), `unconfirm`
- [x] 1.2 Tests: tab order and counts; new class gets a tab; confirm from another class (note), undo with a second M, confirm in the meteor tab
- [x] 1.3 `meteors.py`: CSV column "bestaetigt"; `assign_radiant` does not change confirmed trails; tests

## 2. Review UI

- [x] 2.1 Notebook tab bar above the list; `_fill()` shows only the rows of the active tab; first non-empty tab (Meteor preferred) after detection / project open
- [x] 2.2 `_changed()` updates rows and tab titles without refilling; refill on tab switch
- [x] 2.3 Ctrl+Tab / Ctrl+Shift+Tab on list and canvas; focus stays in the list
- [x] 2.4 Key M (with "Nach Auswahl weiter"); deselecting and "Klasse ändern" call `unconfirm`; "Nur Meteore"/"Nur Strom" keep confirmed trails selected; frame jump ←→ restricted to the visible rows (already uses the list children – verify)
- [x] 2.5 Language switch keeps the active tab
- [x] 2.6 Key line, help text (keys, tabs) and i18n strings (German + English)
- [x] 2.8 Mark/unmark instead of toggles: `mark_meteor` (no toggle) and `unmark` in `review_tabs.py` with tests; keys M, U, Shift+M, Shift+U; X, Space, P removed; buttons "Markieren (M)" / "Abwählen (U)"; double click marks; key line, help, i18n
- [x] 2.7 Master status next to the cutout: `master_status(t)` in `review_tabs.py` (text, colour) with tests; label right of the cutout, updated in `_show` and `_changed`; neutral without active trail; help text and i18n

## 3. Wrap-up

- [x] 3.1 Run all tests in `tests/`
- [x] 3.2 Start the SSSS window once and check the tabs with a saved project (if one is available); state clearly what was not checked – done headless (withdrawn Tk window, saving disabled) on the 2026-12-13 project: tab counts, Ctrl+Tab, M, U, language switch. Not checked: visible layout and real key presses
- [x] 3.3 `openspec validate ssss-review-class-tabs`

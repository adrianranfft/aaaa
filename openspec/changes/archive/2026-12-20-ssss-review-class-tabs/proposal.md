## Why

A RAW-batch night yields well over a thousand candidates in one flat list (2026-12-13: 1745 candidates, about 120 of them classified "meteor"). Reviewing it means scrolling through all classes mixed. The natural workflow is per class: first go through satellites, aircraft, uncertain and artefacts to rescue missed meteors, then go through the meteors to drop false positives.

## What Changes

- The review list gets a row of tabs: "Kandidaten" (class meteor, not yet confirmed), "Bestätigt" (confirmed meteors), one per further class (in the order of `CLASSES`, so a class added later – e.g. "artefakt" from `ssss-false-positive-filters` – gets its tab automatically), plus "Angewählt" (selected = goes into the master) and "Alle". Each tab title shows its count.
- The list shows only the trails of the active tab; all keys work as before inside that tab (↑↓, ←→, X, P, U, zoom).
- Ctrl+Tab / Ctrl+Shift+Tab switch tabs from the list or the full-frame preview.
- Keys **M** (marked) and **U** (unmarked) replace the toggle keys X/Space, Shift+X and P: M = confirmed meteor in the master (class "meteor", selected, confirmed – rescue from another tab and final confirmation in the meteor tab), U = out of the master and not confirmed; Shift+M / Shift+U for the whole frame; a second M changes nothing. Confirmed meteors move to "Bestätigt" and need no further review. Stored in the project and the CSV; "Nur Meteore"/"Nur Strom" and automatic classification never undo it. Supersedes the toggle keys of `ssss-review-overlay`.
- A trail whose class or selection changes stays visible in the current tab until the tab is switched or reopened, so the cursor does not jump; the counts update at once.
- Right of the cutout preview a colour-coded master status of the active trail: green "X Master" (selected), red "– kein Master" (not selected), plus "bestätigt" for confirmed meteors.
- Unchanged: the full-frame preview still outlines all trails of the frame; "Nur Meteore", "Nur Strom" and "Klasse ändern" act as before; nothing is removed from state, CSV or project.

## Capabilities

### New Capabilities
- `meteor-review-tabs`: class tabs in the SSSS review, tab switching keys, key M.

### Modified Capabilities
<!-- The review requirements live in the unarchived change ssss-review-overlay; openspec/specs/ has only tool-layout. Specified as ADDED. -->

## Impact

- `ssss/app_ssss.py`: notebook tab bar above the list, filtered `_fill`, counts, key bindings, key line and help text.
- `ssss/meteors.py`: CSV column "bestaetigt"; `assign_radiant` leaves the class of confirmed trails alone.
- `aaaa_common/i18n.py`: new strings (tab titles, key line, help).
- New `ssss/review_tabs.py`: pure tab logic, testable without Tk.
- No change to detection, classification, state or files on disk.

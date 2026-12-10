## Why

With four tools whose launchers sort by name in Siril's script menu, a single entry point could show all tools with their four letters and a short description, and open them with one click. It was decided to plan this as its own change (decision #9 of `resolve-open-questions`).

## What Changes

- New launcher **AAAA** ("Adrian's Awesome Astro Apps"): a small window with one card per tool (letters, meaning, one-line description, button "Start").
- Follows the naming rule: four identical letters, launcher `AAAA_Adrians_Awesome_Astro_Apps.py`, code folder `aaaa/`.
- The tools stay independently startable from the Siril menu.

## Capabilities

### New Capabilities
- `hub-launcher`: start window listing all tools and opening them.

### Modified Capabilities

## Impact

- New: launcher, folder `aaaa/` (one small module), texts in `aaaa_common/i18n.py`, test in `tests/`.
- `tool-layout` gains a fifth tool entry (listed in the layout test and in `.claude/rules/tool-naming.md`).
- No change to existing tools.

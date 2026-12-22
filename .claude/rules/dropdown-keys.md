# Dropdowns work with technical keys

Every dropdown (`ttk.Combobox`) works with **technical keys**. The shown text is only a label: it is translated into the UI language and is never read back as data.

## Rules

- Use `aaaa_common.ui_common.KeyCombo` with `(key, German label)` pairs. Read with `key()`, set with `set_key()`. Never use `get()`, `current()` index arithmetic or a `textvariable` to find out what was chosen.
- Keys are stable and language-independent: the values the core, files and project files use (e.g. `"Geminiden"` for `meteors.SHOWERS`, `"anchors"`, `"both"`, `16`). Store keys, never labels, in projects, configs, file names and logs meant for parsing.
- Labels stay German in the code and get their English translation in `i18n.py`, like every UI text.
- When reading old project or config files, map labels that slipped in before back to their key (see `ssss.app_ssss.shower_key`).
- Free-text comboboxes (the user types a new name, e.g. a filter name) and lists whose entries are data themselves (file paths, camera names) are exempt from translation, but still read their value as data, not as a translated label.

**Why:** On 2026-12-21 the English SSSS interface passed the shown name "Geminids" instead of the key "Geminiden" to the radiant assignment. No trail matched the shower, the filtered master had 0 trails and the radiant check was skipped. The radiant assignment never worked in English before.

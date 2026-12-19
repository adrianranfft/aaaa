## 1. Classification

- [x] 1.1 `classify`: satellite series across a gap of one frame (constant motion check)
- [x] 1.2 Aircraft by periodic brightness along the trail (autocorrelation on the trail crop profile)
- [x] 1.3 Tests: gap series → satellit; dashed synthetic trail → flugzeug; isolated meteor stays meteor; nothing removed

## 2. Previews

- [x] 2.1 `meteors.save_preview(frame, path, width=2000)` (block mean, asinh stretch, 8-bit PNG, scale in trail extra)
- [x] 2.2 `BatchRun`: write previews of hit frames before deleting the batch folder; FITS input: on demand
- [x] 2.3 Tests: preview only for hit frames, exists after batch cleanup, scale factor correct

## 3. Meteor frames folder

- [x] 3.1 Manifest in `export_frames`; new `sync_frames` (remove only matching manifest entries inside the folder, never the source)
- [x] 3.2 Tests: deselected frame removed, original unchanged, foreign file kept, changed file kept

## 4. UI

- [x] 4.1 Second preview pane with full frame and red overlay (selected highlighted, deselected dashed), cutout preview unchanged
- [x] 4.2 Mouse-wheel zoom, drag pan, full-resolution crops when zoomed in
- [x] 4.3 Keyboard-only review: focus on the list after detection; Up/Down, Left/Right (frames), X/Space toggle, Shift+X frame, P/U, option "Nach Auswahl weiter", +/−/0 zoom; key help line
- [x] 4.4 Sync `meteor_frames/` on selection change (debounced) and on master
- [x] 4.5 Language selector (Deutsch/English) like PPPP: saved in the shared config, window rebuilt without restart
- [x] 4.6 Help window (button "Hilfe", F1 / ?, Escape closes): workflow, keys, classes, selection column, `meteor_frames/`
- [x] 4.7 UI texts DE/EN in `i18n.py`

## 5. Verification

- [x] 5.1 Run all tests in `tests/`
- [x] 5.2 Real-data check on the 2026-12-15 validation sets: classes of the known satellite series (6004/6006, 6035–6041) and aircraft 6007; report what was measured only

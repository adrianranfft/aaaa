## Context

`ssss/app_ssss.py` builds the whole window in one `_build`: an input frame, a detection frame that also holds the master settings and the buttons "Erkennen" and "Meteor-Master erstellen", then a paned area with the review (class tabs, list, cutout, overlay) and the log. Shower and radiant tolerance are fields of `meteors.Params` and sit in the detection frame, although they only matter for the radiant assignment, which in practice happens with the registered master (`sky_master` → `frame_wcs_map` → `assign_radiant`).

The radiant check of 2026-12-14 was a scratch script: frame WCS from `meteors/sky/frames.json`, master WCS from the master FITS header, great circle of every trail, backward extension sampled on the sphere and projected into the master, drawn with PIL. It showed that solved and derived frames agree (median 1.3° / 1.4°), so off-radiant trails are sporadic.

## Goals / Non-Goals

**Goals:**
- A visible order of the work, each step on its own tab, without taking away the freedom to go back.
- The master as its own step with all its settings, including shower, radiant tolerance and the new shower filter.
- The radiant check as a permanent view, saved with the master.

**Non-Goals:**
- No change to detection, classification, solve plan or warping.
- No guided wizard with "Weiter"/"Zurück" buttons.
- No interactive editing in the check view (it is a picture plus a list).

## Decisions

### D1 Step tabs instead of a guided procedure
A `ttk.Notebook` with five tabs. Tabs are disabled (`state="disabled"`) until their precondition holds. Reason: the review is iterative (detect → review → change strictness → master → check → back to review), a wizard would force a linear path. The tabs show the order; the unlock rule shows what is missing. ttk has no tooltips per tab, so a hint line in the header row above the tab bar names the missing precondition of the first disabled tab.

`_update_steps()` computes the states from: input folder set, `self.trails` non-empty, last registered master file present. It is called after input change, detection, project open, master build.

### D2 Content per tab
- Tab 1 holds today's "Eingang" frame unchanged.
- Tab 2 holds the detection fields (`PFIELDS`, `PFIELDS2` without `radiant_tol`), strictness, workers, RAM share, "▶ Erkennen", "Abbrechen".
- Tab 3 holds today's paned review area (list left, cutout and overlay right).
- Tab 4 holds today's master frame `mf` plus shower, radiant tolerance, the checkbox "Nur Spuren des Stroms", "Meteor-Master erstellen" and "Abbrechen".
- Tab 5 holds the check view: a canvas with the scaled JPG left, summary and list of off-radiant trails right.

`radiant_tol` and `shower` stay fields of `meteors.Params` (project format unchanged); only their widgets move to tab 4. `_params()` still reads all widgets.

The review keys are bound to the list and overlay widgets only (`_bind_keys(self.tv)`, `_bind_keys(self.ov)`), so they already act only in tab 3. Strg+1…5 are bound on the toplevel.

### D3 Shower membership in one place
New `meteors.on_radiant(t, p)` → bool: `t.shower == p.shower` after `assign_radiant`. `assign_radiant` already applies distance and direction rules; the filter uses its result instead of a second implementation. Before filtering, `assign_radiant(..., set_class=False)` is run with the current WCS map, so a changed tolerance takes effect.

### D4 Filter inside the registered run
`sky_master(..., keep=None)`: after the WCS per hit frame is known (plan or `fill_by_time`) and before `build_sky_master`, it calls `keep(trails, wcs_of)` and builds only with the returned trails. The app passes a `keep` that always runs `assign_radiant` (so the column "Radiant °" is current) and, with the filter on, returns the shower trails; it logs used / off-radiant / without WCS. `sky_master` keeps its return value; the app derives the trails in the master from the `keep` result minus the skipped trails, and stores their ids in the check's meta JSON.

Unregistered mode with filter: radiant distances from `frame_wcs_map` (earlier registered run) or the solved image; `assign_radiant` with that map, then filter. Without any WCS: message, no master.

### D5 File names
`<name>_meteor_master_<mode>[_<shower>].fit/.tif`; the shower name with spaces and brackets replaced by `_` (e.g. `Tauriden_Sued`). Check image: `<master stem>_radiantkontrolle.jpg`, metadata `<master stem>_radiantkontrolle.json` (`shower`, `tol`, `used` trail ids, `master` file name). The project's `master` block gets `last` = file name of the last registered master; tab 5 shows that one. Older projects without `last` fall back to `<name>_meteor_master_registriert.fit` if it exists. The meta JSON also stores the per-trail results (distance, membership, WCS kind), so reopening needs no WCS computation.

### D5a Own master name
`meteors.master_stem(user, run_name, mode, shower, filt)` returns the file stem: the cleaned user name (extension dropped, `<>:"/\|?*` → `_`, trailing dots/spaces removed) or the automatic name of D5. The app shows `<stem>.fit` next to the field (traces on name, mode, shower, filter). Only a user-given name that hits an existing file triggers the overwrite question, so the automatic flow stays as it is. The name is stored as `master.name`.

### D5b File format
The builders keep writing FIT (`build_master`, `build_master_from_crops`, `build_sky_master`). For "TIF" only the FIT is written to `work/master_tmp.fit` and removed after the TIF and the radiant check are written, so an existing `<stem>.fit` of an earlier run is not touched. `imgops.write_tiff(path, data, depth)` writes with `tifffile` (present in Siril's Python): FITS order (C, H, W) → rows flipped (FITS row 0 is the bottom) → (H, W, C); 16 bit scaled as the spec says, 32 bit float unchanged. Siril's `savetif` is no longer used for the master, so FIT and TIF look the same with and without Siril. `master.last` names the kept main file (`.fit`, or `.tif` when TIF only); the check files follow its stem. Project keys `master.format` (`both` / `fit` / `tif`) and `master.depth` (16 / 32).

### D6 `ssss/radiant_check.py`
- `geometry(trails, wcs_of, ref_wcs, shower_radec, tol, scale)` → dict with per trail: id, frame, file, segment (ref px / scale), extension polyline, distance, `member`, `wcs_kind` ("gelöst"/"abgeleitet" from the plan record); radiant pixel or None; summary (n, members, median of members split by WCS kind). Pure numpy + astropy WCS.
- `render(master_path, geo, out_jpg, max_width=2000)`: reads the master FITS with memmap, strided down-sampling (no full load of 550 MB), percentile stretch, PIL drawing, JPEG quality 90.
- The WCS kind comes from `frames.json` (`solved` true/false) or the solve cache.

The extension is sampled on the sphere every 0.5° over 70° from the trail end nearer to the radiant and projected with `all_world2pix`; points outside the image (+ margin) or non-finite are dropped, so the fisheye curvature is shown.

### D7 Tab 5 display
The JPG is loaded with PIL and scaled to the canvas on `<Configure>`. The list is a `ttk.Treeview` (file, time, distance, WCS kind); double-click → `_goto_trail(id)`: select tab 3, switch the class tab to the trail's class, select and show the row.

### D8 Overlay fit in a hidden tab
The full-frame overlay of the review is fitted to its canvas. While tab 3 is hidden the canvas has no size, so the fit is marked and repeated on the next `<Configure>` of the canvas.

### D9 Dropdowns with keys
Every SSSS dropdown is a `ui_common.KeyCombo`: `(key, German label)` pairs, label translated for display, `key()` / `set_key()` for reading and setting (project rule `dropdown-keys.md`). Found on the first English run: the shower list handed the label "Geminids" to the radiant assignment. Stored projects with a translated shower name are mapped back by `shower_key`.

## Risks / Trade-offs

- [Large `_build` rewrite can break widget references used elsewhere] → keep every widget attribute name (`self.nf`, `self.v_mode`, `self.cb_plan`, …), only change parents; run the existing UI-free tests and a manual start.
- [Language switch rebuilds the window] → `_switch_language` already rebuilds; remember the active step tab like `_tab_key`.
- [Reading the master for the check costs time] → strided memmap read; done inside the master job, not on the UI thread.
- [Filter result depends on WCS of frames derived over long gaps] → the check view shows solved vs derived medians, so such a problem would be visible.

## Migration Plan

Project files keep their format version; new keys (`master.filter`, `master.last`, `step`) are optional with defaults. Older projects open with the filter off and tab 3 shown.

## Open Questions

None.

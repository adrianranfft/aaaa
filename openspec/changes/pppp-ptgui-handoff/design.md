## Context

[PTGui version history](https://ptgui.com/versionhistory.html) confirms JSON .pts since 11 and one-based UI numbering. [PTGui Support](https://groups.google.com/g/ptgui/c/hjUYkMnpYmk) describes the unfinished schema. [Project generation discussion](https://groups.google.com/g/ptgui/c/iH4FbEcWP0w) describes filename replacement. Neither UI numbers nor the application major version establish serialized indices or schema revision.

Local PPPP-Pano-1223/900_panorama/*_legacy.pts starts with Panorama Tools text even where fileversion says 11. PTGui11/*.pts carries a Trial header and is unreadable as JSON. See specs/pppp-panotest-plan.md for the failed legacy runs. Neither is a JSON fixture or proof of import.

## Goals / Non-Goals

Generate an editable initial alignment offline. Keep the existing Hugin workflow. Leave optimization, horizon adjustment, rendering, meteor layers, linked exposure stacks and embedded masks to subsequent work. Keep existing mask sidecars intact and tell users when masks need manual application.

## Decisions

### Legacy fallback selected on 2026-12-24

The user accepts the earlier PTGui format. Defer JSON until a readable reference exists. Follow RGB4_legacy.pts in the local test data. Write UTF-8 lines with the ptGui project header and #-fileversion 11 (legacy revision), p canvas, m g1 i0, #-imgfile width height quoted path and o lens/pose per image, v variables except anchor, bare v and zero-based c n/N x/y X/Y t0 pairs. Support equirectangular f2 and cylindrical f1. Reject unverified stereographic output. Use TIFF coordinates unchanged. Treat native import as experimental until tested.

### Build a shared panorama description

Extract data before formatting in pppp/pano.py. Leave build_pto and its optional _kontrollpunkte.pto contract intact. Implement a Qt-free pppp/ptgui.py writer. No intermediate PTO parsing, shell calls or Siril dependency in the writer.

| Group | Input and conversion |
| --- | --- |
| Images | Iterate project.panels with export state done. Read marker params.files, first readable _stretch.tif then first readable TIFF. Keep stable panel ID → final ordinal → native reference. Reject duplicate IDs. Use actual TIFF width/height and orientation. Resolve relative to project.pano_dir(), absolute on different drives. Reject quotes and line breaks. |
| Sky | Use marker params.src, skip dummy solves. Call wcs_pose, frame_from over solved directions, then ypr in that frame. Use horizontal degrees and rectilinear undistorted optics with zero shifts. Verify FITS/TIFF dimensions and orientation before using the solve. Reject incompatible geometry. |
| Foreground | Resolve position_of after all poses exist. Copy rotation only. Get LensModel from store and use hugin_params as the source model, with offsets (shift_x, −shift_y_fits) in TIFF axes. Calibrate native signs, radial normalization and units against the reference before conversion. Separate lens groups per image to prevent accidental linking. Reject unverified fisheye models. |
| Missing inputs | For missing sky solve use neutral rotation, 60° rectilinear and zero corrections, exclude from matching. Missing foreground reference gives neutral rotation, absent profile gives the same default optics. Report each fallback. |
| Panorama | Reuse build_pto panorama width, height and horizontal coverage calculation and settings.pano_projection. Map equirect, cylinder and stereographic only where supported above. For rectilinear input focal length in pixels is width / (2 tan(HFOV / 2)) with radians inside tan. Conversion to mm requires known sensor width. Never assume full frame. |
| Points | Extract the match loop from pppp/wcs2pto.py using the same parameters as add_control_points. Bind (i,j,xa,ya,xb,yb) to panel IDs before filtering. The loop already applies H−1−y independently for flipped images. Convert only from those TIFF coordinates to the verified native convention. Keep finite subpixel pairs on distinct included sky images within 0 ≤ x < width and 0 ≤ y < height. Report discarded counts. |
| Defaults | Preserve verified neutral photometric settings, anchor first placed sky image or first image, leave automatic alignment disabled and avoid preset absolute output paths. |

### Publish and verify

Use a native PySide6 action beside the current Hugin control in pppp/app_pppp.py, with aaaa_common/i18n.py translations. Keep the upper-right language selector. Confirm overwrite on the GUI thread. Run matching and writing in a worker. Serialize validated finite legacy values into a temporary sibling, close, check the written content, then atomically replace the approved destination. Guard against a new target appearing during generation. Clean up only the temporary file.

Test native open → save as another name → reopen without alignment. Require exact image order, dimensions, projection, pair identities and counts, angular error ≤ 0.01° modulo wrap, point error ≤ 0.1 pixel per axis and lens reprojection drift ≤ 0.5 pixel at center and near corners. Compare against input values before and after resave. Swap stretched TIFFs for same-geometry linear versions and repeat. Record build and outcomes, including failures.

## Risks / Trade-offs

Legacy import has not been confirmed. Syntax validation alone cannot detect ignored fields. If native validation fails, retain Hugin and withhold any compatibility claim for this experimental fallback. The independent action can be removed without migrating project data.

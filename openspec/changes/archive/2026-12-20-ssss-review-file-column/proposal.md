## Why

The SSSS review list shows only the running frame number ("Bild 1286"), while the log, the plate-solve messages and the camera use the RAW file name (`DSC_1285.NEF`). The user cannot tell which RAW file a listed trail belongs to.

## What Changes

- The review list gets a column "Datei" (file name of the source frame, e.g. `DSC_1285.NEF`) right after "Bild".
- The caption on the cutout preview shows the file name next to the frame number.

## Capabilities

### New Capabilities
- `meteor-review-file`: the review shows the source file name of every trail.

### Modified Capabilities
<!-- none -->

## Impact

- `ssss/app_ssss.py` (Treeview columns, `_values`, cutout caption), `aaaa_common/i18n.py` ("Datei").
- No data format change: `Trail.file` is already stored in the project and the CSV.

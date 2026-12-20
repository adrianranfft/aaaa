## Context

`-disto` supports SIP distortion on a TAN projection, which cannot describe a 180° field.

## Goals / Non-Goals

**Goals:** usable fisheye panels end-to-end.

**Non-Goals:** rectilinear wide angle improvements (covered in `real-data-verification`).

## Decisions

- **Reproject in Python before stacking** (shares code with the undistortion fallback).
- **Own model fitted from multi-image calibration** rather than importing external lens databases.

## Risks / Trade-offs

- Reprojection adds an interpolation step and processing time.
- Interaction with registration, solving and Hugin needs checking.

## Context

EXIF focal length is wrong for manual lenses; originals must stay unchanged. Several tools need the same lens data for the same folder.

## Goals / Non-Goals

**Goals:** one small JSON file per image folder, shared code in `aaaa_common`, user values always win over measured ones, SSSS reads and writes it.

**Non-Goals:** per-file sections (lens change within a folder), PPPP integration, distortion coefficients.

## Decisions

- **Location: the image folder, file name `aaaa_lens.json`.** Lens data belongs to the images, not to one project; every SSSS project or PPPP run over the folder sees it. Alternative: inside `ssss_project.json` – rejected, other tools and other projects would not see it.
- **Two layers: top-level user values, `measured` section.** Automatic solving only writes `measured`; the user can always correct by hand. Effective values: user > measured > header/EXIF.
- **Scale stored at full resolution in the image centre (″/px).** That is what plate solving measures and what a fisheye has in the centre; it avoids the question "nominal or effective focal length".
- **Atomic write** (tmp file + `os.replace`), JSON with indent for hand editing. Read errors give empty values.
- **UI**: two fields in the meteor master row of SSSS; loaded on input-folder change (variable trace), written at run start only if they differ from the file.

## Risks / Trade-offs

- [Folder is read-only or on a card] → write errors are logged, the run continues with the values in memory.
- [Lens changed during a night in one folder] → not covered; the user can split folders. Possible later extension.

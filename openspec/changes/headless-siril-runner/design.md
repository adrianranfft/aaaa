## Context

`SirilRunner.run(args)` calls `self.siril.cmd(*args)`; `set_bgsamples` and `header` use sirilpy calls. `PanelPipeline` only uses the runner, so a second runner is enough. `siril-cli.exe` is installed at `C:\Program Files\Siril\bin`.

## Goals / Non-Goals

**Goals:**
- Run steps 100–500 on a copy of real test data without a GUI.
- Keep the core free of Siril imports; the new runner is optional and only starts a process when used.
- Originals in `tests/testdata/` are never modified.

**Non-Goals:**
- No replacement of the sirilpy path in the GUI.
- No claim of verified results; this only makes verification possible.
- No steps 600+ (background, color) in the first iteration; `set_bgsamples` raises a clear "not supported" error.

## Decisions

- **Persistent process over one process per command.** Siril keeps the working directory, loaded sequence and loaded image between commands, which the pipeline relies on (`cd`, `register` → `seqapplyreg`). Command transport: `siril-cli -p` (pipe mode) with the command pipe; the first task is a spike to confirm the exact mechanism on Windows. *Alternative:* one `siril-cli -s script.ssf` per step with the commands batched — fallback if the pipe mode is unusable; loses per-command logging and the header read.
- **Completion detection** by a sentinel: after each command the runner sends a `log <token>`-style marker (or reads the status line Siril emits) and waits for it; a non-zero/"error" log line raises `RuntimeError` with the command text. Per-command timeout (default generous, configurable) so a hung Siril cannot block forever.
- **`header()`** is implemented by saving/reading the FITS header from the current file with astropy instead of sirilpy.
- **Cancel** (`runner.cancel`) is checked between commands, as in `SirilRunner`.
- **Scratch copy:** harness copies only the panel's lights (and calibration frames if present) with `shutil.copy2`; never moves or symlinks originals. Panels 1 (22 NEFs, 579 MB) is the first target.
- **Siril not found:** `CliRunner` raises a clear error; tests using it are marked `realdata` and skipped by default.

## Risks / Trade-offs

- [Pipe mode behaves differently on Windows] → spike first; fallback to batched scripts.
- [No calibration frames and no lens profile for Panel 1] → harness runs convert/register-capable steps with what exists; missing prerequisites are reported, not faked.
- [Large disk use] → harness prints estimated size first and works in the scratch dir only.

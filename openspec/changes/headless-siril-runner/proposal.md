## Why

PPPP's pipeline (steps 100–500) has never run against real Siril: `PanelPipeline` only talks to a live Siril through sirilpy, otherwise only the `DryRunner` exists. Without a way to run the pipeline unattended, the open real-data tasks in `real-data-verification` (formerly `real-data-verification`; including the former `wfpppp-stacking` 2.1/2.2) cannot be worked on, and the test data in `tests/testdata/` cannot be used.

## What Changes

- New `CliRunner` (subclass of `SirilRunner`) that executes the same command lists through `siril-cli` as one persistent process, without GUI or sirilpy connection.
- Dev harness script `tests/realrun.py`: copies a test-data panel into a scratch folder, builds a `Project`, runs steps 100–500 with `CliRunner`, writes the command history and a result report.
- Opt-in pytest marker (`realdata`) so the real run is never part of the normal test run.
- Findings are recorded in `real-data-verification` tasks; nothing is claimed as verified before it ran.

## Capabilities

### New Capabilities
- `siril-headless-runner`: running Siril commands for the pipeline through `siril-cli`, and the real-data test harness built on it.

### Modified Capabilities

## Impact

- Code: `aaaa_common/siril_adapter.py` (new class only, no change to `SirilRunner`/`DryRunner`/`PanelPipeline`), new `tests/realrun.py`.
- External: Siril ≥ 1.4 (`siril-cli.exe`); disk space in the scratch folder.
- The GUI keeps using sirilpy; behavior of the tools does not change.

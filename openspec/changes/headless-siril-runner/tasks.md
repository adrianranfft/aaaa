## 1. Spike

- [ ] 1.1 Find out how `siril-cli` accepts commands persistently on Windows (`-p` pipe mode vs. stdin) and how completion/errors appear; record the result in `design.md`

## 2. CliRunner

- [ ] 2.1 Implement `CliRunner` in `aaaa_common/siril_adapter.py` (start, `run`, sentinel wait, timeout, error detection, cancel, close)
- [ ] 2.2 Implement `header()` via astropy; `set_bgsamples` raises "not supported headless"
- [ ] 2.3 Unit test with a fake `siril-cli` stand-in (no real Siril) for state, error and missing-binary scenarios

## 3. Harness

- [ ] 3.1 `tests/realrun.py`: scratch copy of a panel, project setup, steps 100–500, history and report files
- [ ] 3.2 `realdata` pytest marker, skipped by default; run the normal suite and confirm unchanged

## 4. First real run

- [ ] 4.1 Run RGB - Panel 1 as far as prerequisites allow; record outcomes (including failures) in `real-data-verification/tasks.md`
- [ ] 4.2 Confirm the input folder is unchanged

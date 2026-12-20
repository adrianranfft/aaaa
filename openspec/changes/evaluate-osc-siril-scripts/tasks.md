## 1. Comparison

- [x] 1.1 Extract the exact commands PPPP generates (`siril_cmds`) for convert/calibrate/register/stack/solve (checked for the setting flags; see `design.md`)
- [x] 1.2 Complete and verify the comparison table in `design.md` (settings table added; step table still reflects the scripts' comments)
- [x] 1.3 Clarify with the user how the Lights Solver gets its WCS file (decision #2: stored profile, blind solve as fallback)

## 2. Settings review

- [x] 2.1 `platesolve -nocrop`: already the PPPP default, no action
- [x] 2.2 `mirrorx -bottomup`: deferred to the first real run (task in `real-data-verification`)
- [x] 2.3 `-rgb_equal`: already the PPPP default, no action
- [x] 2.4 SIP order 3 vs 2 for the stack solve: deferred to the first real run (task in `real-data-verification`)

## 3. Decision and implementation

- [x] 3.1 Decide per script: keep both as independent Siril scripts (decision #3)
- [x] 3.2 Move both `.ssf` scripts to `scripts/`
- [ ] 3.3 Change the Lights Solver script: profile path variable, `register -disto=file`, blind solve as fallback; test in Siril
- [ ] 3.4 Add `scripts/README.md` describing both scripts and the variables to set

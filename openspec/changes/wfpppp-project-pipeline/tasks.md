## 1. Project file and versioning (implemented in 0.2.0 per spec, unverified with real projects)

- [x] 1.1 `project.json` with `schema_version`, `created_with`, `saved_with`, step markers
- [x] 1.2 Migration with `.bak`, folder rename, refusal of newer projects
- [x] 1.3 `step_dirs` per panel
- [x] 1.4 Migration v1 → v2 (German → English folders)
- [ ] 1.5 Migrate projects created with early 0.2.0 (pre-rename)

## 2. Step control

- [x] 2.1 Step IDs and 100-spaced folders; omitted steps for foreground/narrowband
- [x] 2.2 Status column per step and range selection in run bar
- [x] 2.3 Context menu "Nur / Ab … neu / Bis"
- [x] 2.4 Cascading discard and prerequisite recomputation preview
- [x] 2.5 Sky-before-foreground scheduling

## 3. Tests

- [x] 3.1 Unit tests in `tests/test_project.py`
- [ ] 3.2 Add test for early-0.2.0 migration once implemented

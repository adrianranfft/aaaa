## ADDED Requirements
### Requirement: Stack output paths
Light and master stack commands SHALL quote the entire -out option when the output path contains spaces.
#### Scenario: Project name contains a space
- **WHEN** a stack targets a project named 2026-12 Geminids
- **THEN** Siril receives one output argument including the complete path

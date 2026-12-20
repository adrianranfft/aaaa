# decision-tracking Specification

## Purpose
TBD - created by archiving change resolve-open-questions. Update Purpose after archive.
## Requirements
### Requirement: Single decision table
All open questions of the project SHALL be listed in the design of this change with: number, question, options, a recommendation, the owning change, and what is blocked until it is decided.

#### Scenario: New open question
- **WHEN** a change introduces an open question
- **THEN** it is added to the table with its owning change

### Requirement: Decision recorded where it takes effect
When the user decides, the outcome SHALL be written into the owning change (design decision, spec requirement or task) and the question SHALL be removed from that change's `Open Questions` section. Guidelines that apply to the whole project SHALL also go into `.claude/rules/` and be listed in `CLAUDE.md`.

#### Scenario: Naming decision
- **WHEN** the lens tool name is decided
- **THEN** `tool-naming.md`, README, the requirements document and the launcher name are updated and the question is closed

### Requirement: Decisions belong to the user
Recommendations in the table SHALL be marked as proposals. A question MUST NOT be treated as decided until the user has said so.

#### Scenario: Unanswered question
- **WHEN** the user has not answered a question
- **THEN** it stays open and any dependent task stays blocked or uses a documented interim solution

### Requirement: Interim solutions are visible
Where work continues with an interim solution (e.g. files in `archive/`), the table SHALL name the interim solution and what replaces it after the decision.

#### Scenario: Archive folder
- **WHEN** the fate of the files in `archive/` is decided
- **THEN** they are moved to their final place or deleted and `archive/` is removed if empty


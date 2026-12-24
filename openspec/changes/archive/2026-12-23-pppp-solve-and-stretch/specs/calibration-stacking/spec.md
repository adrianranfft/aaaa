## ADDED Requirements
### Requirement: Bounded stack solve retries
After an unsuccessful full-frame local solve, PPPP SHALL try two shrinking centred squares followed by four offset squares, stopping at first valid celestial solution. It SHALL preserve the full pixel array and transfer the WCS including SIP by correcting CRPIX for the crop origin. It SHALL record attempts and leave originals untouched.

#### Scenario: Centre fails
- **WHEN** only a shifted crop solves
- **THEN** the solution maps crop and corresponding full-frame points to the same sky coordinates

#### Scenario: Abort or exhaustion
- **WHEN** the user cancels or all candidates fail
- **THEN** the solve is not marked successful and cancellation stops further attempts

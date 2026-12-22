## ADDED Requirements

### Requirement: Setup tolerance measured per run
The solve plan SHALL measure its setup tolerance from the solves of the run before it compares setups. It SHALL compute the pose difference (centre and roll, after the sidereal shift) between consecutive solved frames in time order: the anchors in mode "Prüfbilder", all solved frames in mode "Alle Bilder einzeln". Pairs that differ by more than 1.5° at the centre or 3° in roll are camera moves, not scatter, and SHALL be left out of the measurement. The centre tolerance SHALL be `min(0.6°, max(0.05°, centre factor × median centre difference))`, the roll tolerance `min(1.0°, max(0.25°, roll factor × median roll difference))`. The factors SHALL be fixed values chosen in this change. With fewer than 4 remaining pairs the fixed minimum values SHALL be used. The log SHALL name how many pairs were left out as camera moves. This tolerance replaces the fixed 0.05° / 0.25° of the change `ssss-solve-all-frames` everywhere setups are compared: anchors, binary search, setup assignment and the local mean pose.

#### Scenario: Noisy fisheye solves
- **WHEN** consecutive solves of one setup differ by a median of 0.10° at the centre and 0.18° in roll
- **THEN** the tolerance is the factor times these medians, and frames whose solves differ by 0.3° stay in one setup

#### Scenario: Real setup change still found
- **WHEN** the camera is moved by 5° in pointing and 19° in roll between two frames
- **THEN** the plan finds a new setup at that frame

#### Scenario: Precise solves keep the old tolerance
- **WHEN** consecutive solves differ by a median of 0.005° at the centre
- **THEN** the centre tolerance is 0.05°

#### Scenario: Few pairs with real moves among them
- **WHEN** a night has 6 anchor pairs, two of them real moves of 24° and 10°
- **THEN** those two are left out, the tolerance stays at most 0.6° / 1.0°, and the log says "2 Kamerabewegung(en) nicht mitgezählt"

#### Scenario: Too few solves
- **WHEN** only 3 frames are solved
- **THEN** the fixed tolerance 0.05° / 0.25° is used

### Requirement: Setup log
The plan SHALL log the measured tolerance in degrees and in pixels at the centre (from the plate scale of the solutions), the number of setups, and for every setup boundary the last frame before and the first frame after it with their times.

#### Scenario: Two setups
- **WHEN** a night has one camera move at 00:33
- **THEN** the log has one line with the tolerance, "2 Aufstellung(en)" and one boundary line naming the frames and times around 00:33

### Requirement: Offline re-plan
`python -m ssss.solve_plan replan <input>` SHALL recompute the plan of a project from the stored solutions only, without Siril. Frames without a stored solution count as unsolvable. It SHALL print the tolerance, the setups with their boundaries, the counts of solved, derived and unsolved frames, and the confirmed meteors (`extra["confirmed"]`) whose frame gets no WCS. It SHALL write nothing.

#### Scenario: Re-plan of a solved night
- **WHEN** replan runs on a project whose frames were solved by an earlier master run
- **THEN** it prints the setups and the meteors without WCS, and the project folder, `wcs.json` and `frames.json` are unchanged

### Requirement: Tolerance tuned and recorded
The factors SHALL be chosen with `replan` on 2026-12-14 Z 7II (`130NZ7_2`). The target is 2 setups with the boundary at `DSC_4339`, and no confirmed meteor without WCS. The design SHALL record the factors, the resulting tolerance, setups and frames without WCS of that night, and the result of a new registered master run (radiant check of the confirmed meteors), if the user runs one.

#### Scenario: Values recorded
- **WHEN** the factors are fixed
- **THEN** the design holds the tolerance, the number of setups, the boundary frames and the number of confirmed meteors without WCS for 2026-12-14 Z 7II

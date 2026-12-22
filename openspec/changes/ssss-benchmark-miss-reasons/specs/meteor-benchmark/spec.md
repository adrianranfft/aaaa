## ADDED Requirements

### Requirement: Reasons for missed picks without trails
`score` SHALL give a reason for every missed pick that has no trail in the run, taken from the run's near-miss file: the near misses of that frame with rule, measured value and limit (e.g. "zu kurz 21 px < 25"), or "kein knapper Fall – unter der Schwelle oder maskiert" when the frame has none. The report SHALL add a count of missed picks per reason; a frame with near misses of several rules SHALL count once for each rule it shows. When the run has no near-miss file, the report SHALL say so instead of giving reasons. The doubt sheet of missed picks SHALL show the near-miss cutouts with their reason for frames without a preview. Reasons SHALL NOT change the figures of the report (hit rate, precision, counts) nor the reference.

#### Scenario: Near miss as reason
- **WHEN** the picked frame DSC_3412.NEF has no trail and one near miss with rule "length", value 21 and limit 25
- **THEN** the report lists DSC_3412.NEF with "zu kurz 21 px < 25"

#### Scenario: Nothing came close
- **WHEN** a picked frame has no trail and no near miss
- **THEN** the report lists it with "kein knapper Fall – unter der Schwelle oder maskiert"

#### Scenario: Older run
- **WHEN** the run has no `ssss_near_misses.json`
- **THEN** the report states that the run has no near-miss data and the other figures are unchanged

#### Scenario: Missed pick with other classes
- **WHEN** a picked frame has a trail of class "satellit" and none of class "meteor"
- **THEN** the report lists the class found as before and gives no near-miss reason

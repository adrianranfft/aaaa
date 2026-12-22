## ADDED Requirements

### Requirement: Optional facet plate solve for unsolved frames
SSSS SHALL offer, as a project option that is off by default, a facet solve for frames whose centre-crop plate solve failed. SSSS SHALL then:
- reproject rectilinear facets of the frame, 30° wide (3:2), at the frame's central pixel scale without binning, from a grid that covers the valid field, centre first;
- solve them through `siril_adapter` until 3 solved facets lie pairwise at least 40° apart, or until all have been tried;
- fit one camera rotation to the star rays of all solved facets together;
- build the full-frame WCS from the lens model and that rotation.

A solved facet whose own pose differs from the combined pose by more than the setup tolerance SHALL be dropped as a false solve. Without a DDDD profile, the frame SHALL count as solved only with at least 2 solved facets at least 40° apart; with a profile, 1 is enough.

The cache entry SHALL record the method (`facet`) and the facet used. Frames that the centre crop solves SHALL be untouched.

#### Scenario: Option off
- **WHEN** the option is off
- **THEN** the solver and the plan behave exactly as before

#### Scenario: Centre crop fails, facet solves
- **WHEN** the centre-crop solve of a frame fails and a facet of it solves
- **THEN** the frame is stored as solved with method `facet`, and the solve plan uses it like any other solved frame

#### Scenario: Facet solution checked
- **WHEN** a frame is solved both by its centre crop and by a facet (test data)
- **THEN** both full-frame WCS agree within the measured setup tolerance

#### Scenario: Foreground blocks some facets
- **WHEN** facets on the lower edge contain only foreground and fail, and facets in the sky solve
- **THEN** the frame is solved from the sky facets, and the log names solved and failed facets

#### Scenario: One false facet solve
- **WHEN** one of the solved facets disagrees with the others by more than the setup tolerance
- **THEN** it is dropped, the frame is solved from the rest, and the log names the dropped facet

#### Scenario: Only one facet without a profile
- **WHEN** no DDDD profile exists and only one facet solves
- **THEN** the frame stays unsolved

#### Scenario: Still unsolvable
- **WHEN** no facet of a frame solves either
- **THEN** the frame stays unsolved, and the log names how many facets were tried

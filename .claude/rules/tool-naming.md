# Tool naming: always four identical letters

Every tool in this project gets a name made of **exactly four identical letters**, and the name is an acronym of **four words** that start with that letter.

| Tool | Name | Meaning |
|---|---|---|
| Stacking / panel pipeline (formerly WFPPPP) | **PPPP** | **P**ano **P**anel **P**re-**P**rocessor |
| Meteor detection | **SSSS** | **S**hooting **S**tar **S**treak **S**canner |
| Star tool (formerly StarBeautifier) | **TTTT** | **T**weak **T**he **T**iny **T**winklers |
| Lens profiles (formerly LensProfiles) | **DDDD** | **D**istortion **D**ossier & **D**ata **D**epot |
| Control points for Hugin (formerly wcs2pto) – planned, change `review-wcs2pto-and-split` | **MMMM** | **M**osaic **M**atch **M**arker **M**aker |
| Wide-field stacking with reference-frame solve – change `wwww-widefield-stacking` | **WWWW** | **W**idefield **W**CS **W**orkflow **W**izard |
| Rectilinear facets from fisheye images – change `ffff-fisheye-facets` | **FFFF** | **F**isheye **F**acet **F**lattening **F**acility |
| Start window for all tools – planned, change `aaaa-hub-launcher` | **AAAA** | **A**drian's **A**wesome **A**stro **A**pps |

## Rules

- Each letter is used by **at most one tool**. Never create two tools with the same name or the same letter.
- Check this table before proposing or creating any new tool, launcher, folder or UI title.
- **Launcher file name = four letters + four words**, joined by underscores: `PPPP_Pano_Panel_Pre_Processor.py`, `SSSS_Shooting_Star_Streak_Scanner.py`, `TTTT_Tweak_The_Tiny_Twinklers.py`. Siril lists scripts by file name, so this is the text shown in its script menu. Launchers live only in the project root.
- Window titles show the four letters and the meaning (e.g. "PPPP – Pano Panel Pre-Processor"). Tool folders and modules use the lowercase name (`pppp/`, `ssss/`, `app_pppp.py`).
- When proposing a name, give 2–4 candidates with their four-word expansions and let the user decide.
- A rename or a new tool is a structural change and must go through OpenSpec first (see `CLAUDE.md`).
- The rule applies to **Python tools** (own code and UI). Siril `.ssf` scripts in `scripts/` are exempt and keep descriptive file names.
- Update the table above whenever a name is decided or changes.

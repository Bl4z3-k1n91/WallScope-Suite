# WallScope Suite

WallScope Suite is a local Python workbench for reviewing wall-thickness measurements and inspection records from tanks, piping, and pressure vessels. It turns thickness grids, survey workbooks, and flaw measurements into plots, traceable calculation results, and downloadable CSV reports. It also exports Abaqus input files for selected finite-element workflows.

[Run WallScope](#run-wallscope) · [Try a calculation](#try-a-calculation) · [Abaqus workflows](#abaqus-workflows) · [Find the code](#how-the-code-fits-together) · [Verification](#verification) · [Contribute](#contributing-a-workflow)

## What you can run today

| Workbench | What it does | Starting point |
| --- | --- | --- |
| Thickness &amp; corrosion | Maps readings and loss relative to nominal thickness, traces minima and profiles to grid locations, and exports the full grid | [Grid walkthrough](#find-the-thinnest-point-on-a-grid) |
| Tank shell | Pairs surveys by location and applies API 653 whole-course product-load thickness, remaining-life calculations, and conditional inspection intervals | [Synthetic matched-equipment workbook](fixtures/synthetic-matched-tank.xlsx) |
| Corrosion · ASME B31G | Imports printed Level 0 tables, runs Original and Modified Level 1, groups interacting inline-inspection (ILI) flaws, and extracts profiles from thickness grids | [B31G walkthrough](#assess-pipeline-metal-loss-asme-b31g) · [Fixture guide](fixtures/b31g/README.md) |
| Local metal loss · API 579 | Covers Part 5 Level 1/2 for supported local thin areas, wide-flaw checks, and a pressure range from fixed section loads and verified section properties | [Part 5 walkthrough](#assess-a-local-thin-area-with-api-579-part-5) |
| Pitting · API 579 | Covers Part 6 single-surface screening, localized pitting in vessels and straight pipe, longitudinal stress checks, and layered strength for non-overlapping pits on both faces | [Part 6 walkthrough](#assess-measured-pitting-with-api-579-part-6) |
| Out-of-roundness and opposing-pit meshes | Exports a pressurized S4R shell deck or a C3D8 solid mesh for import into Abaqus | [Abaqus workflows](#abaqus-workflows) |

The app also has ten engineering input-review workflows for preliminary inspection checks. Use the [coverage table](COVERAGE.md) to distinguish the supported calculations from the planned assessments. The [active checklist](CHECKLIST.md) tracks implementation and engineering verification. Keep supplied design records, inspection inputs, and output reports together when comparing a result to a worked example or reviewing an equipment decision.

## Run WallScope

Use Python **3.11–3.13**. Clone your fork or extract the downloaded ZIP, then run commands from the directory containing `app.py`. The calculation module and its numerical regressions use the Python standard library. The interactive workbench uses Gradio and Matplotlib. A separate Abaqus installation is needed to run the exported finite-element models.

**Windows.** Double-click [Start-WallScope.cmd](Start-WallScope.cmd). On first launch it creates a project-local `.venv` and installs Gradio and Matplotlib. Keep the launcher open while using the app. If the browser does not open automatically, visit [the local workbench](http://127.0.0.1:7860). Press Ctrl+C in the terminal to stop it.

**Manual setup.** These commands use the virtual environment's own interpreter, so activation is optional. On Windows, use PowerShell and select an installed, supported Python version.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

On macOS or Linux, use a supported `python3` interpreter.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

The initial dependency download needs internet access. Computation runs on your CPU. The application binds to loopback at port 7860 with Gradio sharing and analytics disabled. Uploaded files and exported CSVs can remain in local temporary storage. Save any exports you want to keep and handle temporary copies according to your inspection-data policy.

## Try a calculation

### Find the thinnest point on a grid

Open **Thickness & corrosion**. Paste the following into **Headerless grid**, select **mm**, set nominal thickness to **12**, and click **Analyze grid**.

```csv
12,,10
8,0,9
```

The minimum is **0 mm at row 2, column 2**. Five of six cells contain readings and their mean is **7.8 mm**. The blank cell is missing, while the zero counts as a measurement. With 12 mm nominal thickness, the maximum loss relative to nominal is **100%**. The CSV includes one row per grid cell, its physical coordinates, the reading, and its loss relative to nominal.

Grid rows run circumferentially and columns run axially. Enter thickness, nominal thickness, and grid spacing in the selected unit. The unit selector labels your inputs, so convert mixed-unit data before importing. The profile selector and exported rows and columns start at 1. The heatmap axes and physical distance along the profile start at 0.

### Review measured pits

Open **Pitting** and click **Calculate** with the built-in example, or paste this table.

```csv
pit,x_mm,y_mm,diameter_mm,depth_mm,wall_mm
P1,0,0,6,2,12
P2,15,5,4,3,12
```

The plot locates each pit by its X and Y coordinates. The estimated ligament (reference wall thickness minus measured depth) is **10 mm for P1** and **9 mm for P2**. The full CSV preserves each pit identifier alongside its measurements and calculated ligament.

### Compare tank-shell surveys

Open **Tank shell**, select your **Template API 650 - 653 Tank Shell Evaluation** workbook, and click **Compare surveys**. Supply your own workbook. The importer expects the template's **Remaining Life** sheet, two labeled inspection years, and eight compass readings for each of three shell courses. It reads saved cell values without editing the workbook or recalculating its formulas.

- **Course summary** gives the minimum and its compass position for each course with a latest reading. It shows the saved workbook minimum alongside the calculated value. The difference is calculated minimum minus saved minimum.
- **Location history** pairs readings by course and compass position. The change rate is `(earlier thickness − latest thickness) / (latest year − earlier year)` in mm/year. A positive rate means measured loss. A negative rate means the later reading was thicker and should be interpreted in light of measurement variability.
- **Earlier zeros** can be left unresolved, treated as missing, or explicitly used as numeric readings. Use the default **Leave zero interpretation unresolved** when their meaning is unknown. The history retains the raw zero and leaves the rate blank for that pair.

To try the full path without your own file, select [fixtures/synthetic-matched-tank.xlsx](fixtures/synthetic-matched-tank.xlsx) (with a WallScope Design sheet) or [fixtures/synthetic-template-tank.xlsx](fixtures/synthetic-template-tank.xlsx) (with a design sheet in the original template layout). Both contain invented data with known expected results, and [make_synthetic_tank.py](fixtures/make_synthetic_tank.py) rebuilds them.

**Design thickness, remaining life, and intervals.** Supply the design through one of three routes. The **WallScope Design** sheet uses key/value rows `equipment_id`, `diameter_m`, `specific_gravity`, and `max_liquid_level_mm`, followed by a course table. The original template uses `API 653 - tmin 4.3.3.1 (a)`. You can also enter the design in the tab. Number 1 to 20 courses from the bottom and supply height, yield strength, tensile strength, joint efficiency, and corrosion allowance. A blank liquid level uses the sum of the modeled course heights, and the export records this assumption.

- **Design thickness** applies `t_min = 4.9 D (H − 0.3) G / (S E)` (mm, with D and H in m and S in MPa) to each course. S is the lesser of 0.80Y and 0.429T for the first two courses and the lesser of 0.88Y and 0.472T above them. The method caps tensile strength at 550 MPa and applies to welded shells up to 60.96 m nominal diameter. No course is taken below 2.5 mm, and a course at or above the liquid level is reported as dry.
- **Remaining life and intervals** combine the survey with the design. For each location, remaining corrosion allowance is `latest − t_min`, time to t_min is RCA divided by the measured loss rate, the external visual scenario is the lesser of 5 years and RCA/(4N), and the UT scenario is the lesser of 15 years and RCA/(2N). Where no positive rate is established, the 5-year unknown-rate scenario is shown. Readings at or below t_min are flagged for engineering evaluation instead.
- **Template checks.** When the original template's design sheet is used, WallScope exports the template's own formula t_min (B58, E58, B71) beside its own value. It also flags template values that disagree with each other, such as a tank height that differs from the sum of course heights, or calculation-block strengths that differ from the design table. In each case WallScope uses the design table, and the warnings appear in the status, the design export, and the governing assessment.
- **Equipment gate.** The survey's equipment ID is read from a label such as *Equipment ID* or *Tank No.* on the Remaining Life sheet, or entered when the workbook has none. When the design and survey IDs differ or either is missing, the combined table and its CSV are withheld, and the design and survey results are still shown separately. A reviewer who has established from asset records that both describe the same equipment can enter the evidence reference under **Same-equipment confirmation**. The results are then combined, and the gate text and the evidence are carried into each exported location row.
- **Edition basis.** Every tank export carries an `edition_basis` column. It reads *Partly confirmed*: the current edition is API 653 5th Ed. (November 2014) with Addenda 1–4 and Errata 1–2. The whole-course equation, Table 4.1 product-stress factors, 0.1 in minimum, 200 ft limit and the 6.3.2.1 and 6.3.3.2 interval rules match the published 2003 text. The 5th edition's SI Table 4.1 and its tensile cap have not been checked against a licensed copy. See [STANDARDS.md](STANDARDS.md).

- **Governing assessment** uses the shortest projected life among the matched locations when the user confirms the design, fill level, survey coverage, and paired rates, and all locations have current readings and positive paired loss rates. A reading at or below its threshold takes precedence and leaves intervals blank. Missing readings, unavailable rates, or mismatched equipment withhold the governing interval. The export includes the governing location, calculation basis, and latest survey year. Intervals are durations between inspections of the same type. Calendar scheduling requires the last inspection date for each type.

The original template is matched on equipment number and equipment name. Its survey names Thickener No. 1 and its design sheet names Thickener No. 2. WallScope displays both and withholds combined results unless the same-equipment evidence is recorded. Review findings for that workbook are in [reviews/supplied-workbook-4241TK1070.md](reviews/supplied-workbook-4241TK1070.md). Use the asset register and design record to verify the correct identity and maximum liquid level. Then upload a corrected workbook or enter the verified design for the survey equipment using **Entered below**. The method covers whole-course product loading. Hydrotest, settlement, wind, seismic, and locally thinned areas need separate evaluation.

The independent benchmark reproduces the separately reported minimum thicknesses for courses 1 and 2 of McGuire AFB Tank 2109 to within 0.0001 in using the SI formula. The life and interval checks use the published thickness and duration inputs. Course 3 lists 0.100 in, while its stated head and equation give approximately 0.106 in. The floor is checked separately at the reported course 4 head. [McGuire AFB Tank 2109 inspection, Appendix A](https://govtribe.com/file/government-file/attachment-k-1-fac-2109inspection-report-dot-pdf)

### Assess pipeline metal loss (ASME B31G)

Open **Corrosion · ASME B31G**. **Single flaw** takes D, t, maximum depth d, longitudinal extent L, SMYS (with an optional SMTS cap or user-defined flow stress), operating pressure, and safety factor, plus optional depth and length sizing allowances. It reports, for both methods:

- **Original B31G**: flow stress 1.1 SMYS; `M = √(1 + 0.8z)` for `z = L²/(Dt) ≤ 20`, otherwise the long-flaw form.
- **Modified B31G (0.85dL)**: flow stress SMYS + 69 MPa (10 ksi); the two-part Folias factor around z = 50.
- Failure pressure `P_F = 2 S_F t / D`, safe pressure `P_F / SF`, estimated repair factor `P_o / safe pressure`, and whether the safe pressure reaches the operating pressure.
- The original-method allowable length `1.12 B √(Dt)` is the basis of the Level 0 tables. The calculated route uses the entered diameter. The printed-table lookup is a separate workflow. Depths above 80% of the wall are outside both methods.

With the default 24 in × 0.375 in example (d = 0.15 in, L = 12 in, SMYS 52 ksi), the original method gives P_F = 1,412 psi and the modified method 1,431 psi.

**ILI batch with interaction** takes `defect_id,axial_start,axial_end,circ_start,circ_end,depth` in the unit of D, with circumferential positions as arc lengths from 0 to πD. Anomalies whose axial and circumferential gaps are both within X·t (default 3t, measured across the 0 position too) form one group, assessed with its overall length and deepest depth. The exports list each group and each anomaly's group.

### Use a thickness grid in B31G

Open **Corrosion · ASME B31G → Single flaw → Evaluate from a thickness grid**. Upload or paste a headerless grid, enter the uniform axial station spacing in the selected length unit, and select an inclusive window with 1-based rows and columns. Both ends of the window must have readings at or above nominal wall throughout the selected rows. Missing readings within the window stop the calculation.

The engine takes the lowest thickness at each station across the selected rows. It uses the largest measured depth and the full span between the selected endpoints for Level 1. The profile CSV traces each station to a governing grid row and column. When readings tie, it lists the first selected row. The method evaluates the chosen window as one feature.

The Level 1 regression uses ASME B31G-2023 Table A-4-1. It compares published failure stresses and outcomes for the Original and Modified methods, as well as pressures and estimated repair factors derived from the published stresses. [ASME B31G-2023 contents](https://www.asme.org/getmedia/6587a6cf-437c-4426-8d33-0ff00a5bbdbc/B31G_2023_ToC.pdf)

### Look up printed B31G Level 0 limits

Under **Corrosion · ASME B31G → Printed Level 0 tables**, supply the applicable Section 3 table for the pipe-size range and unit system. Upload or paste a CSV or TSV with `depth` as the first header, followed by the nominal wall thicknesses in ascending order. The first field of each subsequent row is the tabulated depth, also in ascending order. Enter the edition and table ID for the export. WallScope uses the next equal-or-thinner wall and next equal-or-deeper depth. It reports the selected cell, compares the flaw's length with the limit, and flags blank cells and out-of-scope depths. The lookup ships with a small regression excerpt. Use your copy of the standard for the full table. [ASME B31G-2012, Section 3](https://law.resource.org/pub/us/cfr/ibr/inc/asme/asme.b31g.2012.pdf)

### Assess a local thin area with API 579 Part 5

Open **Local metal loss · API 579**. The calculation covers one smooth local thin area in a cylindrical shell under internal pressure. Enter the verified future-corroded inside diameter and base maximum allowable working pressure (MAWP), reference wall thickness, local and remote future corrosion allowances, measured flaw dimensions, weld efficiencies, and distance to the nearest major structural discontinuity. The base MAWP comes from the separate pressure calculation for the component.

- **Level 1** uses the measured minimum thickness and longitudinal extent.
- **Level 2** takes a longitudinal critical thickness profile as `position,thickness` pairs. Use uniformly spaced stations with both ends at or above the reference wall. WallScope evaluates station-centered subsections at half-station increments using linearly interpolated thicknesses. The report includes the governing interval, loss area, remaining strength factor (RSF), and all entered stations.
- **Result** shows the calculated pressure after the longitudinal assessment. After screening, a flaw that satisfies the direct circumferential-width criterion can use that pressure. For a wider flaw in an eligible thin ASME VIII-1 cylindrical vessel, enter the verified vessel allowable stress. WallScope calculates the longitudinal pressure thickness and applies the Part 5 circumferential pressure reduction if the remaining ligament is thinner. The CSV records these intermediate values.
- **Supplemental loads** use the separate **Level 2 combined stress checks**. Supply independently calculated Point A and B stresses at the controlling pressure as `case,type,hoop_stress,longitudinal_a,longitudinal_b,shear,compression_allowable`, using `weight` or `weight+thermal`. Supply the governing compression allowable if either point is in longitudinal compression. The output checks the entered stresses against the limits without rerating the component. [Part 5 supplemental load example, pp. 27–28](https://www.codeware.com/prospects/rayong/API-579-Parts-5-6-and-9.pdf)
- **Level 2 pressure limit from section loads** calculates the pressure-dependent stresses and intersects the permissible pressure ranges across both points and all cases. Enter the pressure cap from the applicable Part 5 check and the material allowable. Use `case,type,axial_force,moment_x,moment_y,torsion,shear_force,compression_allowable` for the load cases. Axial tension is positive. Use signed moments and shear in the verified section coordinate system and consistent units such as mm, N, N·mm and MPa. Use precombined, pressure-independent actions and supply the compression allowable whenever axial compression can occur in the trial range. For loads that vary with pressure, re-evaluate the applicable combinations separately.
- Supply the pressure solver's section properties as `field,value` rows. `net_area` is the remaining section area and `pressure_area` is the bore thrust area. `ix`, `iy`, `x_a`, `y_a`, `x_b`, `y_b` are centroidal inertias and Point A/B coordinates. `force_arm` and `pressure_arm` are signed eccentricities about the x-axis for the axial force and pressure thrust. `torsion_area` is the effective enclosed area used in the torsion equation, and `ligament` is the future local wall. Enter `circumferential_efficiency`, `longitudinal_stress_factor`, and `hoop_per_pressure` from the applicable method. Use verified section properties and independently verify the compression limit and applicable load combinations.

The regression cases are PTB-14-2023 **Example 5.6** for Level 1 and **Example 5.4** for Level 2. The Level 1 result matches the published RSF to its printed precision, while the pressure comparison allows 0.02% for the small numerical difference from the worked example. Level 2 reproduces the governing interval from 5 to 15 inches. [API/ASME example manual listing](https://webstore.ansi.org/standards/asme/ASMEAPI579PTB142023)

### Assess measured pitting with API 579 Part 6

Use **Pitting · API 579** for widespread pitting on one surface of an internally pressurized cylindrical vessel or pipe. Choose the side on which future general corrosion acts relative to the pits. Enter a verified base MAWP and the future-corroded inside diameter. WallScope checks the remaining ligament and individual pit diameter.

- **Level 1** takes the maximum pit depth and diameter and the assessor's selected chart reference. Enter two or more `rwt,rsf` pairs that bracket the calculated remaining wall ratio. WallScope interpolates between the entered values.
- **Level 2** takes hoop and longitudinal membrane stresses and measured couples with the header `couple,spacing,angle_deg,diameter_i,depth_i,diameter_j,depth_j`. Use center-to-center spacing and the angle from the longitudinal stress direction. Each result includes ligament efficiency and remaining strength factor. The summary converts the mean couple RSF to a circumferential pressure limit. The longitudinal capacity must be verified separately.
- **Suggest pairs from measured coordinates** accepts `pit,axial,circumferential,diameter,depth` for an unwrapped inspection patch. Position pits on a continuous circumferential coordinate axis. The tool picks each pit's nearest center, removes duplicate pairs, and fills the editable couples field. Review sampling and pair geometry before calculating.
- **Localized pitting** takes Level 2 couples, the measured axial and circumferential extents, joint efficiencies, and distance to a major discontinuity. It converts the mean couple RSF to an equivalent remaining wall and runs the Part 5 Level 1 internal-pressure check with the component's ligament floor. For wide flaws, supply the verified allowable stress. The eligible straight-pipe route also requires the verified B31.3 `Y` coefficient and assumes no additional mechanical allowance or significant supplemental loading. [API 579 Part 5 and Annex 2C](https://studylib.net/doc/27766616/api-579-1-and-asme-ffs-1--2016-)
- **Level 2 longitudinal stress checks** accepts `case,type,hoop_stress,longitudinal_stress,shear,compression_allowable` and the material allowable stress. Supply independently calculated equivalent-section stresses at the controlling pressure, using `weight` or `weight+thermal` as the case type. Supply a verified compression allowable wherever the longitudinal stress is compressive. The app checks the entered stresses and exports the result for each case.
- **Level 2 longitudinal stress from section loads** accepts `case,type,axial_force,bending_moment,torsion,shear_force,compression_allowable`. Enter the pitting RSF, pitted face, joint efficiency, and the lesser of design pressure and reduced MAWP. WallScope uses the equivalent wall to calculate the annular section properties and checks both extreme fibers. Supply signed section loads, a resultant bending moment, and a verified compression allowable as applicable. Use this route for straight cylindrical sections with widespread single-surface pitting. [Published supplemental load report, pp. 39–42](https://www.codeware.com/prospects/rayong/API-579-Parts-5-6-and-9.pdf)
- **Level 3 two-surface pitting** accepts `couple,layer,thickness,efficiency` or generates that input from screened couples with the extra `surface` column before `couple`. Use `inside` or `outside`, and enter depth relative to the surface basis used to establish the layer geometry. The app calculates the layer bands and efficiencies, each couple's RSF, their mean, and the associated circumferential pressure limit. To check opposing footprints, provide `surface,pit,axial,circumferential,diameter,depth` on a common unwrapped reference patch. Use bounding projected diameters and effective depths. Intersecting footprints are exported for review and withhold automatic layered calculation.
- **Level 3 Abaqus mesh** accepts a full, registered `axial,angle_deg,inside_depth,outside_depth` grid with angles in `[0, 360)`, no angular gap of 90° or more, sound axial ends, and through-wall subdivisions. Depths are measured from the corresponding future-corroded surfaces. A zero is an inspected sound station. Co-located loss on both faces is preserved geometrically. The `.inp` has C3D8 elements and bore, outer and end surfaces for import into Abaqus/CAE. Assign material, boundary conditions, loads and solution controls, and establish mesh convergence before using the model for an overlapping-pit pressure assessment. [Abaqus model import](https://docs.software.vt.edu/abaqusv2026/English/SIMACAECAERefMap/simacae-c-impinputfiles.htm)

The Level 1 regression reproduces PTB-14-2023 Example 6.2, with RSF 0.8300 and a reduced MAWP of 9.3347 MPa. The Level 2 regression checks eight couple factors, their mean RSF of 0.9973, and a longitudinal load case from a published calculation report. Example 6.4 runs from all 15 localized-vessel couples through the equivalent-wall check and reproduces the published RSF and approximately 319.6 psi. Example 6.6 runs all 20 two-surface couples and matches the published per-couple results for 18. For couples 15 and 16, the inspection table gives deeper pits than the layer-efficiency table uses. Using the inspection inputs yields mean RSF 0.88267 and 332.68 psi, compared with reported values of 0.8898 and 335.37 psi. [PTB-14 example manual listing](https://webstore.ansi.org/standards/asme/ASMEAPI579PTB142023) · [Level 2 example report, pp. 36–42](https://www.codeware.com/prospects/rayong/API-579-Parts-5-6-and-9.pdf)

## Abaqus workflows

WallScope generates the input files locally. Abaqus/Standard or Abaqus/CAE handles solver runs and model imports. The [verification suite](#verification) checks the geometry and exported text. Abaqus import and solve verification, mesh convergence, and engineering benchmarks are tracked in the [active checklist](CHECKLIST.md#2-build-the-next-independent-methods).

| Export | File contents | Work in Abaqus |
| --- | --- | --- |
| Out-of-roundness | S4R shell elements, elastic material, a fixed base, internal pressure and static step | Run the data check and analysis. Compare stresses and displacements as the mesh is refined. |
| Opposing pits | C3D8 brick mesh with bore, outer and end surfaces from a registered two-face depth grid | Import as a model, define the engineering material and loading, and benchmark the Level 3 collapse procedure. |

The two regression models contain 24 and 54 nodes respectively. The Abaqus Learning Edition limit is 1,000 structural nodes, which accommodates these small checks. Detailed 3D convergence studies can exceed that limit. [Dassault Systèmes Abaqus Learning Edition](https://www.3ds.com/edu/education/students/solutions/abaqus-le/)

The [round-cylinder benchmark](abaqus-benchmark/README.md) checks the shell export against the closed-form membrane answer for a 500 mm radius, 10 mm wall cylinder under 1 MPa. The 756-node coarse deck ran unchanged in Abaqus Learning Edition 2026 and gave radial growth 0.12457 mm and hoop stress 49.83 MPa, 0.35% below the thin-shell values of 0.125 mm and 50 MPa. The medium and fine decks exceed the Learning Edition node limit. All three also ran in CalculiX 2.21.

### Run the out-of-roundness shell deck

Open **Out-of-roundness → Abaqus shell model**. Paste or upload the same radial survey used by the inspection tab. Use distinct angular stations around the circumference, with every gap below 180°, and enter measured midsurface radii in mm. The exporter preserves measured stations and linearly interpolates the radius between them, including across 0°. It repeats that section through the height.

**Generate Abaqus input deck** downloads an Abaqus/Standard `.inp` with S4R shell elements, an elastic material, and a geometrically nonlinear static step. Model units are mm, N, and MPa. The model has a clamped base and an open top, with pressure on the inner face and no end-cap thrust. It requests displacements, support reactions, stresses, and strains. Check the assumptions against the actual vessel or structure before interpreting the results. [Abaqus shell elements](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEELMRefMap/simaelm-r-shellgeneral.htm)

From the download folder on a machine with a licensed Abaqus installation, run a data check first. Use a different job name for the analysis to keep the data-check files.

```sh
abaqus job=wallscope_check input=wallscope-shell.inp datacheck interactive
abaqus job=wallscope_shell input=wallscope-shell.inp interactive
```

### Import the opposing-pit solid mesh

Open **Pitting · API 579 → Level 3 Abaqus mesh from two-surface depth measurements** and export a mesh with the [registered depth-grid format](#assess-measured-pitting-with-api-579-part-6). In Abaqus/CAE use **File → Import → Model** with the resulting `.inp`. Use `BORE`, `OUTSIDE`, `END_A`, and `END_B` to assign the appropriate conditions. Establish the analysis basis, material model, loads, and mesh convergence before assessing collapse pressure. [Abaqus/CAE import documentation](https://docs.software.vt.edu/abaqusv2026/English/SIMACAECAERefMap/simacae-c-impinputfiles.htm)

## Input formats and limits

| Input | Expected format | Limit |
| --- | --- | --- |
| Thickness grid | Rectangular, headerless CSV or TSV with nonnegative readings and blank cells for missing data | 250,000 cells |
| Engineering review table | CSV or TSV with the tab's displayed column names in the same order. Copy the built-in example to get the header and units. | 20,000 data rows. The preview displays the first 250 and the CSV includes all results. |
| Tank surveys | The template-specific XLSX layout described above | 10 MB workbook, 60 MB expanded |
| ILI anomalies | CSV or TSV with the header shown in the tab | 20,000 anomalies |
| Part 5/6 section load cases | Method-specific CSV or TSV with the column order shown in the tab | 2,000 load cases per run |
| Part 6 mapped pits | Registered coordinates and depths in one common unwrapped reference patch | 2,000 pits for pair suggestions or opposing-footprint screening |
| Part 6 two-surface layers | Screened couples by face, or independently prepared layer rows | 95 couples for layer derivation, or 5,000 supplied layer rows |
| Part 6 Abaqus depth grid | Complete rectangular grid of paired surface depths around the full circumference | 250,000 exported nodes. The Abaqus edition sets the solver limit. |

CSV and TSV uploads use UTF-8 and may include a byte-order mark. Uploaded text files are limited to 5 MB. When both a file and pasted text are present, the file takes precedence.

## How the code fits together

| File | Responsibility |
| --- | --- |
| [engine.py](engine.py) | Standard-library calculation layer. Defines the workflow schemas, validates numeric input, parses tables and workbooks, and returns results. You can import it without installing the UI dependencies. |
| [app.py](app.py) | Builds the Gradio tabs, connects buttons to the calculation layer, renders Matplotlib charts, and writes downloadable CSVs. |
| [verify.py](verify.py) | Runs numerical regressions, boundary checks, and Abaqus export geometry checks. Optional flags also exercise the UI handlers, exported files, and the original 2017/2020 tank workbook. |
| [fixtures/](fixtures) | Two synthetic tank workbooks (WallScope Design sheet and original-template layout) and their generator, published B31G corrosion inputs, and inspection data for PTB-14 pitting Examples 6.4 and 6.6. |
| [reviews/](reviews) | Findings from reviewing supplied workbooks. |
| [abaqus-benchmark/](abaqus-benchmark/README.md) | Round-cylinder Abaqus decks, a result checker, and the Abaqus and CalculiX results. |
| [STANDARDS.md](STANDARDS.md) | Current editions of the standards each engine depends on, and which are held or benchmarked. |
| [CHECKLIST.md](CHECKLIST.md) | Active implementation and verification checklist. `IMPLEMENTATION_CHECKLIST.md` retains the initial tank-shell milestone. |
| [requirements.txt](requirements.txt) and [Start-WallScope.cmd](Start-WallScope.cmd) | Declare the UI dependencies and bootstrap the Windows environment. |
| [COVERAGE.md](COVERAGE.md) | Supplies the scope table rendered in the application's **Assessment coverage** tab. |
| [FRACTA reference archive](fractaproject-archive/README.txt) | Documents the captured public interface used to study workflow scope. WallScope runs independently of the archive. |

### Follow a calculation

For a row-based review, `build()` registers the tab from `WORKFLOWS`. A button calls `workflow_handler()` in `app.py`, which passes the table to `review()` in `engine.py`. The engine validates the header and rows and returns the calculated values. The handler draws the plot and writes the CSV. Workflows with several input tables or more than one report use dedicated handlers.

| Calculation | Start in `engine.py` |
| --- | --- |
| Grid and tank | `grid_analysis()`, `tank_workbook()`, `tank_design()`, `tank_assessment()` |
| B31G | `b31g_flaw()`, `b31g_grid_profile()`, `b31g_printed_lookup()`, `ili_batch()` |
| Local metal loss | `part5_local_thin_area()`, `part5_pressure_from_loads()` |
| Pitting | `part6_widespread()`, `part6_stresses_from_loads()`, `part6_layers_from_couples()`, `part6_layered_rsf()` |
| Solver input | `abaqus_shell_deck()`, `part6_abaqus_pit_mesh()` |

### Engine dependencies

- The **tank** and **B31G** assessments can run independently. The B31G grid route converts a selected window into axial minimum readings before using the single-flaw calculation. A tank assessment joins the survey and design only after the equipment identifiers agree.
- **Localized Part 6 pitting** uses its pit-couple RSF to calculate an equivalent thickness, then passes that thickness to **Part 5** for the local thin-area check. Widespread and layered pitting have their own calculation paths.
- **Part 5 section loads** take a verified pressure cap from the applicable pressure assessment. **Part 6 longitudinal stresses** take a pitting RSF and the lesser of design pressure and reduced MAWP. Both reuse the plane-stress calculation with their own acceptance limits.
- The **Abaqus exporters** take measured geometry and write model files. Solver execution and result review take place in Abaqus. In the roadmap, the planned Part 9 fracture calculation will also support hydrogen-induced cracking and fatigue crack growth.

## Assessment engine roadmap

Each row represents a family of engineering methods. The middle column describes what you can use today. The last column identifies implementation work for a fork. Here, **FEA** means finite-element analysis, **FAD** means failure assessment diagram, and **ILI** means inline inspection.

| Engine family | Available in WallScope | Planned assessment work |
| --- | --- | --- |
| Brittle fracture | Operating temperature margin against a supplied minimum allowable temperature | Level 1–3 assessments, operating envelopes, weld residual stress, and fracture toughness from Master Curve or Charpy data |
| Corrosion and local metal loss | B31G Level 1, printed Level 0 table import, ILI interaction grouping, grid-to-flaw extraction, and Part 5 Level 1/2 with wide-flaw checks and a pressure envelope from fixed section loads | Other geometries, pressure-dependent loading, additional benchmarks, and automated flaw-section properties |
| Pitting | Part 6 chart screening, circumferential assessment and longitudinal stresses from fixed section loads, localized vessel and straight-pipe assessments, non-overlap layer derivation, opposing-footprint screening, and 3D Abaqus mesh export | Overlapping-pit collapse analysis, mesh convergence benchmarks, and image detection |
| Hydrogen-induced cracking | Indication centers and dimensions | API 579 Parts 7 and 9, flaw grouping, FAD evaluation, and batch assessment |
| Out-of-roundness | Radial deviations and an Abaqus/Standard shell input deck, benchmarked in Abaqus for a round cylinder (membrane) and an ovalized cylinder (hoop bending) | Fourier reconstruction, bending near restraints, finer-mesh convergence, and remaining strength |
| Dents and gouges | Dent depth relative to pipe diameter and estimated ligament beneath a gouge | Caliper-profile reconstruction, combined dent–gouge geometry, API 1183 screening and fatigue life, and API 579 Part 12 assessments |
| Bulges and nozzles | Radial survey and nozzle location register | Parametric shell and nozzle geometry, meshing, and Abaqus export |
| Crack-like fracture | Applied stress-intensity and reference-stress ratios using supplied material values | Seven Level 3 Method A crack geometries, Method C J-integral/FAD assessment, and 3D crack-model generation |
| Creep | Exposure fractions using supplied rupture times | Level 1/2 assessments, creep material models, and Level 3 Abaqus Fortran subroutine generation |
| Fire damage | Measured hardness change against a baseline | Hardness-to-strength conversion, allowable stress and pressure, and fire-damaged nozzle reinforcement checks |
| Fatigue | Cumulative usage from supplied applied and allowable cycle counts | Stress–life curves, crack growth, single-flaw and batch ILI evaluation, and Method C screening for pressure, thermal, and mechanical loads |
| Pipeline free span | Reference workflow in the archive only | Static span and buckling checks, modal response, vortex-induced vibration, fatigue damage, and pipe–seabed model generation |
| Tank shell | Original and WallScope design-sheet import, paired surveys, API 653 whole-course product-load thickness, location life and intervals, and governing assessment CSV | Original asset-record reconciliation and separate evaluation of other tank load cases |

Several engines will need the same material properties, unit conversions, flaw geometry, and report generation. A future assessment report should preserve the input record IDs, units, method and edition, intermediate values, governing location, and any reason a result could not be calculated. For FEA workflows, distinguish generating a solver input file from running the solver and verifying its results. Module licensing, if a fork needs it, belongs in the application layer.

### Using the FRACTA reference

The archive captures the public interface of FRACTA Assessment, including its 103 top-level and nested tabs. Use it to answer questions such as *which inputs does this workflow request?* and *which plots does it present?* The server-side calculations, licensed runtime functions, and reports generated on submission remain outside the capture. WallScope's numerical methods need their own implementation, a specified standards edition, and independent benchmark cases.

For a quick lookup, open the [tab inventory](fractaproject-archive/tabs.txt) or [searchable interface text](fractaproject-archive/content.md). To browse the captured interface locally, open the [offline reader](fractaproject-archive/index.html) in a browser. The [interface configuration](fractaproject-archive/interface.json) records field defaults and choices. The [manifest](fractaproject-archive/manifest.json) records retrieved files and unavailable URLs.

## Verification

Run the following from the project root with a supported Python interpreter. The calculation checks use only the standard library and the included fixtures.

```sh
python verify.py
```

A successful run prints `Inspection calculations passed verification.`

| Area | What the suite checks |
| --- | --- |
| Grid and preliminary review | A thickness grid with missing and zero readings, plus representative outputs from all ten review workflows |
| Tank | Hand calculations, published minimum thicknesses for two courses, and synthetic workbook cases for dry courses, missing readings, unresolved zeros, corrosion rates, and equipment mismatch |
| B31G | Appendix A Examples 1–3, selected long-flaw burst cases, sample printed-table cells, ILI grouping, and profile extraction. [Fixture guide](fixtures/b31g/README.md) |
| Part 5 | PTB-14 Examples 5.4 and 5.6, wide-flaw pressure checks, a published stress case, and section-load pressure ranges covering reduced and infeasible cases |
| Part 6 | Published chart, stress and pit-couple cases, the full [localized inspection input](fixtures/ptb14-6-4-couples.csv), and the [two-surface inspection input](fixtures/ptb14-6-6-couples.csv). The two-surface test records the published layer-depth discrepancy separately. |
| Abaqus files | Mesh connectivity and geometry, overlapping-pit ligament, element surface assignments, and expected shell deck keywords |

To exercise the Gradio handlers and verify their downloadable files, install the UI dependencies and run:

```sh
python verify.py --ui
```

If you have the **unchanged original 2017/2020 workbook**, run the optional regression below. It checks the three course minima, 24 location records, and the equipment mismatch gate. You can combine this option with `--ui`. Forks can exercise the matched-equipment calculations with the included synthetic workbook.

```sh
python verify.py --original-workbook "path/to/original.xlsx"
```

### Troubleshooting

- A launch error on port `7860` usually means another WallScope session is running. Close the earlier instance and reopen the launcher.
- A rejected table often has a changed header, an unexpected unit, or a missing required value. Start with the header shown in the tab and compare the fixture for the same workflow.
- A withheld pressure or remaining-life field has a reason in the calculation status and often in the CSV. Resolve the missing input or applicability check before using the result.
- For Abaqus, use the shell deck with the solver and open the opposing-pit export with **Import → Model** in Abaqus/CAE. The latter is a mesh export that needs a material model and analysis setup.

## Contributing a workflow

1. **Describe the engineering question.** Specify the inputs, units, applicability limits, and expected outputs. For a standards-based method, identify the edition and an independent worked case with an expected result.
2. **Start in the calculation layer.** For a row-based workflow, define its columns, output fields, sample rows, and chart column in `WORKFLOWS`. Implement the calculation in `evaluate_row()` or a dedicated engine function. A workflow that combines records, such as interacting pits, needs to evaluate the group before returning results.
3. **Connect the result to the UI.** Registry entries get a tab, table preview, and CSV export automatically. Check whether the default chart fits the result. Use a dedicated handler when the workflow needs a workbook, multiple inputs, or additional outputs.
4. **Check the result through both entry points.** Extend [verify.py](verify.py) with the expected numerical result and exercise relevant boundary cases. Run the sample through the tab and check the plotted and exported values against the engine output.
5. **Update the scope documentation.** Record the implemented behavior and any remaining limitations here and in [COVERAGE.md](COVERAGE.md), which users see inside the app.

## Reuse and licensing

This project snapshot contains no top-level license file. The FRACTA capture contains third-party material with separate provenance. Confirm the applicable permissions for the source and archived assets before redistributing a fork.

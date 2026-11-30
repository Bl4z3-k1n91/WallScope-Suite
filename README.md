# WallScope Suite

WallScope Suite is a local Python workbench for reviewing wall-thickness measurements and inspection records from tanks, piping, and pressure vessels. It turns thickness grids, survey workbooks, and flaw measurements into plots, traceable calculation results, and downloadable CSV reports. It also exports Abaqus input files for selected finite-element workflows.

[Run WallScope](#run-wallscope) · [Try a calculation](#try-a-calculation) · [Abaqus workflows](#abaqus-workflows) · [Find the code](#how-the-code-fits-together) · [Verification](#verification) · [Contribute](#contributing-a-workflow)

## What you can run today

| Workbench | What it does | Starting point |
| --- | --- | --- |
| Thickness &amp; corrosion | Maps readings and loss relative to nominal thickness, traces minima and profiles to grid locations, and exports the full grid | [Grid walkthrough](#find-the-thinnest-point-on-a-grid) |
| Tank shell | Pairs surveys by location and applies API 653 whole-course product-load thickness, remaining-life calculations, and conditional inspection intervals | [Synthetic matched-equipment workbook](fixtures/synthetic-matched-tank.xlsx) |
| Corrosion · ASME B31G | Imports printed Level 0 tables, runs Original and Modified Level 1, groups interacting inline-inspection (ILI) flaws, and extracts profiles from thickness grids | [B31G walkthrough](#assess-pipeline-metal-loss-asme-b31g) · [Fixture guide](fixtures/b31g/README.md) |
| Local metal loss · API 579 | Assesses supported local thin areas at Levels 1/2, including wide flaws. Calculates pressure bands from manual, rectangular or irregular sections under fixed or pressure-dependent loads | [Part 5 walkthrough](#assess-a-local-thin-area-with-api-579-part-5) |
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

WallScope opens in the **Assessment library**. Search by asset, damage mechanism, or standard, or filter by category. Select a card to open its existing calculation form. Use **Assessments** to return to the library and **Coverage** to see which calculations and validation cases are available. The Part 6 form displays the current Level 3 physical validation status.

## Try a calculation

### Find the thinnest point on a grid

Open **Thickness map**. Paste the following into **Headerless grid**, select **mm**, set nominal thickness to **12**, and click **Analyze grid**.

```csv
12,,10
8,0,9
```

The minimum is **0 mm at row 2, column 2**. Five of six cells contain readings and their mean is **7.8 mm**. The blank cell is missing, while the zero counts as a measurement. With 12 mm nominal thickness, the maximum loss relative to nominal is **100%**. The CSV includes one row per grid cell, its physical coordinates, the reading, and its loss relative to nominal.

Grid rows run circumferentially and columns run axially. Enter thickness, nominal thickness, and grid spacing in the selected unit. The unit selector labels your inputs, so convert mixed-unit data before importing. The profile selector and exported rows and columns start at 1. The heatmap axes and physical distance along the profile start at 0.

### Review measured pits

Open **Pit inventory** and click **Calculate** with the built-in example, or paste this table.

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
- **Edition basis.** The design, location and governing exports record the edition basis. It reads *Partly confirmed*: the current edition is API 653 5th Ed. (November 2014) with Addenda 1–4 and Errata 1–2. The whole-course equation, Table 4.1 product-stress factors, 0.1 in minimum, 200 ft limit and the 6.3.2.1 and 6.3.3.2 interval rules match the published 2003 text. The 5th edition's SI Table 4.1 and its tensile cap have not been checked against a licensed copy. See [STANDARDS.md](STANDARDS.md).

- **Governing assessment** uses the shortest projected life among the matched locations when the user confirms the design, fill level, survey coverage, and paired rates, and all locations have current readings and positive paired loss rates. A reading at or below its threshold takes precedence and leaves intervals blank. Missing readings, unavailable rates, or an unresolved equipment mismatch withhold the governing interval. The export includes the governing location, calculation basis, and latest survey year. Intervals are durations between inspections of the same type. Calendar scheduling requires the last inspection date for each type.

The original template is matched on equipment number and equipment name. Its survey names Thickener No. 1 and its design sheet names Thickener No. 2. The project owner confirmed a labeling error. WallScope displays both and withholds combined results unless the same-equipment evidence is recorded. Review findings for that workbook are in [reviews/supplied-workbook-4241TK1070.md](reviews/supplied-workbook-4241TK1070.md). Use the asset register and design record to verify the correct identity and maximum liquid level. Then upload a corrected workbook or enter the verified design for the survey equipment using **Entered below**. The method covers whole-course product loading. Hydrotest, settlement, wind, seismic, and locally thinned areas need separate evaluation.

The independent benchmark reproduces the separately reported minimum thicknesses for courses 1 and 2 of McGuire AFB Tank 2109 to within 0.0001 in using the SI formula. The life and interval checks use the published thickness and duration inputs. Course 3 lists 0.100 in, while its stated head and equation give approximately 0.106 in. The floor is checked separately at the reported course 4 head. [McGuire AFB Tank 2109 inspection, Appendix A](https://govtribe.com/file/government-file/attachment-k-1-fac-2109inspection-report-dot-pdf)

### Assess pipeline metal loss (ASME B31G)

Open **Pipeline corrosion**. **Single flaw** takes D, t, maximum depth d, longitudinal extent L, SMYS (with an optional SMTS cap or user-defined flow stress), operating pressure, and safety factor, plus optional depth and length sizing allowances. It reports, for both methods:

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

Open **Local metal loss**. The calculation covers one smooth local thin area in a cylindrical shell under internal pressure. Enter the verified future-corroded inside diameter and base maximum allowable working pressure (MAWP), reference wall thickness, local and remote future corrosion allowances, measured flaw dimensions, weld efficiencies, and distance to the nearest major structural discontinuity. The base MAWP comes from the separate pressure calculation for the component.

- **Level 1** uses the measured minimum thickness and longitudinal extent.
- **Level 2** takes a longitudinal critical thickness profile as `position,thickness` pairs. Use uniformly spaced stations with both ends at or above the reference wall. WallScope evaluates station-centered subsections at half-station increments using linearly interpolated thicknesses. The report includes the governing interval, loss area, remaining strength factor (RSF), and all entered stations.
- **Result** shows the calculated pressure after the longitudinal assessment. After screening, a flaw that satisfies the direct circumferential-width criterion can use that pressure. For a wider flaw in an eligible thin ASME VIII-1 cylindrical vessel, enter the verified vessel allowable stress. WallScope calculates the longitudinal pressure thickness and applies the Part 5 circumferential pressure reduction if the remaining ligament is thinner. The CSV records these intermediate values.
- **Supplemental loads** use the separate **Level 2 combined stress checks**. Supply independently calculated Point A and B stresses at the controlling pressure as `case,type,hoop_stress,longitudinal_a,longitudinal_b,shear,compression_allowable`, using `weight` or `weight+thermal`. Supply the governing compression allowable if either point is in longitudinal compression. The output checks the entered stresses against the limits without rerating the component. [Part 5 supplemental load example, pp. 27–28](https://www.codeware.com/prospects/rayong/API-579-Parts-5-6-and-9.pdf)
- **Level 2 pressure limit from section loads** intersects the permissible pressure ranges across all load cases. Use `case,type,axial_force,moment_x,moment_y,torsion,shear_force,compression_allowable` for fixed loads. For loads that vary linearly with pressure, append `axial_force_per_pressure,moment_x_per_pressure,moment_y_per_pressure,torsion_per_pressure,shear_force_per_pressure`. Enter the base actions at zero pressure and each slope per unit pressure. The calculation already adds closed-end pressure thrust. Use signed loads in the flaw axes and a consistent unit system. Supply the independently verified compression allowable whenever axial compression can occur in the trial range.
- **Manual** accepts the pressure solver's section properties as `field,value` rows. `net_area` is the remaining section area and `pressure_area` is the bore thrust area. `ix`, `iy`, `x_a`, `y_a`, `x_b`, `y_b` are centroidal inertias and Point A/B coordinates. `force_arm` and `pressure_arm` are signed eccentricities about the x-axis for the axial force and pressure thrust. `torsion_area` is the effective enclosed area used in the torsion equation, and `ligament` is the future local wall. Enter `circumferential_efficiency`, `longitudinal_stress_factor`, and `hoop_per_pressure` from the applicable method.
- **Inspection profile** derives the section for one inside- or outside-surface flaw in a straight cylinder with a uniform surrounding wall. Select this option when a rectangular approximation is appropriate. Paste 3–501 increasing `position,thickness` pairs from the **circumferential** inspection profile. Positions are arc lengths at the flaw diameter. Use the assessed flaw boundaries as the first and last stations. The calculation uses the minimum measured wall across the span and applies the local and remote future allowances to their respective thicknesses. It accepts unequal station spacing. [API 579-1/ASME FFS-1 (2021), Part 5, §5.4.3.4 and Table 5.4](https://www.asme.org/codes-standards/find-codes-standards/fitness-for-service)
- **Irregular profile** takes `start_deg,end_deg,thickness` on one inspected face. Use adjacent angular sectors and a measured wall assigned to each sector. Positive y passes through the middle of the total span, and positive x follows increasing angle. WallScope integrates the sector geometry, derives the net and bore centroids and the full section inertia tensor, and checks stress extrema across both faces of the remaining sectors. Enter the independently verified longitudinal stress factor and effective enclosed torsion area for that section. The geometry regression compares the results with independent two-dimensional quadrature. [API 579-1/ASME FFS-1 (2021), §5.4.3.4(c), Step 7](https://www.asme.org/codes-standards/find-codes-standards/fitness-for-service)
- For either profile route, enter the **calculated RSF** from the applicable longitudinal assessment. The allowable RSF (RSFa) sets the stress limit separately. Use the lesser of the reduced MAWP and design pressure as the pressure cap. The future ligament must be at least 20% of the future reference wall. The rectangular route uses a circumferential flaw parameter of at most 9 and checks the standard points and, under biaxial bending, the extrema over the flaw arc.
- **Nonlinear load paths** use `case,type,pressure,axial_force,moment_x,moment_y,torsion,shear_force,compression_allowable`. Give every case knots at zero and at the pressure cap, plus enough intermediate knots to resolve changes in the applied loads. Keep the load type and compression allowable constant within each case. WallScope interpolates linearly between knots and intersects the feasible intervals for all cases. The report lists every band and evaluates stresses at the highest feasible pressure. Gaps between bands are outside the calculated limits, including during pressurization.
- **Level 3 Abaqus model from a metal-loss depth grid** takes single- or dual-surface loss measurements. Use zero depths on the sound face for a single-surface grid. It uses the same closed-end pressure model as Part 6. See [Abaqus depth-grid workflow](#run-the-closed-end-depth-grid-model).

The regression cases are PTB-14-2023 **Example 5.6** for Level 1 and **Example 5.4** for Level 2. The Level 1 result matches the published RSF to its printed precision, while the pressure comparison allows 0.02% for the small numerical difference from the worked example. Level 2 reproduces the governing interval from 5 to 15 inches. [API/ASME example manual listing](https://webstore.ansi.org/standards/asme/ASMEAPI579PTB142023)

#### Reproduce the inside-surface section example

1. Select SI units and paste the [ten-station circumferential profile](fixtures/codeware-part5-circumferential-profile.csv) into **Inspection profile**. Use a 1,000 mm future inside diameter, 12 mm reference wall, zero future allowances, and circumferential joint efficiency of 1.
2. Enter assessed RSF **0.9362**, allowable RSF **0.9**, material allowable **138 MPa**, and pressure cap **1.2 MPa**. Paste the load case below and solve.

```csv
case,type,axial_force,moment_x,moment_y,torsion,shear_force,compression_allowable
Weight,weight,-16674.8,1160300,0,0,0,134.87
```

The 228.6 mm span and 8.89 mm minimum wall give a net area of **37,442.75 mm²** and a bore thrust area of **786,106.91 mm²**. The pressure interval is **0–1.2 MPa**. At the cap, Equation 5.26 gives a hoop stress of **54.18 MPa** and an equivalent stress of **46.92 MPa** at both reported points. Codeware lists an RSF of 0.9362 in its assessment summary, but its printed supplemental load calculation uses a unity hoop factor. A separate regression reproduces its **43.98 MPa** result with the RSF input set to 1.0 for that comparison. [Codeware inspection and load calculation, PDF pages 20–29](https://www.codeware.com/prospects/rayong/API-579-Parts-5-6-and-9.pdf#page=28)

PTB-14-2023 Example 5.3 adds an 18-inch circumferential span with weight and thermal load cases. WallScope reproduces the four equivalent stresses within 0.02% using the rounded published inputs. The 2021 edition uses a factor of **1.5** for weight plus thermal in Equation 5.35. That factor gives a stress limit of **29,166.67 psi** in Example 5.3. [API/ASME example manual](https://store.accuristech.com/pip/products/preview/2903661)

#### Verify the irregular section on a published profile

The benchmark uses the M6 row from Lu and Wang's measured grid as a circumferential section. It assigns each reading to its midpoint-bounded angular sector, uses the original 381 mm bore radius to convert arcs to angles, and applies the study's 2.54 mm future allowance. The Abaqus model uses zero Poisson ratio and a prescribed axial displacement field that varies linearly with x and y. WallScope uses the Abaqus-integrated force and biaxial moments, the same stepped geometry, a longitudinal stress factor of 1.0 and zero torsion. [Lu and Wang (2020), Tables 1–2](https://doi.org/10.1016/j.jlp.2020.104125)

| Quantity | Abaqus 2026 | WallScope |
| --- | ---: | ---: |
| Net area | 65,142.97 mm² | 65,151.32 mm² |
| Product of inertia | 639,238.68 mm⁴ | 639,403.31 mm⁴ |
| Axial stress range over flaw sectors | 62.9969–70.4384 MPa | 62.9862–70.4247 MPa |

The tested section properties agree within **0.03%**, and both stress extrema agree within **0.02%**. The Abaqus reference uses 928 nodes and faceted circumferential edges. This check verifies the section and elastic stress calculation on real inspection geometry. A full comparison against a published irregular-section supplemental-load assessment would also need its loads and verified analysis factors. [Measured profile](fixtures/lu-wang-2020-m6.csv) · [Abaqus reference results](fixtures/lu-wang-2020-m6-abaqus.csv)

A second regression uses the published Codeware thickness readings, pressure, axial force, and bending moment. It assigns each reading to its nearest-station sector and converts arc distances at the nominal mid-wall radius. With the published longitudinal factor of 1.0662 and assessment RSF of 0.9362, the stepped profile gives **26.698–26.728 MPa** axial stress at **1.2 MPa** internal pressure. A separate load-controlled Abaqus model uses a faceted bore to integrate the eccentric closed-end thrust and applies the axial force and biaxial moments to a plane section. The recorded extrema are **26.69815–26.72792 MPa**. The two extrema each agree with WallScope within **0.001 MPa** and the axial force within **0.014%**. Independent integration of the exact arcs also checks the hoop and equivalent stresses. Codeware's own stress results use its rectangular flaw approximation. The Abaqus check covers nominal section stresses with the supplied factor and zero shear and torsion. [Codeware inspection and load calculation, PDF pages 20–29](https://www.codeware.com/prospects/rayong/API-579-Parts-5-6-and-9.pdf#page=28) · [Stepped Abaqus results](fixtures/codeware-part5-stepped-abaqus.csv)

```sh
python -m scripts.part5_section_benchmark irregular.inp
abaqus job=irregular input=irregular.inp interactive
abaqus python scripts/part5_section_benchmark.py irregular-reference.csv --odb irregular.odb
python -m scripts.part5_section_benchmark codeware.inp --codeware
abaqus job=codeware input=codeware.inp interactive
abaqus python scripts/part5_section_benchmark.py codeware-reference.csv --odb codeware.odb --codeware
```

### Assess measured pitting with API 579 Part 6

Use **Pitting · API 579** for widespread pitting on one surface of an internally pressurized cylindrical vessel or pipe. Choose the side on which future general corrosion acts relative to the pits. Enter a verified base MAWP and the future-corroded inside diameter. WallScope checks the remaining ligament and individual pit diameter.

- **Level 1** takes the maximum pit depth and diameter and the assessor's selected chart reference. Enter two or more `rwt,rsf` pairs that bracket the calculated remaining wall ratio. WallScope interpolates between the entered values.
- **Level 2** takes hoop and longitudinal membrane stresses and measured couples with the header `couple,spacing,angle_deg,diameter_i,depth_i,diameter_j,depth_j`. Use center-to-center spacing and the angle from the longitudinal stress direction. Each result includes ligament efficiency and remaining strength factor. The summary converts the mean couple RSF to a circumferential pressure limit. The longitudinal capacity must be verified separately.
- **Suggest pairs from measured coordinates** accepts `pit,axial,circumferential,diameter,depth` for an unwrapped inspection patch. Position pits on a continuous circumferential coordinate axis. The tool picks each pit's nearest center, removes duplicate pairs, and fills the editable couples field. Review sampling and pair geometry before calculating.
- **Detect pits in a calibrated depth image** accepts a single-band PNG or TIFF where each pixel encodes measured depth. Enter both pixel pitches, scale, offset and a depth threshold. Rows advance axially and columns advance circumferentially from the first pixel center. WallScope groups connected pixels, including diagonal neighbors, and reports each region's peak depth and enclosing footprint diameter. The audit lists regions touching an image edge or adjacent to missing data. The separate coordinates CSV includes complete candidates for review and pairing.
- **Localized pitting** takes Level 2 couples, the measured axial and circumferential extents, joint efficiencies, and distance to a major discontinuity. It converts the mean couple RSF to an equivalent remaining wall and runs the Part 5 Level 1 internal-pressure check with the component's ligament floor. For wide flaws, supply the verified allowable stress. The eligible straight-pipe route also requires the verified B31.3 `Y` coefficient and assumes no additional mechanical allowance or significant supplemental loading. [API 579 Part 5 and Annex 2C](https://studylib.net/doc/27766616/api-579-1-and-asme-ffs-1--2016-)
- **Level 2 longitudinal stress checks** accepts `case,type,hoop_stress,longitudinal_stress,shear,compression_allowable` and the material allowable stress. Supply independently calculated equivalent-section stresses at the controlling pressure, using `weight` or `weight+thermal` as the case type. Supply a verified compression allowable wherever the longitudinal stress is compressive. The app checks the entered stresses and exports the result for each case.
- **Level 2 longitudinal stress from section loads** accepts `case,type,axial_force,bending_moment,torsion,shear_force,compression_allowable`. Enter the pitting RSF, pitted face, joint efficiency, and the lesser of design pressure and reduced MAWP. WallScope uses the equivalent wall to calculate the annular section properties and checks both extreme fibers. Supply signed section loads, a resultant bending moment, and a verified compression allowable as applicable. Use this route for straight cylindrical sections with widespread single-surface pitting. [Published supplemental load report, pp. 39–42](https://www.codeware.com/prospects/rayong/API-579-Parts-5-6-and-9.pdf)
- **Level 3 two-surface pitting** accepts `couple,layer,thickness,efficiency` or generates that input from screened couples with the extra `surface` column before `couple`. Use `inside` or `outside`, and enter depth relative to the surface basis used to establish the layer geometry. The app calculates the layer bands and efficiencies, each couple's RSF, their mean, and the associated circumferential pressure limit. To check opposing footprints, provide `surface,pit,axial,circumferential,diameter,depth` on a common unwrapped reference patch. Use bounding projected diameters and effective depths. Intersecting footprints are exported for review and withhold automatic layered calculation.
- **Level 3 Abaqus model from a pitting depth grid** accepts a full, registered `axial,angle_deg,inside_depth,outside_depth` grid with angles in `[0, 360)`, no angular gap of 90° or more, and sound axial ends. Depths are measured from the corresponding future-corroded surfaces. A zero is an inspected sound station. Co-located loss on both faces is preserved geometrically. Export a geometry-only mesh or a closed-end pressure model. See [Abaqus depth-grid workflow](#run-the-closed-end-depth-grid-model).

The Level 1 regression reproduces PTB-14-2023 Example 6.2, with RSF 0.8300 and a reduced MAWP of 9.3347 MPa. The Level 2 regression checks eight couple factors, their mean RSF of 0.9973, and a longitudinal load case from a published calculation report. Example 6.4 runs from all 15 localized-vessel couples through the equivalent-wall check and reproduces the published RSF and approximately 319.6 psi. Example 6.6 runs all 20 two-surface couples and matches the published per-couple results for 18. For couples 15 and 16, the inspection table gives deeper pits than the layer-efficiency table uses. Using the inspection inputs yields mean RSF 0.88267 and 332.68 psi, compared with reported values of 0.8898 and 335.37 psi. [PTB-14 example manual listing](https://webstore.ansi.org/standards/asme/ASMEAPI579PTB142023) · [Level 2 example report, pp. 36–42](https://www.codeware.com/prospects/rayong/API-579-Parts-5-6-and-9.pdf)

## Independent assessment workflows

The **Out-of-roundness** tab accepts uniformly spaced, full-turn measurements of one axially uniform section. The Part 8 pressure-only route reconstructs the measured and recentered profiles, excludes rigid offset from bending, and reports bending stress, remaining strength factor (RSF), and unreduced hoop MAWP. PTB-14 Example 8.5 gives **RSF 1.0** and **277.50 psi** hoop MAWP with the published inputs. The reconstructed bending ratios at 300° and 120° are **1.587** and **−1.517**. The example prints **1.661** and **−1.338**. The discrete Fourier calculation counts the Nyquist term once.

Abaqus gave **9.965 MPa** mean hoop stress for the circular shell against the **10.000 MPa** membrane solution. For a 3 mm oval constrained to preserve the uniform axial section, the two finest meshes gave **12.384** and **12.395 MPa** peak bending, a **0.09%** difference. The analytical calculation gives **12.512 MPa**, within **1%** of the finest mesh. Generate the decks with `python -m scripts.roundness_benchmark <folder>` and add `--axial-uniform` for the uniform oval case. Run the decks through Abaqus/Standard, then extract stresses with `abaqus python scripts/roundness_benchmark.py <job.odb> --odb`. [Abaqus results](fixtures/abaqus-roundness.csv)

The **Bulge and nozzle** tab exports S4R midsurfaces with smooth bulge footprints and conforming junctions for separated radial nozzles. Abaqus/Standard 2026 completed a data check for a **12 mm bulge**, **84 mm and 110 mm nozzle ODs**, and a **542-node, 504-element** mesh. The regression checks the rise, diameters, projection, shared edges, and overlap rejection. Define equipment loads and supports separately.

The **Brittle fracture** tab uses the starting minimum allowable temperature (MAT), a verified reduction curve and the selected stress or thickness basis to check coincident pressure and temperature and compute a pressure envelope over the supplied curve domain. Example 3.4 reproduces Level 1 MAT of **1 °F** and Level 2 MAT of **−32 °F at 240 psi** and **−29 °F at 250 psi**. The ferritic Master Curve uses a tested reference temperature and effective crack-front length. The uniform residual-stress calculation reproduces **14.4 ksi** from the qualified mean-yield basis in Example 3.11. [PTB-14 example manual](https://store.accuristech.com/tia/products/preview/2903661) · [Master Curve reference](https://doi.org/10.3390/met11050691)

The **Creep** tab checks a Level 1 excursion against a selected material isotherm. The Level 2 route uses a qualified Larson–Miller fit and principal stress history. Example 10.1 reproduces the **975 °F**, **9.091 ksi** screen. The six rounded stress inputs from Example 10.3 give cumulative damage **0.97927**, versus **0.9797** in the example. The printed first-block rupture time of **337,532 h** conflicts with the printed logarithm and life fraction. The calculated value is **377,529 h**, with fraction **0.11602**. The exported fixed-form Abaqus `CREEP` routine implements an isothermal time-hardening law. The equivalent built-in Abaqus law gave **7.962144 × 10⁻⁵** strain versus **7.9621434 × 10⁻⁵** analytically at constant stress. Running the generated routine requires Abaqus/Standard with user-subroutine support. [PTB-14 example manual](https://store.accuristech.com/tia/products/preview/2903661) · [Abaqus creep benchmark](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEBMKRefMap/simabmk-c-creep.htm)

The **Fire damage** tab converts the minimum Brinell hardness within a qualified material range and applies Part 11 Equation 11.1 to a pressure-only cylindrical shell. Example 11.2 reproduces an allowable of **16.25 ksi**. Substituting the published operands gives **86.128 psi** hoop MAWP, versus **86.4 psi** printed and **86 psi** in the final rounded result. The nozzle check applies fire-adjusted strength ratios to independently qualified reinforcement area contributions at the same trial pressure. The area summation reproduces **4.484 in²** of credit against **3.709 in²** required in Example 4.6. [PTB-14 example manual](https://store.accuristech.com/tia/products/preview/2903661)

## Dependent assessment workflows

**Crack-like fracture.** The Part 9 tab plots and exports the failure assessment diagram (FAD). The direct route uses supplied primary and secondary stress intensities, reference stress, toughness, and the applicable load cutoff. Method A uses externally qualified fourth-order influence coefficients and optional direct (K) terms. It accepts the seven geometry identifiers listed in the tab. Method C derives a boundary from a supplied monotone elastic–plastic solver history and reports the first interpolated limit within that history. PTB-14 Example 9.5 reproduces (L_r = 0.4455), (K_r = 0.8894), and a boundary of (0.9688). The elastic 3D middle-crack plate ran in Abaqus/Standard. Its two outer mid-thickness contours give **395.0** and **399.3 MPa√mm** against a finite-width secant reference of **406.4 MPa√mm**. [PTB-14 example manual](https://store.accuristech.com/tia/products/preview/2903661) · [NASA middle-crack reference](https://ntrs.nasa.gov/api/citations/19900012108/downloads/19900012108.pdf?attachment=true)

**Hydrogen-induced cracking.** Register all boxes in a common unwrapped coordinate system and measure depth from the future inside surface. The tab groups indications transitively by the selected edge spacing and calculates the longitudinal RSF of the enclosing group. It requires both Part 9 directions when triggered, identified by the reported group ID with `-axial` and `-circ` suffixes. It also requires verified damage control and the applicable circumferential pressure limit before returning a combined result. PTB-14 Example 7.1, Area 4, gives a longitudinal RSF of approximately **0.940**. [PTB-14 example manual](https://store.accuristech.com/tia/products/preview/2903661)

**Fatigue.** The stress–life batch uses log–log interpolation within a supplied S–N curve and sums cycle fractions by asset. Method C screening sums the six loading categories using supplied limits for one component. The Paris calculation uses a qualified fixed geometry factor and reference-stress multiplier and stops at the FAD or qualified size limit. The regression checks the depth increment of PTB-14 Example 9.8 over the first 100 cycles, within **0.3%** of the printed value. [PTB-14 example manual](https://store.accuristech.com/tia/products/preview/2903661)

**Dents and gouges.** The caliper tab uses a registered full-turn grid to reconstruct bending curvature and strain. Part 12 covers isolated plain dents, dressed gouges evaluated using Part 5, and isolated dents with a dressed longitudinal gouge. Examples 12.3 and 12.6 reproduce **6.184 MPa** and **4.812 MPa** reduced pressure, respectively. The operands printed in Example 12.2 give **747 cycles** in the dent-fatigue expression, although the adjacent printed result is **40,855 cycles**. The deep restrained plain-dent API 1183 route uses measured quadrant lengths and areas and pressure-bin coefficients from the applicable Annex F table. The PRCI worked case gives a maximum restraint parameter of **37.49** and a governing life of about **194,068 cycles** for the first bin, compared with **194,085 cycles** published. The regression uses the **7.9248 mm** wall used in the report's worked substitution. [PTB-14 example manual](https://store.accuristech.com/tia/products/preview/2903661) · [PRCI report, Appendix A](https://primis.phmsa.dot.gov/rd/FileGet/17090/Improve_Dent_Cracking_Assessment_Methods.pdf) · [API 1183 Addendum 1](https://www.api.org/products-and-services/standards/important-standards-announcements/addendum-1-rp-1183)

**Pipeline free span.** The beam calculation uses effective mass per length, uniform transverse load, and signed axial force for the static result, Euler load and three modes. The single-mode VIV route uses steady perpendicular current and user-qualified amplitude and S–N curves. The Abaqus deck adds optional bilateral linear springs on the shoulders. In the pinned benchmark, Abaqus gave **27.497 mm** deflection and **2.0006 Hz** first frequency, versus **27.392 mm** and **2.0053 Hz** analytically. The spring-supported model also completed its static and modal steps. [Abaqus results](fixtures/abaqus-dependent.csv) · [DNV-RP-F105 scope](https://www.dnv.com/energy/standards-guidelines/dnv-rp-f105-free-spanning-pipelines/)

Run `python -m scripts.dependent_benchmarks <folder>` from the repository root to generate the cracked plate and both beam decks. Run each input deck in Abaqus/Standard, then use `abaqus python scripts/dependent_benchmarks.py <job.dat-or-odb> --read` to recover the recorded contour or beam results.

### Dependent workflow extensions

| App route | Inputs and calculation | Verification |
| --- | --- | --- |
| **Part 9 crack geometry library** | Use one series per fixed component geometry, crack-front location, and proportional reference-stress basis. Paste a complete depth and half-length grid of `G0`–`G4`, shape factor `Q`, geometry scale, through-wall polynomial normalization, and reference-stress multiplier. Use `a/t` for cases whose source weights the polynomial powers by that ratio, or `1` if the supplied coefficients already include those weights. For a KCSCCE2 deepest-point series, leave all three higher-order fields blank to derive them from the supplied `G0`, `G1` and `Q`. Grid queries stay within the tabulated domain. The separate longitudinal-cylinder route calculates the pressure-only RCSCLE1 membrane reference stress. | Example 9.5 reproduces 16.927 ksi reference stress and a toughness ratio of 0.8894. Example 9.6 gives a toughness ratio of 0.4025. The deepest point of Example 9.7 reproduces primary and residual K of about 8.14 and 12.38 MPa√m using the example's input stress table. [PTB-14](https://store.accuristech.com/tia/products/preview/2903661) |
| **HIC circumferential and advanced hydrogen** | The HIC box route derives an equivalent Part 5 wall and circumferential limit per group. Supply the allowable stress and efficiencies, plus the applicable `Y` for wide flaws in straight B31.3 pipe. Evaluate any supplied Part 9 points at the assessed pressure and use hydrogen-qualified toughness when required. The advanced route exports plan-view clusters, through-wall gaps and extents, and directional FAD results. It runs an equivalent LTA assessment for isolated, uncracked, vented blisters with a qualified projection and sound-wall basis. Interacting cases and SOHIC remain subject to the indicated Level 3 assessment. | Regression cases exercise subsurface HIC, interacting boxes, the blister thickness path, and the SOHIC fracture handoff. [API 579-1/ASME FFS-1 Part 7](https://studylib.net/doc/28213327/api-579-1-2021) |
| **Method C fatigue and two-front growth** | Supply a fatigue curve tabulated against alternating stress in MPa. Full-range pressure cycles use `1.5 × allowable membrane stress × fatigue factor × temperature factor`; other categories use a qualified stress and range limit. For growth, enter a bounded grid of opening `K` per MPa at both crack-front points and reference stress per MPa. The adaptive integration advances depth and half-length under proportional tensile blocks and stops at the FAD or grid boundary. | The integrator matches a hand-solvable case with varying depth factor and constant surface factor. In PTB-14 Example 8.6 the displayed full-pressure operands give 24,750 psi, while the subsequent material-curve substitution uses 45,833 psi. [PTB-14](https://store.accuristech.com/tia/products/preview/2903661) |
| **Shallow restrained and unrestrained dents** | Use four quadrants of a qualified single-peak plain dent, pressure-bin Annex F coefficients, and the Annex G pressure-scaling factors corresponding to the unrestrained profile and pressure bin. Supply both applicable classes in the restraint transition band. The calculation uses the shorter life per bin and sums damage across the spectrum. | The Annex A.4 worked geometry gives approximately 1.60 million cycles in the first bin and 1,739 years for its illustrative spectrum. The unrestrained branch is checked against a separate arithmetic case. [API 1183 first edition and addendum](https://www.api.org/products-and-services/standards/important-standards-announcements/addendum-1-rp-1183) |
| **Multimode VIV, regular waves, and seabed lift-off** | Use qualified amplitudes per mode and non-overlapping exposure fractions for a steady-current block. For concurrent modes, import signed displacements at common timestamps in one plane. The modal-history route combines stresses before counting rainflow cycles at the specified station. The wave route projects first-harmonic Morison drag and inertia from a regular wave plus collinear current onto pinned beam modes and combines their stresses with phase. The scheduled and wave routes calculate fatigue at 181 span stations. Nonzero stress below the supplied S–N curve uses the life at its lowest tabulated stress. The Abaqus shoulder option releases in tension and can apply an upward load reversal after the static and modal steps. | Abaqus shows all 24 shoulder nodes compressed under preload and all 24 lifted under reversal. The Ormen Lange CSV comparison uses measured symbols and independently estimated curves digitized from Figure 9. It checks comparison and error reporting, including where the published amplitude prediction misses the entered tolerance. [Solver results](fixtures/abaqus-dependent-extensions.csv) · [Ormen Lange fixture](fixtures/free-span-viv-ormen-lange.csv) · [Nielsen et al., Figure 9](https://web.mit.edu/shear7/papers/NIELSEN%40OMAE2002_28075.pdf) |

The single-edge Abaqus model uses true stress versus plastic strain and writes J contours at each load increment. On the two tested meshes, the outer mid-thickness J was 13.70 and 14.76 N/mm at 190 MPa remote tension. The refined elastic companion gave 448.8 MPa√mm, 4.3% below the handbook stress-intensity solution. The 7.7% J change between meshes remains recorded as mesh sensitivity. The included refined history gives a Method C limit of 170.24 MPa for the example toughness of 50 MPa√m. [Solver results](fixtures/abaqus-dependent-extensions.csv) · [J history](fixtures/abaqus-edge-crack-j.csv) · [Edge-crack reference](https://pmc.ncbi.nlm.nih.gov/articles/PMC8304545/)

The benchmark generator also writes the elastic and elastic–plastic edge decks and the compression-only shoulder deck with lift-off. Run the matching elastic and plastic decks at the same mesh density, then extract a Method C input table with this command:

```text
python -m scripts.dependent_benchmarks edge_plastic_refined.dat --read --elastic-dat edge_elastic_refined.dat --elastic-stress 50 --plastic-stress 190 --reference-at-max 211.1111
```

Part 12 Example 12.2 remains flagged. The printed operands give 747.3 cycles. Holding its other printed values fixed, 40,855 cycles would require a stress concentration factor of 2.2423 instead of the printed 5.6961. WallScope retains the equation result pending a publisher correction. [PTB-14](https://store.accuristech.com/tia/products/preview/2903661)

## Abaqus workflows

WallScope generates the input files locally. Abaqus/Standard or Abaqus/CAE handles solver runs and model imports. The [verification suite](#verification) checks the geometry and exported text. Abaqus import and solve verification, mesh convergence, and engineering benchmarks are tracked in the [active checklist](CHECKLIST.md#2-build-the-next-independent-methods).

| Export | File contents | Work in Abaqus |
| --- | --- | --- |
| Out-of-roundness | S4R shell elements, elastic material, a fixed base, internal pressure and static step | Run the data check and analysis. Compare stresses and displacements as the mesh is refined. |
| Metal loss or pitting depth grid | C3D8 brick mesh with bore, outer and end surfaces. The pressure model adds material, supports, bore pressure, end thrust and a Riks step. | Run the model, extract the load and displacement trace, and establish mesh convergence. |

The Abaqus Learning Edition limit is 1,000 structural nodes. Detailed 3D convergence studies can exceed that limit. [Dassault Systèmes Abaqus Learning Edition](https://www.3ds.com/edu/education/students/solutions/abaqus-le/)

The [round-cylinder benchmark](abaqus-benchmark/README.md) checks the shell export against the closed-form membrane answer for a 500 mm radius, 10 mm wall cylinder under 1 MPa. The 756-node coarse deck ran unchanged in Abaqus Learning Edition 2026 and gave radial growth 0.12457 mm and hoop stress 49.83 MPa, 0.35% below the thin-shell values of 0.125 mm and 50 MPa. The medium and fine decks exceed the Learning Edition node limit. All three also ran in CalculiX 2.21.

### Run the out-of-roundness shell deck

Open **Out-of-roundness → Abaqus shell model**. Paste or upload the same radial survey used by the inspection tab. Use distinct angular stations around the circumference, with every gap below 180°, and enter measured midsurface radii in mm. The exporter preserves measured stations and linearly interpolates the radius between them, including across 0°. It repeats that section through the height.

**Generate Abaqus input deck** downloads an Abaqus/Standard `.inp` with S4R shell elements, an elastic material, and a geometrically nonlinear static step. Model units are mm, N, and MPa. The model has a clamped base and an open top, with pressure on the inner face and no end-cap thrust. It requests displacements, support reactions, stresses, and strains. Check the assumptions against the actual vessel or structure before interpreting the results. [Abaqus shell elements](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEELMRefMap/simaelm-r-shellgeneral.htm)

From the download folder on a machine with a licensed Abaqus installation, run a data check first. Use a different job name for the analysis to keep the data-check files.

```sh
abaqus job=wallscope_check input=wallscope-shell.inp datacheck interactive
abaqus job=wallscope_shell input=wallscope-shell.inp interactive
```

### Run the closed-end depth-grid model

Open the Level 3 depth-grid section in Part 5 or Part 6. **Export Abaqus solid mesh** gives you `BORE`, `OUTSIDE`, `END_A`, and `END_B` surfaces for custom conditions. Use **Closed-end cylinder under internal pressure** to export a runnable pressure model. The model uses small-displacement elastic-perfectly plastic response with proportional bore pressure and closed-end thrust. This route requires an independently established Annex 2D material and load basis. The displacement input is a solver stopping criterion. [Abaqus Riks procedure](https://docs.software.vt.edu/abaqusv2026/English/SIMACAECAERefMap/simacae-t-simconfigureriks.htm)

Run the deck and export the solver trace. Use the same reference bore pressure when converting the CSV to pressure in WallScope.

```sh
abaqus job=pitted input=wallscope-metal-loss-limit-load.inp interactive
abaqus python scripts/part6_riks_history.py pitted.odb pitted-history.csv
```

The [synthetic check grid](fixtures/abaqus-opposing-pit-grid.csv) has a 100 mm bore, 5 mm sound wall, and a 2 mm minimum ligament. For the sound control, replace the two nonzero depths with zeros. The Abaqus 2026 Learning Edition runs used 200,000 MPa modulus, Poisson ratio 0.30, 250 MPa yield stress, 25 MPa reference pressure, and a 0.60 mm displacement stop.

| Case | Axial × angular × radial subdivisions | Nodes | Peak recorded pressure |
| --- | --- | ---: | ---: |
| Sound control | 1 × 1 × 2 | 180 | 27.85 MPa |
| Sound control, finer | 2 × 2 × 3 | 864 | 27.60 MPa |
| Opposing pits | 1 × 1 × 2 | 180 | 26.06 MPa |
| Opposing pits, finer | 2 × 2 × 3 | 864 | 23.24 MPa |
| Opposing pits, finer plus angles at ±7.5° | Local angular refinement | 936 | 22.46 MPa |
| Opposing pits, finer plus axial station at 105 mm | Local axial refinement | 960 | 23.00 MPa |

The extra stations use bilinear interpolation of the original depth grid. At 0.50 MPa, the fine sound model matched the end thrust on the faceted bore and gave a radial displacement of 0.001108 mm, within 0.5% of the closed-end elastic cylinder solution. The small-displacement von Mises limit pressure is 27.51 MPa for the sound cylinder. The full-circle pitted runs stopped while pressure was still rising and motivated the symmetric refinement below. [Abaqus thick-cylinder benchmark](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEBMKRefMap/simabmk-c-cylinderunderpress.htm)

#### Verify the overlapping-pit model and analytical limit

Use **Quarter model** when both measured depth maps mirror about the axial midpoint and the 0° plane through the cylinder axis. WallScope checks the reflections on the full supplied registration grid before generating the reduced model. This option assumes the applicable deformation shares those symmetries. The **Compare two mesh results** tool checks the largest pressure difference between two traces and the pressure variation in each trace over a common displacement band. It uses linear interpolation of the solver records. [Abaqus symmetry boundary conditions](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEPRCRefMap/simaprc-c-boundary.htm)

```sh
python -m scripts.part6_benchmark part6-benchmark
```

Run the generated decks in Abaqus and extract each history with the commands above. The [archived Riks histories](fixtures/abaqus-part6/) come from Abaqus/Standard 2026 Learning Edition with the same material and pressure basis as the full meshes.

| Check | Observed result |
| --- | --- |
| Independent analytical limit | A uniformly recessed cylinder with 1 mm inside and 2 mm outside loss has radii of 51 and 53 mm. The small-displacement, perfectly plastic limit is `2 × yield / √3 × ln(53/51)`, or **11.1043 MPa**. Abaqus gave **11.1184 MPa** with 931 nodes, a **0.13%** difference. |
| Localized overlap, coarse versus refined | The 490- and 918-node meshes differed by up to **4.96%** over 0.8–1.2 mm radial displacement. |
| Localized overlap, two fine meshes | The 900- and 918-node meshes differed by up to **0.51%** over 1.6–2.3 mm radial displacement. Pressure varied by less than **0.85%** within each trace and reached **21.14** and **21.23 MPa** at 2.3 mm. Both traces met the 2% tolerance chosen for this synthetic comparison. |

The table above uses standard `C3D8` bricks. The localized benchmark also checks `C3D8I` bricks, which include incompatible modes to reduce artificial bending stiffness. Abaqus solves the same geometry a second way by prescribing the displacement conjugate to pressure work. That model integrates the pressure and end thrust into nodal loads and recovers pressure from the reaction. [Abaqus incompatible-mode elements](https://docs.software.vt.edu/abaqusv2026/English/SIMACAETHERefMap/simathe-c-incompatible.htm)

| Formulation check | Observed result |
| --- | --- |
| Uniform annulus, `C3D8I` | **11.1039 MPa** against the analytical **11.1043 MPa** limit. |
| Localized overlap, `C3D8I` | Over 0.8–1.2 mm, the 490-node mesh had maximum differences of 3.58% and 3.85% against the fine meshes. The 900- and 918-node meshes differed by at most **0.29%** over 0.8–1.2 mm and **0.25%** over 1.6–2.3 mm. At 2.3 mm they gave **19.42** and **19.46 MPa**. |
| Riks versus prescribed pressure work | At the same formulation and mesh, the two methods differed by less than **0.02%** over both benchmark bands. The original `C3D8` pressures were about **9% higher** than the `C3D8I` reference on the same mesh. |

The export defaults to `C3D8I` in the UI and allows selection of `C3D8` for comparison. The pressure ranges above apply to the synthetic geometry over the stated displacement bands. The close agreement between the original `C3D8` meshes did not detect the formulation sensitivity. [Recorded solver results](fixtures/abaqus-part6/) · [Abaqus analytical benchmark method](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEBMKRefMap/simabmk-c-cylinderunderpress.htm)

To reproduce the displacement-controlled comparison from the project root, generate both sets of Riks decks. Run `pit_refined.inp` in each folder and `pit_work.inp` from `part6-benchmark`. Extract the two Riks traces as above and extract the prescribed-work trace with the last command.

```sh
python -m scripts.part6_benchmark part6-benchmark
python -m scripts.part6_benchmark part6-benchmark/c3d8i --element C3D8I
python -m scripts.part6_displacement_benchmark part6-benchmark/pit_refined.inp part6-benchmark/pit_work.inp
abaqus python scripts/part6_displacement_benchmark.py part6-benchmark/pit_work.odb part6-benchmark/pit_work.csv --read
```

#### Compare with a physical opposing-pit test

In **Closed-end cylinder under internal pressure → Compare the model to a physical test**, upload the Abaqus Riks history and a measured `radial_displacement,pressure` CSV from the same radial monitor location. Enter a common increasing displacement band, consistent units, and a tolerance. WallScope interpolates both traces and reports signed pressure errors relative to the experiment at the combined sample locations.

If the test provides a qualified single plastic-limit pressure, use **Compare with a reference plastic limit**. Supply the solver trace, the reference limit and a displacement band on the model's plastic branch. The report shows the simulated pressure range and the largest absolute error against the supplied limit. The uniform annulus fixture checks this route at **11.1043 MPa** over **0.08–0.09 mm** for the `C3D8` model.

Idris et al. report rupture at a physical inside–outside overlap in their X42 **Colony 4** specimen. Their pressure-versus-time records and reported burst endpoint describe fracture after deformation. The WallScope model uses an elastic-perfectly plastic material and predicts a plastic limit load. A like-for-like validation needs the as-machined two-face geometry, material data, end-loading conditions, and measured pressure–displacement response or a measured limit established using a documented criterion. [Idris et al. (2021), Table 7 and Figure 16](https://doi.org/10.1016/j.engfailanal.2020.105124)

The companion conference paper describes four X42 test arrangements and compares burst pressures. The UTP repository restricts the full master's thesis to registered users. The public records reviewed did not supply a measured pressure–displacement trace or an experimental plastic limit load for the localized inside–outside overlap. [X42 conference paper record](https://khub.utp.edu.my/scholars/13055/) · [UTP thesis record](https://utpedia.utp.edu.my/id/eprint/20489/)

#### Compare the pressure model with measured single-surface strains

DNV Test 1 used a closed-end X52 pipe with a 245 mm × 150 mm spark-eroded patch on the outside. Its report includes the as-measured wall thicknesses and gauge locations in Appendix A, coupon data in Table 6-1, and simultaneous pressure and strain in Appendix C. Gauge 5 is at the patch center. Gauge 10 is on the sound wall, 400 mm away on the same meridian. The [measured fixture](fixtures/abaqus-part6/dnv-96-3393-test1-measured.csv) transcribes the zero-pressure readings and seven selected points on the initial pressure rise through 11.09 MPa. The comparison subtracts the measured zero-pressure offsets. [DNV laboratory test report 96-3393, PDF pages 67–68, 71–74 and 112](https://www.bsee.gov/sites/bsee.gov/files/tap-technical-assessment-program/265ab.pdf#page=112)

The Abaqus Riks benchmark uses three `C3D8I` quarter meshes with 918–972 nodes. The approximate depth grid uses the reported 324 mm nominal diameter, 10.62 mm wall at Gauge 10, 5.68 mm residual wall at the patch center, 15 mm plan corner radius and 4 mm floor fillet. It holds the patch floor thickness constant and assumes Poisson ratio 0.30. The elastic modulus comes from the first nonzero engineering stress–strain pair in Table 6-1, and the perfectly plastic yield stress is 380 MPa. The script extrapolates strain to each gauge location and averages adjacent element values. [Abaqus element output](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEOUTRefMap/simaout-c-dboutput-elementoutput.htm)

| Quantity at 11.09 MPa | Measured, baseline corrected | Abaqus range across three meshes |
| --- | ---: | ---: |
| Gauge 5 axial strain | 319 µε | 237–265 µε |
| Gauge 5 hoop strain | 1,813 µε | 1,231–1,258 µε |
| Gauge 10 axial strain | 151 µε | 117–131 µε |
| Gauge 10 hoop strain | 656 µε | 643–678 µε |

Across all seven pressure points, sound-wall hoop strain agreed within **4.5%**. At the patch center the model underpredicted hoop strain by **30.6–35.1%** across the meshes and pressure points. Axial strain was also underpredicted at both gauges. This physical comparison leaves the local strain response unvalidated. The modeled patch approximates the specimen's sparse thickness readings and fillet. The comparison does not establish the cause of the discrepancy. It covers the initial loading of a single-surface specimen. [Recorded results](fixtures/abaqus-part6/)

Generate the three decks from the project root. Run each in Abaqus from the output folder, then extract the gauge comparison with Abaqus Python. The example extracts mesh A.

```sh
python -m scripts.part6_dnv_test1 dnv-test1
cd dnv-test1
abaqus job=dnv_a input=dnv_a.inp interactive
cd ..
abaqus python scripts/part6_dnv_test1.py dnv-test1/dnv_a.odb --csv dnv-test1/dnv_a.csv
```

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
| Local metal loss | `part5_local_thin_area()`, `part5_section_from_profile()`, `part5_pressure_from_profile()`, `part5_pressure_from_loads()` |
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
| Brittle fracture | Pressure-only cylinder temperature envelope, ferritic Master Curve and uniform weld residual stress | Additional material and Charpy correlations and complete Level 3 fracture assessment |
| Corrosion and local metal loss | B31G Level 0/1, ILI grouping, grid-to-flaw extraction, and Part 5 Level 1/2 with wide-flaw checks, rectangular and stepped sections, biaxial bending, tabulated load paths, and Abaqus depth-grid models | Published irregular-section benchmarks and additional component geometries |
| Pitting | Part 6 chart screening, circumferential and longitudinal checks, localized vessel and straight-pipe assessments, non-overlap layers, calibrated depth-image detection, and Abaqus pressure models with analytical and mesh verification cases | Physical validation for localized overlapping pits and additional component geometries |
| Hydrogen-induced cracking | Part 7 planar grouping, automated circumferential assessment, SOHIC fracture handoff, through-wall clusters and isolated blister assessment | Independently validated combined Level 3 cases and cracked blister coverage |
| Out-of-roundness | Fourier reconstruction, Part 8 pressure-only cylindrical shell RSF, and Abaqus stress and mesh benchmarks | Axially varying profiles, external pressure, supplemental loads, and broader Level 3 assessment |
| Dents and gouges | Caliper curvature and strain, Part 12 pressure assessment, API 1183 restrained and unrestrained fatigue | Independent unrestrained shape case and publisher reconciliation of the Part 12 fatigue example |
| Bulges and nozzles | Conforming S4R geometry with smooth bulges and separated radial nozzles, checked in Abaqus/Standard | Intersecting features, nozzle assemblies, and assessment loads |
| Crack-like fracture | Part 9 FAD, Method A grid interpolation, longitudinal cylinder reference stress, Method C from solver history, and 3D middle and edge crack plates | Complete native Annex 9B/9C library, independent benchmarks for all geometries, and additional converged elastic–plastic models |
| Creep | Level 1 excursion screen, Level 2 material-dependent rupture and damage, and isothermal Abaqus Fortran export | User-subroutine solver integration and additional material and Level 3 methods |
| Fire damage | Hardness–strength conversion, fire-adjusted shell allowable and pressure, and nozzle reinforcement area checks | Heat exposure zone assignment, supplemental loads, and additional nozzle geometries |
| Fatigue | Batch S–N, Method C cycle limits from material curves, and Paris growth with changing depth and half-length, checked against measured crack shapes | Native derivation of remaining category inputs and a measured cycles-to-growth benchmark |
| Pipeline free span | Pinned statics and modes, scheduled multimode VIV, simultaneous modal-history fatigue, regular-wave fatigue, and compression-only seabed shoulders | Coupled in-line and cross-flow response, spectral waves, site-specific seabed laws, and field fatigue benchmarking |
| Tank shell | Original and WallScope design-sheet import, paired surveys, API 653 whole-course product-load thickness, location life and intervals, and governing assessment CSV with template consistency checks and recorded equipment confirmation | Verified edition basis, corrected equipment tag and verified maximum operating liquid level for the supplied workbook, plus separate evaluation of other tank load cases |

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
| Part 5 | PTB-14 Examples 5.3, 5.4 and 5.6, Codeware bore-side properties, stepped profiles checked by quadrature and an Abaqus run using published thickness readings, and nonlinear pressure bands compared with analytical roots |
| Part 6 | Published chart, stress and pit-couple cases, the full [localized inspection input](fixtures/ptb14-6-4-couples.csv), and the [two-surface inspection input](fixtures/ptb14-6-6-couples.csv). The two-surface test records the published layer-depth discrepancy separately. |
| Abaqus files | Mesh connectivity, overlapping-pit ligament, element surfaces, pressure and end thrust, symmetry, recorded solver histories, and interpolation and mismatch checks for physical-test comparisons |

To exercise the Gradio handlers and verify their downloadable files, install the UI dependencies and run:

```sh
python verify.py --ui
```

If you have the **unchanged original 2017/2020 workbook**, run the optional regression below. It checks the three course minima, 24 location records, and the equipment mismatch gate. You can combine this option with `--ui`. Forks can exercise the matched-equipment calculations with the included synthetic workbook.

```sh
python verify.py --original-workbook "path/to/original.xlsx"
```

### Validation results for supported routes

| Route | Benchmark result | Remaining evidence |
| --- | --- | --- |
| Single-edge crack, Abaqus | Mid-thickness contour 7 gave **456.0 MPa√mm** at 50 MPa remote tension, 2.8% below the analytical **469.15 MPa√mm**. At 190 MPa remote tension, contour 7 J moved from **17.00 to 17.31 N/mm** between the medium and fine meshes. Fine contours 6 and 7 differed by 0.87%. The corresponding Method C tension limits were **161.21 and 162.40 MPa**. Full and half models agreed through contour 3 at the same refinement. The coarse mesh returned a negative K on contour 7, so that contour is unusable on that mesh. [Mesh and contour data](fixtures/abaqus-edge-crack-convergence.csv) · [Fine load history](fixtures/abaqus-edge-crack-converged-j.csv) · [Elastic reference solution](https://pmc.ncbi.nlm.nih.gov/articles/PMC8304545/) | The convergence result covers this specimen, loading path and material model. Each additional elastic–plastic geometry needs its own benchmark. |
| Two-front fatigue growth | The 9% Ni steel specimen in NASA TP-1578 Figure 12 gave five comparison points. WallScope reproduced the measured depth-to-half-length ratio within **0.0482** and the published prediction within **0.0222**. The fixture starts from the first measured crack shape and uses the report's Appendix A geometry correction. [Digitized points](fixtures/two-front-growth-nasa-tp1578.csv) · [NASA report](https://ntrs.nasa.gov/api/citations/19800005257/downloads/19800005257.pdf#page=45) | The normalized loading and growth coefficients exercise the crack shape as depth increases. A measured cycle history and material growth-rate constants are still needed to validate absolute life. |
| HIC and blister geometry | PTB-14 Example 7.1 Area 4 reproduced the **0.885 in** equivalent wall and the hold for both fracture directions in charging service. Example 7.2 Blister B reproduced the **0.50 in** projection limit for a measured **0.30 in** projection. [PTB-14 example manual](https://www.asme.org/codes-standards/find-codes-standards/fitness-for-service-example-problem-manual/2023) | The published 487 psi HIC result includes supplemental loads. Combined SOHIC and overlapping through-wall indications still need independent collapse cases. |
| Unrestrained dent fatigue | One quadrant of Zhu's Table 1.4 reproduced three per-bin lives and total Miner damage **0.00373**, within **0.5%**, using published pressure-scaled shape factors and life coefficients. [Zhu, API RP 1183 verification study](https://doi.org/10.1016/j.ijpvp.2023.104969) | A full case needs the measured dent profile, all four quadrants and pressure history. The 747.3-cycle result obtained from the printed Part 12 Example 12.2 operands still differs from the printed 40,855 cycles. |
| Concurrent free-span fatigue | The one-plane modal-history route reproduced the ASTM E1049 Figure 6 rainflow ranges and counts when two modes shared the published signal. Miner damage was **0.001094** with the benchmark S–N curve. [ASTM cycle-counting practice](https://www.astm.org/e1049-85r23.html) | The count and damage calculation are checked. Physical VIV validation needs synchronized modal displacement and measured strain or fatigue data plus the applicable support conditions. [Instrumented Ormen Lange model tests](https://sintef.brage.unit.no/sintef-xmlui/bitstream/handle/11250/2637126/OMAE2019-95972_FSP_Final_Rev1.pdf?sequence=2) |
| Creep time-hardening law, Abaqus | The built-in law at 100 MPa gave **7.962143718 × 10⁻⁵** equivalent creep strain after 100 s. The closed-form solution was **7.962143411 × 10⁻⁵**. The largest error over the 29 nonzero frames was below **0.00001%**. [Recorded coupon samples](fixtures/abaqus-creep-coupon.csv) | Abaqus Learning Edition rejected the exported user routine. Running the same coupon with `user=creep_law.for` requires Abaqus/Standard with user-subroutine support and a compatible Fortran compiler. |

The numerical suite rechecks the recorded results on each run. To regenerate the Abaqus decks, run the commands below from the project root. The fracture script writes elastic and plastic decks at three refinement levels, including `edge_elastic_convergence_3.inp` and `edge_plastic_convergence_3.inp`. Run both in Abaqus/Standard before extracting fine-mesh contour 7. Run `creep_builtin.inp` before reading its output database. Use the same coupon with `creep_user.inp` and `user=creep_law.for` on an installation that supports user routines.

```sh
python -m scripts.dependent_benchmarks benchmark
python -m scripts.creep_benchmark benchmark
python -m scripts.dependent_benchmarks benchmark/edge_plastic_convergence_3.dat --read --elastic-dat benchmark/edge_elastic_convergence_3.dat --plastic-stress 190 --elastic-stress 50 --reference-at-max 211.111111111111 --contour 7
abaqus python scripts/creep_benchmark.py benchmark/creep_builtin.odb --read
```

The [checklist](CHECKLIST.md) also tracks the actual maximum liquid level for the tank workbook, a paired irregular-section and supplemental-load Part 5 example, and a measured localized opposing-pit plastic limit for Part 6.

### Troubleshooting

- A launch error on port `7860` usually means another WallScope session is running. Close the earlier instance and reopen the launcher.
- A rejected table often has a changed header, an unexpected unit, or a missing required value. Start with the header shown in the tab and compare the fixture for the same workflow.
- A withheld pressure or remaining-life field has a reason in the calculation status and often in the CSV. Resolve the missing input or applicability check before using the result.
- For Abaqus depth grids, use the solid mesh export for custom analysis settings or the closed-end pressure deck for the supported Riks workflow. [Solver workflow](#run-the-closed-end-depth-grid-model)

## Contributing a workflow

1. **Describe the engineering question.** Specify the inputs, units, applicability limits, and expected outputs. For a standards-based method, identify the edition and an independent worked case with an expected result.
2. **Start in the calculation layer.** For a row-based workflow, define its columns, output fields, sample rows, and chart column in `WORKFLOWS`. Implement the calculation in `evaluate_row()` or a dedicated engine function. A workflow that combines records, such as interacting pits, needs to evaluate the group before returning results.
3. **Connect the result to the UI.** Registry entries get a tab, table preview, and CSV export automatically. Check whether the default chart fits the result. Use a dedicated handler when the workflow needs a workbook, multiple inputs, or additional outputs.
4. **Check the result through both entry points.** Extend [verify.py](verify.py) with the expected numerical result and exercise relevant boundary cases. Run the sample through the tab and check the plotted and exported values against the engine output.
5. **Update the scope documentation.** Record the implemented behavior and any remaining limitations here and in [COVERAGE.md](COVERAGE.md), which users see inside the app.

## Reuse and licensing

This project snapshot contains no top-level license file. The FRACTA capture contains third-party material with separate provenance. Confirm the applicable permissions for the source and archived assets before redistributing a fork.

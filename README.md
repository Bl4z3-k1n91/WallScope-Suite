# WallScope Suite

WallScope is a local Python workbench for engineers reviewing wall-thickness measurements and inspection records from tanks, piping, and pressure vessels. You can bring in a thickness grid, compare two tank-shell surveys, or review a table of measured flaws. The workbench produces plots, summary values, and downloadable CSVs that let you trace a result back to a reading.

**Project status.** The current release has two dedicated analysis tabs and ten engineering input-review tabs. For example, the pitting tab calculates how much metal remains beneath a measured pit. Determining whether the equipment can remain in service requires a validated fitness-for-service (FFS) assessment. Developing those assessment engines and their reports is the next stage of the project.

[Run WallScope](#run-wallscope) · [Try a calculation](#try-a-calculation) · [Find the code](#how-the-code-fits-together) · [Explore the engine roadmap](#assessment-engine-roadmap) · [Contribute a workflow](#contributing-a-workflow)

## Run WallScope

Use Python **3.11–3.13**. Run commands from the directory containing `app.py`. If you downloaded a ZIP, extract the whole project first.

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
- **Time to required thickness** projects each location from the latest survey year using its paired loss rate and the saved course limit in `Remaining Life!E25:E27`. For a positive margin and positive rate, years equal margin divided by rate. A reading already at or below the limit shows zero time to threshold. An unavailable or nonpositive rate leaves a positive-margin projection blank. The CSV includes the source cell, equipment identity check, and reason for every blank. These are constant-rate scenarios. Use the Whole-course calculation tab for an independent product-load calculation. [API's published calculation basis, page 2](https://www.api.org/-/media/files/certification/icp/icp-certification-programs/653/2026%20files/march%202026_653_bok_final.pdf)

**Whole-course calculation** reads the template's welded design sheet (a). Select **Calculate whole-course thickness** to calculate each wetted course from the diameter, product specific gravity, course head, specified plate strengths, and joint efficiency. Enter a verified maximum liquid level in mm or leave it blank to reproduce the template's fill assumption (sum of the three active course heights). The design CSV records this choice. The method covers an existing welded shell under product loading with diameter up to 200 ft. A dry course receives a status only. Other loads, reconstructed tanks, and local thinning require separate evaluations.

The calculation uses the template's API 653 fourth-edition whole-course method (§4.3.3.1(a)). In US customary units the hydrostatic term is `2.6 × D × (H − 1) × G / (S × E)`. The engine applies the 0.1 in structural floor, reports any added corrosion allowance separately, and compares the sum with the cached result on the design sheet. It derives allowable stress from the declared material inputs and converts feet at 304.8 mm/ft. The saved design workbook may use different material entries or rounded conversions. [API 653 examination calculation reference, pp. 2–3](https://www.api.org/-/media/files/certification/icp/icp-certification-programs/653/2026%20files/march%202026_653_bok_final.pdf)

Where survey and design equipment identifiers agree, WallScope also evaluates individual survey locations against the recalculated structural minimum. For a positive measured loss rate and positive margin, the visual interval scenario is one quarter of the projected life, capped at 5 years. The shell ultrasonic interval scenario is one half, capped at 15 years. Unresolved inputs, nonpositive rates, and readings already at the threshold have explicit statuses. With differing or incomplete equipment identifiers, the design table remains available and the combined scenarios are withheld. These outputs describe individual locations. Establishing a tank-wide inspection schedule requires verification of the governing shell condition, rate, and applicable inspection rules. [Published tank inspection guidance](https://restservice.epri.com/publicdownload/000000003002003071/0/Product)

To launch directly into the Tank shell tab with a local workbook loaded, run `python app.py --tank-workbook "path/to/original.xlsx"` with the UI dependencies installed.

### Input formats and limits

| Input | Expected format | Limit |
| --- | --- | --- |
| Thickness grid | Rectangular, headerless CSV or TSV with nonnegative readings and blank cells for missing data | 250,000 cells |
| Engineering review table | CSV or TSV with the tab's displayed column names in the same order. Copy the built-in example to get the header and units. | 20,000 data rows. The preview displays the first 250 and the CSV includes all results. |
| Tank surveys | The template-specific XLSX layout described above | 10 MB workbook, 60 MB expanded |

CSV and TSV uploads use UTF-8 and may include a byte-order mark. Uploaded text files are limited to 5 MB. When both a file and pasted text are present, the file takes precedence.

## How the code fits together

| File | Responsibility |
| --- | --- |
| [engine.py](engine.py) | Standard-library calculation layer. Defines the workflow schemas, validates numeric input, parses tables and workbooks, and returns results. You can import it without installing the UI dependencies. |
| [app.py](app.py) | Builds the Gradio tabs, connects buttons to the calculation layer, renders Matplotlib charts, and writes downloadable CSVs. |
| [verify.py](verify.py) | Runs the bundled numerical examples. Includes an optional regression check for the original 2017/2020 tank workbook. |
| [requirements.txt](requirements.txt) and [Start-WallScope.cmd](Start-WallScope.cmd) | Declare the UI dependencies and bootstrap the Windows environment. |
| [COVERAGE.md](COVERAGE.md) | Supplies the scope table rendered in the application's **Assessment coverage** tab. |
| [FRACTA reference archive](fractaproject-archive/README.txt) | Documents the captured public interface used to study workflow scope. WallScope runs independently of the archive. |

**Follow a calculation through the code.** In the pitting example, `build()` creates the tab from `WORKFLOWS["pitting"]`. Clicking **Calculate** runs `workflow_handler("pitting")`, which reads the input and calls `review()`. The engine checks the header, validates each row, and calls `evaluate_row()` to calculate the ligament. The handler plots the positions and exports the returned rows. The grid and tank tabs have dedicated entry points, `grid_analysis()` and `tank_workbook()`, because their inputs have different shapes.

## Assessment engine roadmap

Use the [implementation checklist](IMPLEMENTATION_CHECKLIST.md) to track the current tank-shell milestone, outstanding validation, and the suggested build order for the remaining engines.

Each row represents a family of engineering methods. The middle column describes what you can use today. The last column identifies implementation work for a fork. Here, **FEA** means finite-element analysis, **FAD** means failure assessment diagram, and **ILI** means inline inspection.

| Engine family | Available in WallScope | Planned assessment work |
| --- | --- | --- |
| Brittle fracture | Operating temperature margin against a supplied minimum allowable temperature | Level 1–3 assessments, operating envelopes, weld residual stress, and fracture toughness from Master Curve or Charpy data |
| Corrosion and local metal loss | Thickness grids, loss maps, and line profiles | API 579 Part 5, ASME B31G Level 0/1, interacting defects in ILI batches, and single- and dual-surface FEA models |
| Pitting | Pit inventory, location plots, and estimated ligament | API 579 Part 6 Level 1/2, image-based detection, pit-pair interaction, and pit geometry for FEA |
| Hydrogen-induced cracking | Indication centers and dimensions | API 579 Parts 7 and 9, flaw grouping, FAD evaluation, and batch assessment |
| Out-of-roundness | Radial deviations from a supplied reference radius | Fourier analysis of measured profiles, bending stress, remaining strength, and Abaqus model generation |
| Dents and gouges | Dent depth relative to pipe diameter and estimated ligament beneath a gouge | Caliper-profile reconstruction, combined dent–gouge geometry, API 1183 screening and fatigue life, and API 579 Part 12 assessments |
| Bulges and nozzles | Radial survey and nozzle location register | Parametric shell and nozzle geometry, meshing, and Abaqus export |
| Crack-like fracture | Applied stress-intensity and reference-stress ratios using supplied material values | Seven Level 3 Method A crack geometries, Method C J-integral/FAD assessment, and 3D crack-model generation |
| Creep | Exposure fractions using supplied rupture times | Level 1/2 assessments, creep material models, and Level 3 Abaqus Fortran subroutine generation |
| Fire damage | Measured hardness change against a baseline | Hardness-to-strength conversion, allowable stress and pressure, and fire-damaged nozzle reinforcement checks |
| Fatigue | Cumulative usage from supplied applied and allowable cycle counts | Stress–life curves, crack growth, single-flaw and batch ILI evaluation, and Method C screening for pressure, thermal, and mechanical loads |
| Pipeline free span | Reference workflow in the archive only | Static span and buckling checks, modal response, vortex-induced vibration, fatigue damage, and pipe–seabed model generation |
| Tank shell | Paired surveys, whole-course product-load thickness, and conditional location life and external inspection intervals | Governing tank-wide assessment, other load cases, and independent engineering validation |

Several engines will need the same material properties, unit conversions, flaw geometry, and report generation. A future assessment report should preserve the input record IDs, units, method and edition, intermediate values, governing location, and any reason a result could not be calculated. For FEA workflows, distinguish generating a solver input file from running the solver and verifying its results. Module licensing, if a fork needs it, belongs in the application layer.

### Using the FRACTA reference

The archive captures the public interface of FRACTA Assessment, including its 103 top-level and nested tabs. Use it to answer questions such as *which inputs does this workflow request?* and *which plots does it present?* The server-side calculations, licensed runtime functions, and reports generated on submission remain outside the capture. WallScope's numerical methods need their own implementation, a specified standards edition, and independent benchmark cases.

For a quick lookup, open the [tab inventory](fractaproject-archive/tabs.txt) or [searchable interface text](fractaproject-archive/content.md). To browse the captured interface locally, open the [offline reader](fractaproject-archive/index.html) in a browser. The [interface configuration](fractaproject-archive/interface.json) records field defaults and choices. The [manifest](fractaproject-archive/manifest.json) records retrieved files and unavailable URLs.

## Verification

Run the following from the project root with a supported Python interpreter. The calculation checks use only the standard library.

```sh
python verify.py
```

A successful run prints `Inspection calculations passed verification.` It checks the grid example and representative outputs for all ten table workflows. These checks cover sample arithmetic and output shape. Standards-based acceptance decisions require method-specific validation.

If you have the **unchanged original 2017/2020 workbook**, also run the fixture check. It checks all three course minima and expects 24 location records, of which 16 have unresolved earlier zeros and eight are paired.

```sh
python verify.py --original-workbook "path/to/original.xlsx"
```

## Contributing a workflow

1. **Describe the engineering question.** Specify the inputs, units, applicability limits, and expected outputs. For a standards-based method, identify the edition and an independent worked case with an expected result.
2. **Start in the calculation layer.** For a row-based workflow, define its columns, output fields, sample rows, and chart column in `WORKFLOWS`. Implement the calculation in `evaluate_row()` or a dedicated engine function. A workflow that combines records, such as interacting pits, needs to evaluate the group before returning results.
3. **Connect the result to the UI.** Registry entries get a tab, table preview, and CSV export automatically. Check whether the default chart fits the result. Use a dedicated handler when the workflow needs a workbook, multiple inputs, or additional outputs.
4. **Check the result through both entry points.** Extend [verify.py](verify.py) with the expected numerical result and exercise relevant boundary cases. Run the sample through the tab and check the plotted and exported values against the engine output.
5. **Update the scope documentation.** Record the implemented behavior and any remaining limitations here and in [COVERAGE.md](COVERAGE.md), which users see inside the app.

## Reuse and licensing

This project snapshot contains no top-level license file. The FRACTA capture contains third-party material with separate provenance. Confirm the applicable permissions for the source and archived assets before redistributing a fork.

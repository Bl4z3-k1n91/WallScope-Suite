# WallScope engine implementation checklist

**Tank-shell milestone.** The supported whole-course workflow now imports the original template, checks equipment identity, and reports a governing measured-location scenario where the survey basis supports one. The supplied workbook still needs an asset-record check.

A checked item records the specific capability or check described. Engineering validation has its own checkbox. The [engine roadmap](README.md#assessment-engine-roadmap) describes the scope of all 13 engine families.

## 0. Fix before relying on current results

An engineering review on 2026-11-29 checked the formulas against independent implementations. Tank t_min (US-unit form), the API 653 Table 4.1 stress factors and interval rules, B31G Original and Modified across all three z regimes, the Part 5 Level 1 Folias polynomial and screening limits, the Part 6 Q factor, Rwt and section properties, and the von Mises plane-stress check all matched.

- [x] **Part 5 Level 2 subsection search (fixed 2026-11-29).** `_part5_weakest_window()` evaluated only subsections centered on a reading and widened equally on both sides, which overstated the RSF (0.7204 instead of 0.6866 on one profile). It now evaluates every subsection between half-station endpoints, so its minimum is a lower bound on any coarser subdivision. It matches an independent exhaustive search on 1,000 random profiles, PTB-14 Example 5.4 is unchanged, and the failing profile is in `verify.py`. A 501-station profile takes about 1.5 s. Still confirm the subsection definition against API 579-1 §5.4.3.2.
- [x] **Part 6 weight+thermal factor (2026-11-29).** Parts 5 and 6 share the criterion σe ≤ Hf·Sa/RSFa (Eqns 5.35 and 6.30 in the [published Codeware example report](https://www.codeware.com/prospects/rayong/API-579-Parts-5-6-and-9.pdf)). The Part 6 check used Hf = 1.67 with no source. Both now use `HF_PRIMARY_PLUS_SECONDARY = 3.0`, the ASME primary-plus-secondary limit of 3S. This **relaxes** the Part 6 weight+thermal check. Confirm Hf's definition in the API 579-1 (2021) nomenclature with a licensed copy.
- [ ] **Source the straight-pipe wide-flaw limit.** The Part 5 piping route withholds results when the longitudinal MAWP exceeds 0.385·S·E. No public source was found (2026-11-29). B31.3 and API 579 Annex 2C need licensed copies. Kept as is because it only withholds results.
- [ ] **Benchmark the wide-flaw routes independently.** The vessel and piping circumferential checks in `verify.py` recompute the engine's own equations. Add a published worked case for each.
- [x] **Local copy merged (2026-11-29).** This repository now carries `abaqus-benchmark/`, `reviews/`, `STANDARDS.md`, the template-layout fixture, template-consistency warnings, the workbook's own t_min beside WallScope's, the recorded same-equipment confirmation, and the Table 4.1 stress-factor and supplied-workbook checks. Treat this repository as the working copy.
- [x] **UI checks on a supported interpreter.** `verify.py --ui` passed on Python 3.13.17 with Gradio 5.49.1 in the project `.venv` (2026-11-29).

## 1. Finish the tank-shell milestone

### Implemented and checked

- [x] Import both survey years, pair readings by shell course and compass position, and preserve raw zeros and missing readings.
- [x] Report each course's measured minimum and location alongside the workbook's saved minimum and the difference.
- [x] Recalculate wetted whole-course structural thickness for the supported three-course welded-shell template. Export the fill assumption, material strengths, weld efficiency, allowable stress, and corrosion allowance. (`tank_design()`, `tank_thickness()`)
- [x] Calculate location-level time to a thickness threshold and handle missing readings, nonpositive loss rates, and locations already at the threshold. (`tank_assessment()`)
- [x] Calculate conditional external visual and ultrasonic interval scenarios. Withhold combined design-and-survey results when equipment identifiers differ or are incomplete.
- [x] Exercise the Tank shell UI and CSV exports (`verify.py --ui`). Run the hand-worked thickness case and boundary checks (`verify.py`). The original 2017/2020 workbook regression is kept in `verify.py --original-workbook`. It needs that workbook, which is not in this project.
- [x] **Development:** Add a synthetic matched-equipment workbook with known expected outputs ([fixtures/synthetic-matched-tank.xlsx](fixtures/synthetic-matched-tank.xlsx)). The same file is tested through import, calculation, and CSV export. It includes a positive loss rate, a below-threshold reading, an unresolved earlier zero, a missing latest reading, and a dry course.

- [x] Import the original template design sheet and record its liquid-level basis, material inputs, weld efficiencies, equipment name and number, and cached required thicknesses.
- [x] Benchmark the supported calculation using courses 1 and 2 from a published tank inspection. Compare minimum thickness, remaining life, and interval caps. Record the course 3 discrepancy in the [README](README.md#compare-tank-shell-surveys).
- [x] Select the governing measured location from paired rates and margins. Verify incomplete coverage, a below-threshold location, and a case where the thinnest reading and highest loss rate are at different locations.
- [x] Export the governing location, interval type, survey year, assumptions, and the reason for any withheld result. Record which load cases require separate evaluation.

- [x] **Template consistency:** Flag a tank height that differs from the course heights and calculation-block strengths that differ from the design table. Export the template's own formula t_min beside WallScope's. Tested with [fixtures/synthetic-template-tank.xlsx](fixtures/synthetic-template-tank.xlsx) and the supplied workbook. Findings are recorded in [reviews/supplied-workbook-4241TK1070.md](reviews/supplied-workbook-4241TK1070.md).
- [x] **Equipment gate with recorded confirmation:** A reviewer can combine records whose identifiers differ by entering the evidence reference. The gate text, both IDs, and the evidence are exported with each location row.
- [x] **Stress factors:** The product-load factors reproduce API 653 Table 4.1 rows within the table's 100 lbf/in² rounding. Three rows are kept in `verify.py`. At T = 80,000 lbf/in² the 550 MPa tensile cap puts S about 0.3% under the table, and that case is recorded in the test.

### Still open

- [ ] **Supplied workbook:** Establish from asset records whether Thickener No. 1 and Thickener No. 2 refer to the same equipment and verify the maximum liquid level. The template currently assumes 7,657 mm from the sum of the modeled course heights.
- [x] Tank status text, design and location CSVs, and the governing summary carry an `edition_basis` field (`TANK_EDITION_BASIS`, currently *Not confirmed*), checked in `verify.py --ui`.
- [ ] **Edition basis (partly done 2026-11-29):** The current edition is API 653 5th Ed. with Addenda 1–4 and Errata 1–2. The [2003 text published by Public.Resource.Org](https://law.resource.org/pub/us/cfr/ibr/002/api.653.2003.pdf) matches the engine's 4.3.3.1(a) equation and H definition, the Table 4.1 product factors, the 80,000 lbf/in² cap, the 0.1 in minimum, the 200 ft limit, and the 6.3.2.1 and 6.3.3.2 intervals, and `TANK_EDITION_BASIS` now reads *Partly confirmed*. Still open with a licensed 5th-edition copy: the SI equation and SI Table 4.1, the 550 MPa cap, the 2.5 mm minimum, and any changes in Addenda 1–4. Then replace *Partly confirmed*.
- [x] **Course count:** Design records take 1 to 20 courses (`TANK_MAX_COURSES`). The three-course survey combines with a taller design, and a design missing a surveyed course is rejected. Checked with a hand-worked five-course case in `verify.py`. The original template importer stays three-course because that is its layout.

## 2. Build the next independent methods

**Corrosion and local metal loss: in progress.** ASME B31G original and modified Level 1, the original-method allowable length (Level 0 basis), and ILI batch grouping at X·t interaction run in the app. Level 1 results match B31G-2023 Appendix A Examples 1–3. Broader validation remains open.

- [x] B31G original and modified (0.85dL) Level 1 failure pressure, safe pressure, ERF, and sizing allowances. (`b31g_flaw()`)
- [x] Original-method allowable longitudinal extent, calculated at the actual diameter. (`b31g_allowable_length()`)
- [x] ILI batch: X·t interaction grouping across the circumferential 0 position, group assessment, layout and acceptance plots, and CSV exports. (`ili_batch()`)
- [x] Compare both Level 1 methods with B31G-2023 Appendix A Examples 1–3, including the interaction cutoff.
- [x] Add offline [corrosion fixtures](fixtures/b31g/README.md) and check both long-flaw branches against selected published burst-test predictions. Preserve measured burst pressures for comparison and verify the out-of-scope depth case.
- [x] Import a user-supplied B31G Level 0 table for the applicable pipe-size range. Apply conservative row and column selection and export the lookup. Verify against Section 3 table cells.
- [x] Extract a B31G Level 1 flaw from a user-selected thickness grid window and export its axial minimum-thickness profile with source coordinates.
- [x] API 579-1/ASME FFS-1 (2021) Part 5 Level 1 and Level 2 for one smooth local thin area in an internally pressurized cylindrical shell. Verify the calculation and report against PTB-14-2023 Examples 5.6 and 5.4.
- [x] Part 5 wider flaws in eligible thin ASME VIII-1 cylindrical vessels under internal pressure. Check pressure reduction and unchanged-pressure cases.
- [x] Part 5 Level 2 acceptance checks for supplied combined stresses at Points A and B. Verify a published weight load case and the CSV export.
- [x] Derive Part 5 combined stresses and solve the feasible pressure range from fixed section actions and verified section properties. Compare a published load case and test a pressure reduction and infeasible cases.
- [ ] Derive flaw-section properties from inspection profiles. Extend the Part 5 assessment to pressure-dependent loads and other flaw shapes and geometries. Add further wide-flaw benchmarks.
- [ ] Single- and dual-surface FEA: write Abaqus `.inp` input decks from a thickness grid. Running and checking the solver stays with the user.
- [x] **Pitting:** Implement Part 6 Level 1 chart-based screening and the Level 2 circumferential assessment for manually entered pit couples in widespread single-surface pitting. Check worked examples and exports.
- [x] **Pitting extensions:** Check supplied Level 2 longitudinal stresses. Suggest pit couples from measured coordinates. Assess localized single-surface vessel pitting by equivalent wall and calculate the Level 3 layered factor for verified non-overlapping two-surface pits.
- [x] Derive Part 6 longitudinal stresses and non-overlap layer inputs, add localized straight piping, and benchmark all couples in Examples 6.4 and 6.6. Record the discrepancy between inspection and layer data in Example 6.6.
- [x] Screen registered opposing pit footprints and export an Abaqus solid mesh from registered inside and outside depth grids.
- [ ] Import the overlapping-pit mesh into Abaqus, verify loading and mesh convergence, and benchmark a Level 3 collapse pressure. Add image-based detection.
- [x] **Out-of-roundness Abaqus export:** Generate an S4R shell deck from measured radii and verify the geometry, connectivity, and download.
- [x] **Abaqus round-cylinder benchmark (coarse):** A 756-node deck from `abaqus_shell_deck()` (R 500 mm, t 10 mm, 2,000 mm high, 1 MPa) ran in Abaqus Learning Edition 2026 on 2026-11-29: radial growth 0.12457 mm (expected 0.125, −0.35%), maximum principal and Mises stress 49.83 MPa (expected 50, −0.34%). See [abaqus-benchmark](abaqus-benchmark/README.md).
- [x] **Ovalized-cylinder benchmark:** A 972-node deck from `abaqus_shell_deck()` (R 500 + 5 cos 2θ mm, t 25 mm, 24 m, 0.1 MPa) ran in Abaqus Learning Edition 2026 on 2026-11-29. Mid-height hoop bending is 1.40% below the ring solution with pressure stiffening, and membrane 0.27% below. See [abaqus-benchmark](abaqus-benchmark/README.md#ovalized-cylinder).
- [ ] **Out-of-roundness assessment:** Run the medium and fine round-cylinder decks and a finer ovalized mesh on a full licence. Check bending near the clamped base and free top. Implement the remaining-strength assessment and compare Fourier reconstruction to a known shape.
- [ ] **Bulges and nozzles:** Generate a shell with localized bulges and multiple nozzles. Check dimensions against the inputs and verify that the exported `.inp` imports into Abaqus.
- [ ] **Brittle fracture:** Implement temperature screening and operating envelopes, then add fracture-toughness and weld residual-stress calculations for the advanced assessments.
- [ ] **Creep:** Implement material-dependent rupture and damage calculations for Levels 1 and 2. Verify a material case before adding the Level 3 solver subroutine.
- [ ] **Fire damage:** Implement hardness-to-strength conversion with a documented material range, then allowable stress, pressure, and nozzle reinforcement checks.

## 3. Build methods that share calculations

- [ ] **Crack-like fracture:** Implement a reusable crack-geometry and failure assessment diagram (FAD) calculation. Benchmark each of the seven Method A geometries, then add Method C and 3D crack-model generation.
- [ ] **Hydrogen-induced cracking:** Implement Part 7 indication grouping and interaction. Connect the Part 9 branch to the verified fracture calculation, then test a multi-flaw ILI batch.
- [ ] **Fatigue:** Implement stress–life curves and load-cycle screening. Reuse the fracture calculation for crack growth, then verify single-flaw, batch ILI, and Method C cases.
- [ ] **Dents and gouges:** Implement caliper reconstruction and separate and combined flaw geometry. Add API 1183 and Part 12 methods, reusing fatigue calculations where the method calls for them.
- [ ] **Pipeline free span:** Implement static response and modal checks, then vortex-induced vibration and fatigue accumulation. Verify the pipe–seabed model export against the selected benchmark.

## 4. Verify each new engine before marking it complete

- [ ] Record the question the engine answers, the method and edition, units, required material inputs, and applicability limits.
- [ ] Run an independently sourced worked case through the engine. Compare intermediate values as well as the final result.
- [ ] Test a boundary case and an unsupported or incomplete input. Confirm that the report explains any withheld result.
- [ ] Run the case through the normal UI and exported report. Check that record IDs, governing inputs, units, and results survive the round trip.
- [ ] Update the [README](README.md), [in-app coverage table](COVERAGE.md), and this checklist when the verified scope changes.

# WallScope engine implementation checklist

**Tank-shell milestone.** The supported whole-course workflow now imports the original template, checks equipment identity, and reports a governing measured-location scenario where the survey basis supports one. The supplied workbook still needs an asset-record check.

A checked item records the specific capability or check described. Engineering validation has its own checkbox. The [engine roadmap](README.md#assessment-engine-roadmap) describes the scope of all 13 engine families.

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

### Still open

- [ ] **Supplied workbook:** Establish from asset records whether Thickener No. 1 and Thickener No. 2 refer to the same equipment and verify the maximum liquid level. The template currently assumes 7,657 mm from the sum of the modeled course heights.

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
- [ ] **Out-of-roundness assessment:** Run the Abaqus deck on a licensed installation, benchmark stress and mesh convergence, and implement the remaining-strength assessment. Compare Fourier reconstruction to a known shape.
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

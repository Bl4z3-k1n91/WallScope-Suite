# WallScope engine implementation checklist

**Current milestone — tank shell.** The whole-course thickness calculation runs in the app. The next development task is to add a small, shareable workbook with matching equipment identifiers so a fresh fork can exercise the full calculation and export path. Separately, the supplied workbook needs an equipment-record check before its design and survey can be combined.

A checked item records the specific capability or check described. Engineering validation has its own checkbox. The [engine roadmap](README.md#assessment-engine-roadmap) describes the scope of all 13 engine families.

## 1. Finish the tank-shell milestone

### Implemented and checked

- [x] Import both survey years, pair readings by shell course and compass position, and preserve raw zeros and missing readings.
- [x] Report each course's measured minimum and location alongside the workbook's saved minimum and the difference.
- [x] Recalculate wetted whole-course structural thickness for the supported three-course welded-shell template. Export the fill assumption, material strengths, weld efficiency, allowable stress, and corrosion allowance.
- [x] Calculate location-level time to a thickness threshold and handle missing readings, nonpositive loss rates, and locations already at the threshold.
- [x] Calculate conditional external visual and ultrasonic interval scenarios. Withhold combined design-and-survey results when equipment identifiers differ or are incomplete.
- [x] Exercise the Tank shell UI and CSV exports. Run the hand-worked thickness case, boundary checks, and the original 2017/2020 workbook regression. See [verify.py](verify.py).

### Still open

- [ ] **Development:** Add a synthetic matched-equipment workbook with known expected outputs. Test the same file through import, calculation, and CSV export. Include a positive loss rate, a below-threshold reading, an unresolved earlier zero, and a dry course.
- [ ] **Supplied workbook:** Establish from asset records whether the design sheet (“Thickener No. 2”) and survey (“Thickener No. 1”) refer to the same equipment. Record the evidence and verify the maximum liquid level. The template currently assumes 7,657 mm from the sum of course heights.
- [ ] **Engineering validation:** Benchmark the supported product-load method against an independently reviewed case for the applicable API 653 edition. Record inputs, applicability, expected results, tolerances, and discrepancies.
- [ ] **Tank-wide assessment:** Define how to select a governing thickness and corrosion rate when survey coverage is incomplete. Test a case where the thinnest point and the fastest loss occur at different locations.
- [ ] **Inspection report:** Once the governing basis is verified, report the controlling course and location, interval type, inspection date basis, and unresolved conditions. Document which additional load cases need separate evaluation.

## 2. Build the next independent methods

**Suggested next engine — corrosion and local metal loss.** The existing thickness grids, profiles, and CSV exports provide a working input path. An ASME B31G Level 0 lookup with an independent benchmark is a small first deliverable. It can proceed while tank-specific records are being reconciled.

- [ ] **Corrosion and local metal loss:** Implement B31G Levels 0 and 1 and API 579 Part 5. Then add interacting-defect grouping for inline inspection (ILI) and single- and dual-surface finite-element analysis (FEA) inputs.
- [ ] **Pitting:** Start from measured pits. Implement Part 6 Level 1 and manual Level 2 pit-pair assessment before adding image detection, automated interaction analysis, and FEA geometry.
- [ ] **Out-of-roundness:** Reconstruct a measured shell profile, verify the Fourier representation against a known shape, then calculate bending stress and remaining strength and export the modeled geometry.
- [ ] **Bulges and nozzles:** Generate a shell with localized bulges and multiple nozzles. Check dimensions against the inputs and verify that the exported model imports into the target solver.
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

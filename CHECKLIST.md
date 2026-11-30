# WallScope engine implementation checklist

**Tank-shell milestone.** The supported whole-course workflow imports the original template, checks equipment identity, and reports a governing measured-location scenario where the survey basis supports one. The supplied workbook still needs a confirmed maximum operating liquid level and a corrected equipment label.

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

- [x] **Supplied workbook:** Confirm that the Thickener No. 1 and Thickener No. 2 mismatch is a labeling error. The unchanged source file still exercises the identity gate in the regression.
- [ ] **Supplied workbook:** Record the correct tag in the working copy and verify the maximum operating liquid level against the tank record. The template assumes 7,657 mm from the sum of the modeled course heights.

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
- [x] Derive Table 5.4 section properties from the measured circumferential profile of one inside-surface cylindrical flaw represented by a rectangle. Solve the fixed-load pressure range for bending about x and check the section geometry, stress factors, and downloadable report against the Codeware case. [Reproduce the example](README.md#reproduce-the-inside-surface-section-example)
- [x] Extend the Part 5 rectangular profile calculation to outside-surface flaws, biaxial bending and actions that vary linearly with pressure. Check the 2021 thermal factor and representative supplemental-load stresses against PTB-14-2023 Example 5.3.
- [x] Export single- and dual-surface Abaqus meshes and closed-end pressure models from a registered depth grid in Part 5.
- [x] Calculate Part 5 stepped irregular sections on either face, including product of inertia and eccentric pressure thrust. Verify the geometry and combined stress extrema against independent quadrature. Use assessor-supplied stress and torsion factors for the irregular section.
- [x] Solve nonlinear Part 5 load paths from tabulated pressure knots. Verify disjoint bands and the intersection across multiple cases against analytical roots.
- [x] Check the Part 5 irregular-section solver on a published measured wall profile, Lu and Wang (2020), Table 2, M6. Compare section properties and elastic stress extrema against an independently run Abaqus model. [Benchmark and assumptions](README.md#verify-the-irregular-section-on-a-published-profile)
- [x] Check eccentric bore thrust and combined stresses under Codeware's published pressure and weight loads. Verify both axial stress extrema of the stepped profile against a load-controlled Abaqus section model and independent numerical integration. [Benchmark and assumptions](README.md#verify-the-irregular-section-on-a-published-profile)
- [ ] Obtain a third-party irregular-section assessment that reports its own supplemental-load stresses and factors. Codeware reports the stresses for a bounding rectangle.
- [x] **Pitting:** Implement Part 6 Level 1 chart-based screening and the Level 2 circumferential assessment for manually entered pit couples in widespread single-surface pitting. Check worked examples and exports.
- [x] **Pitting extensions:** Check supplied Level 2 longitudinal stresses. Suggest pit couples from measured coordinates. Assess localized single-surface vessel pitting by equivalent wall and calculate the Level 3 layered factor for verified non-overlapping two-surface pits.
- [x] Derive Part 6 longitudinal stresses and non-overlap layer inputs, add localized straight piping, and benchmark all couples in Examples 6.4 and 6.6. Record the discrepancy between inspection and layer data in Example 6.6.
- [x] Screen registered opposing pit footprints and export an Abaqus solid mesh from registered inside and outside depth grids.
- [x] Run Part 6 closed-end pressure decks for a sound cylinder and an opposing-pit grid in Abaqus/Standard. Compare global and local mesh refinements, check the sound-cylinder pressure and end thrust, and export the Riks histories.
- [x] Verify the Abaqus pressure model against an independent analytical limit for uniform overlapping wall loss. Use symmetric local refinement to compare the localized synthetic pit traces within a documented displacement band.
- [x] Check the localized opposing-pit model against a displacement-controlled solution, verify two fine `C3D8I` meshes and report the `C3D8` stiffness sensitivity. Offer both formulations in the Level 3 pressure export. [Solver comparisons](README.md#verify-the-overlapping-pit-model-and-analytical-limit)
- [x] Detect pit candidates from calibrated PNG and TIFF depth maps. Export the footprint, peak depth, and candidates with complete scan coverage.
- [x] Compare Abaqus and physical-test traces at common radial displacements and export the percentage errors. Check interpolation and a failed comparison.
- [x] Compare a complete Abaqus pressure band with a supplied independent plastic-limit value and verify the report against the uniform annulus benchmark.
- [x] Run the pressure model against published DNV Test 1 strain readings. Record the 30.6–35.1% underprediction of hoop strain at the center of the single-surface patch across three meshes. [Measured comparison](README.md#compare-the-pressure-model-with-measured-single-surface-strains)
- [ ] Resolve the local strain discrepancy with a more detailed reconstruction and mesh of the single-surface DNV specimen.
- [ ] Validate the Level 3 model against a localized opposing-pit specimen with registered two-face geometry, material and end-loading data, and a measured pressure–displacement trace or independently established limit load. [Candidate physical test](README.md#compare-with-a-physical-opposing-pit-test)
- [x] **Out-of-roundness Abaqus export:** Generate an S4R shell deck from measured radii and verify the geometry, connectivity, and download.
- [x] **Out-of-roundness:** Implement Fourier reconstruction and the Part 8 pressure-only cylindrical shell calculation. Check the published survey and a known oval shape. Run circular and oval Abaqus models and verify oval bending over three meshes.
- [x] **Bulges and nozzles:** Generate a conforming shell mesh with localized bulges and separated radial nozzles. Verify dimensions and shared edges and run the Abaqus/Standard input processor and data check.
- [x] **Brittle fracture:** Calculate cylindrical-shell temperature screens and pressure envelopes using a qualified reduction curve. Calculate ferritic Master Curve toughness and a qualified uniform weld residual stress. Check PTB-14 temperature and residual-stress results.
- [x] **Creep:** Implement a Level 1 short-excursion cylinder screen and the Level 2 Larson–Miller rupture and cumulative damage calculations using a qualified material fit. Export an isothermal time-hardening Fortran routine. Run the equivalent built-in law on a constant-stress Abaqus coupon and verify all 29 nonzero frames against the closed-form strain. [Validation results](README.md#validation-results-for-supported-routes)
- [ ] **Creep solver integration:** Compile and run the exported `CREEP` subroutine on Abaqus/Standard with user-subroutine support. The installed Learning Edition rejects the `user=` option.
- [x] **Fire damage:** Check a qualified hardness–strength curve, calculate Part 11 allowable stress and pressure-only shell capacity, and apply fire-adjusted strength ratios to verified nozzle area contributions. Check PTB-14 results and the printed pressure discrepancy.

## 3. Build methods that share calculations

- [x] **Crack-like fracture:** Implement the shared Part 9 FAD, Method A evaluation from verified geometry coefficients, and Method C evaluation from solver histories. Run the generated 3D elastic middle-crack plate in Abaqus.
- [x] **Hydrogen-induced cracking:** Group inspection indications and calculate the longitudinal Part 7 response. Use the shared FAD for both crack directions when required, and require the verified circumferential limit and damage-control basis before reporting a combined pressure.
- [x] **Fatigue:** Implement S–N batches and Method C cycle damage from supplied limits. Integrate constant-factor Paris crack growth with the shared fracture limit and verify a published first increment.
- [x] **Dents and gouges:** Reconstruct caliper bending strains. Assess plain dents, dressed gouges, and a supported dent–gouge combination. Verify four-quadrant fatigue for the API 1183 deep restrained route.
- [x] **Pipeline free span:** Implement pinned-span static response, buckling and modes, plus single-mode VIV fatigue with supplied response and S–N curves. Run pinned and spring-supported Abaqus decks.
- [x] **Fracture extension:** Add source-tagged Method A geometry interpolation, deepest-point KCSCCE2 weight factors, the Annex 9C longitudinal cylinder membrane solution, and single-edge elastic–plastic Abaqus decks. Check PTB-14 Examples 9.5–9.7, run two mesh sizes, and pass a solver-derived J history through Method C.
- [x] **Hydrogen extension:** Derive equivalent Part 5 circumferential geometry and pressure limits per HIC group. Route SOHIC and interacting through-wall indications and screen eligible isolated blisters.
- [x] **Fatigue extension:** Integrate crack depth and half-length with changing geometry factors. Derive the full-pressure-cycle stress basis and cycle limits from a supplied material curve. Support the other categories with qualified stress and range inputs.
- [x] **Dent extension:** Add shallow restrained, unrestrained and transition-band estimates using qualified pressure-bin coefficients. Check the shallow restrained Annex A.4 example and quantify the Part 12 Example 12.2 discrepancy.
- [x] **Free-span extension:** Add multimode exposure, simultaneous one-plane modal histories, and regular-wave fatigue. Reproduce a published VIV amplitude comparison and run Abaqus compression-only shoulder preload and lift-off.
- [x] **Single-edge crack:** Run three Abaqus mesh levels and compare elastic K to the analytical reference. Check elastic–plastic J and Method C sensitivity to mesh and contour choice for the benchmark plate.
- [x] **Hydrogen geometry:** Verify the equivalent HIC wall and the uncracked vented-blister projection limit against PTB-14 Examples 7.1 and 7.2.
- [x] **Growing-crack shape:** Benchmark the two-front integration against the measured NASA TP-1578 Figure 12 crack shape at five depths.
- [x] **Unrestrained dent:** Reproduce three pressure-bin lives and Miner damage for one published quadrant using supplied pressure-scaled shape factors.
- [x] **Simultaneous-mode fatigue:** Reproduce published ASTM E1049 rainflow counts through the modal-history route, then check Miner damage independently.
- [ ] Validate cracked cylinder and other elastic–plastic geometries, with convergence for each. The complete native Annex 9B/9C library is a separate scope extension.
- [ ] Validate combined SOHIC and through-wall collapse models against independent cases. Cracked blister assessment is a separate scope extension.
- [ ] Verify absolute life for the two-front growth route using measured cycles, loading and growth-rate constants. Native input derivation for the other Method C categories is a separate scope extension.
- [ ] Verify the Part 12 Example 12.2 cycle-life correction with the publisher. Validate the full unrestrained dent path from a measured profile and pressure history through all four quadrants.
- [ ] Validate simultaneous-mode VIV fatigue and site-specific seabed behavior against synchronized physical response and strain or fatigue data. Spectral waves and coupled in-line and cross-flow response are separate scope extensions.

## 4. Verify each new engine before marking it complete

- [ ] Record the question the engine answers, the method and edition, units, required material inputs, and applicability limits.
- [ ] Run an independently sourced worked case through the engine. Compare intermediate values as well as the final result.
- [ ] Test a boundary case and an unsupported or incomplete input. Confirm that the report explains any withheld result.
- [ ] Run the case through the normal UI and exported report. Check that record IDs, governing inputs, units, and results survive the round trip.
- [ ] Update the [README](README.md), [in-app coverage table](COVERAGE.md), and this checklist when the verified scope changes.

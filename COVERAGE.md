## Assessment coverage

This release runs locally and processes inspection data. The right column tracks engineering assessment and FEA workflows still needed for FRACTA parity.

| Area | Available here | Still needed |
|---|---|---|
| Brittle fracture | Temperature margin from supplied MAT | Levels 1–3, operating envelopes, Master Curve/Charpy, weld residual stress |
| Thickness and corrosion | Thickness grids, B31G Level 1 and printed Level 0 table import, ILI grouping, and grid-to-flaw extraction. Part 5 covers wider flaws in eligible thin ASME VIII-1 vessels and calculates a Level 2 pressure envelope from fixed section loads and verified section properties. | Automated flaw-section properties, broader benchmarks, pressure-dependent loading and other flaw geometries |
| Pitting | Chart screening, circumferential and calculated longitudinal stress checks, localized vessels and straight pipe, derived non-overlap layers, opposing-footprint screening, and 3D Abaqus mesh export. | Overlapping-pit collapse and mesh convergence benchmarks, other geometries, and image detection |
| HIC | Indication dimensions and location plot | Part 7/9 flaw grouping, FAD, engineering batch assessment |
| Out-of-roundness | Radial survey and Abaqus/Standard S4R input deck with uniform internal pressure. Abaqus benchmarks: round cylinder within 0.35%, ovalized-cylinder hoop bending within 1.4% | Fourier reconstruction, bending near restraints, finer-mesh convergence and remaining strength assessment |
| Dent and gouge | Geometry and ligament review | API 1183 and Part 12 methods, caliper interpolation, combined geometry, Abaqus material cards |
| Bulge and nozzle | Radial survey and nozzle register | Parametric meshing, 3D geometry and Abaqus export |
| Fracture | Ratios from supplied loads and material values | Seven Method A geometries, Method C J-integral/FAD, Abaqus crack generator |
| Creep | Exposure fractions using supplied rupture times | Code-based Levels 1–3, material models and Fortran subroutine generation |
| Fire damage | Baseline hardness comparison | Allowable stress, maximum pressure, hardness conversion and nozzle reinforcement |
| Fatigue | Cumulative usage from supplied cycle counts | S–N data, crack-growth and batch ILI evaluation, Method C load cases |
| Tank shell | Original and WallScope design-sheet import, paired surveys, whole-course product-load thickness, visual and UT interval scenarios, equipment check with recorded confirmation, template consistency warnings, and governing assessment CSV. Checked against two published courses. | Reconcile the original workbook equipment records, confirm the API 653 edition basis, verify the asset assessment basis, and evaluate additional load cases separately |

Code-based acceptance methods need the applicable standards editions and independent benchmark cases before use.

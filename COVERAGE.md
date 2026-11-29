## Assessment coverage

This release runs locally and processes inspection data. The right column tracks engineering assessment and FEA workflows still needed for FRACTA parity.

| Area | Available here | Still needed |
|---|---|---|
| Brittle fracture | Temperature margin from supplied MAT | Levels 1–3, operating envelopes, Master Curve/Charpy, weld residual stress |
| Thickness and corrosion | Grids, profiles, loss maps, and CSV export | API 579 Part 5, ASME B31G screening and batch interaction, single- and dual-surface FEA |
| Pitting | Measured pit geometry and ligament review | Part 6 Level 1/2, image detection, pit interaction and FEA |
| HIC | Indication dimensions and location plot | Part 7/9 flaw grouping, FAD, engineering batch assessment |
| Out-of-roundness | Radial deviation survey | Fourier, bending stress and remaining strength calculations, Abaqus generation |
| Dent and gouge | Geometry and ligament review | API 1183 and Part 12 methods, caliper interpolation, combined geometry, Abaqus material cards |
| Bulge and nozzle | Radial survey and nozzle register | Parametric meshing, 3D geometry and Abaqus export |
| Fracture | Ratios from supplied loads and material values | Seven Method A geometries, Method C J-integral/FAD, Abaqus crack generator |
| Creep | Exposure fractions using supplied rupture times | Code-based Levels 1–3, material models and Fortran subroutine generation |
| Fire damage | Baseline hardness comparison | Allowable stress, maximum pressure, hardness conversion and nozzle reinforcement |
| Fatigue | Cumulative usage from supplied cycle counts | S–N data, crack-growth and batch ILI evaluation, Method C load cases |
| Tank shell | Paired surveys, welded whole-course product-load thickness, saved-value reconciliation, and conditional location life and external inspection intervals | Governing tank-wide assessment, other load cases, and independent engineering validation |

Code-based acceptance methods need the applicable standards editions and independent benchmark cases before use.

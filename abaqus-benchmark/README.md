# Abaqus benchmark: round cylinder under internal pressure

This is the first check of WallScope's Abaqus export (**Out-of-roundness → Export to Abaqus**). A perfectly round, open-ended cylinder under internal pressure has a closed-form membrane answer away from the clamped base, so the deck can be checked before it is trusted on a measured survey.

| Input | Value |
| --- | --- |
| Midsurface radius R | 500 mm |
| Wall t | 10 mm |
| Height | 2,000 mm, clamped base, open top |
| E, ν | 200,000 MPa, 0.3 |
| Internal pressure p | 1 MPa |

**Expected at mid-height (1,000 mm):** hoop stress p R / t = **50 MPa**, axial stress 0, radial growth p R² / (E t) = **0.125 mm**. The base disturbance decays within about 200 mm, and the free top edge carries no disturbance for an open-ended cylinder.

## Decks

| File | Mesh | Nodes | Runs in |
| --- | --- | --- | --- |
| `round-cylinder-coarse.inp` | 20 axial × 36 around (10°) | 756 | Learning Edition or full licence |
| `round-cylinder-medium.inp` | 40 × 72 (5°) | 2,952 | Full licence only |
| `round-cylinder-fine.inp` | 80 × 144 (2.5°) | 11,664 | Full licence only |

The Abaqus Learning Edition is limited to 1,000 nodes and its licence does not allow commercial use. Use it to learn and check the export, not to assess client equipment.

`make_round_cylinder.py` rebuilds the decks with WallScope's own `abaqus_shell_deck()`.

## Run

From a command prompt in this folder:

```bat
abaqus job=round-cylinder-coarse input=round-cylinder-coarse.inp interactive
abaqus python check_round_cylinder.py round-cylinder-coarse.odb
```

The checker prints radial growth, maximum principal stress, and Mises stress at mid-height against the expected values and passes within 2%. In pure hoop tension the maximum principal and Mises stresses both equal the hoop stress, so the result does not depend on the shell's local axes. Repeat for the medium and fine decks if your licence allows, and record whether the error shrinks.

## Abaqus result

The coarse deck ran unchanged in Abaqus Learning Edition 2026 on 2026-11-29, and `check_round_cylinder.py` passed.

| Quantity at mid-height | Abaqus S4R, coarse | Thin-shell formula | Error |
| --- | --- | --- | --- |
| Radial growth | 0.12457 mm | 0.125 mm | −0.35% |
| Maximum principal stress | 49.83 MPa | 50 MPa | −0.34% |
| Mises stress | 49.83 MPa | 50 MPa | −0.34% |

The stress range across the 144 mid-height elements is 49.824 to 49.845 MPa. The medium and fine decks need a full licence.

## CalculiX cross-check

The same three decks were run unchanged in the open-source CalculiX 2.21 solver, which reads Abaqus input. CalculiX expands S4R shells into thin solids and applies the pressure on the inner face (r = 495 mm), so its exact reference is the thick-walled Lamé solution rather than the thin-shell formula.

| Mesh | Radial growth (mm) | Hoop stress (MPa) |
| --- | --- | --- |
| Coarse | 0.12409 | 49.137 |
| Medium | 0.12410 | 49.421 |
| Fine | 0.12410 | 49.492 |
| Lamé, pressure on r = 495 mm | 0.12411 | 49.498 |
| Thin-shell formula | 0.125 | 50 |

The fine mesh matches Lamé to within 0.01% and the hoop stress converges toward it. This confirms the deck's geometry, base restraint, load direction, and load magnitude. Abaqus S4R is a true shell with the pressure on the midsurface, so it should land nearer the thin-shell values.

## Ovalized cylinder

`make_oval_cylinder.py` writes `oval-cylinder.inp`: midsurface radius 500 + 5 cos 2θ mm (D_max − D_min = 20 mm), wall 25 mm, 24,000 mm high, 0.1 MPa, 36 × 27 = 972 nodes, so it runs in the Learning Edition. Away from the ends the shell bends like a long ring. The hoop force acting on the oval shape gives a surface hoop bending stress of 6 p R w₀ / (t² (1 + α)) with pressure stiffening α = p R³ / (3D), D = E t³ / 12(1 − ν²) (Timoshenko, ring with an n = 2 imperfection). Here α = 0.0146 and the peak is 2.3656 MPa, so σ_b/σ_m ≈ 1.5 (D_max − D_min)/t.

```bat
abaqus job=oval-cylinder input=oval-cylinder.inp interactive
abaqus python check_oval_cylinder.py oval-cylinder.odb
```

Result in Abaqus Learning Edition 2026 on 2026-11-29, for the 8 elements at mid-height whose centroids are at 85°, 95°, 265° and 275°, each compared at its own centroid angle:

| Quantity | Abaqus S4R | Ring solution | Error |
| --- | --- | --- | --- |
| Hoop bending stress | 2.2969 MPa | 2.3296 MPa | −1.40% |
| Hoop membrane stress | 1.9749 MPa | 1.9803 MPa | −0.27% |

The clamped base holds the oval shape, and its effect decays over meters rather than the ~200 mm of the round case. On a 6 m cylinder the mid-height bending was still 13% below the ring value. At 24 m it is level within about 1% from 8 m to 22 m, which is where the check reads it. A finer circumferential mesh needs a full licence.

## What this does not cover

- Bending stress near the clamped base and at the free top edge, and its mesh convergence.
- An irregular measured survey, where the linear interpolation of radius between stations matters.
- Mesh convergence of bending stresses near the clamped base.
- The remaining-strength assessment.

Those are the next items in [CHECKLIST.md](../CHECKLIST.md).

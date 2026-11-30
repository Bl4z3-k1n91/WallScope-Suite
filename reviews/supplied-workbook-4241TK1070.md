# Review: Template API 650 - 653 Tank Shell Evaluation (4241TK1070)

Reviewed 29 November 2026 with WallScope's template importer. WallScope reads the equipment identity as `number | name`. The workbook itself is not stored in this project. Run `python verify.py --original-workbook <path>` to repeat the checks.

## What the workbook contains

| Item | Value | Cell |
| --- | --- | --- |
| Equipment number | 4241TK1070 (both sheets) | C4 |
| Equipment name | *Tailings Thickener No. 1* on Remaining Life; *Tailings Thickener No. 2* on the t_min sheets | G4, H4 |
| Diameter | 37,420 mm | E11 |
| Tank height | 8,575 mm | E12 |
| Course heights | 1,780 / 2,897 / 2,980 mm (sum 7,657 mm); course 4 = 0 | B15:B18 |
| Material | AS 3678:250, Y 250 MPa, T 410 MPa | D8:I10 |
| Specific gravity | 2 | D13 |
| Joint efficiency | 1.0 | B56, E56, B69 |
| Corrosion allowance | 0 mm on sheet (a); 2 mm on sheet (b) | E10 |
| Surveys | 2017 and 2020; 16 of 24 earlier readings are zero | Remaining Life A36:G57 |

## Minimum thickness: WallScope against the template

WallScope uses the API 653 SI form, `t_min = 4.9 D (H − 0.3) G / (S E)`, with fill to the top of course 3 (7,657 mm), as the template does.

| Course | H (m) | S (MPa) | WallScope t_min (mm) | Template t_min (mm) | Difference |
| --- | --- | --- | --- | --- | --- |
| 1 | 7.657 | 175.89 (0.429T) | 15.339 | 15.312 | +0.18% |
| 2 | 5.877 | 175.89 (0.429T) | 11.628 | 11.605 | +0.20% |
| 3 | 2.980 | 193.52 (0.472T) | 5.079 | 5.064 | +0.30% |

Recomputing the template's US-customary equation with 304.8 mm per foot gives 15.332, 11.620, and 5.071 mm. About 0.13% of the difference therefore comes from the template's mm/305 conversion, which slightly understates t_min. The rest comes from the rounded constants in the SI and US forms of the equation.

## Findings

**Edition.** The workbook cites a superseded edition. The t_min sheets reference API 653, 4th edition (2009). The current edition is the 5th (November 2014) with Addenda 1–4 (Addendum 4: July 2025) and Errata 1–2 (see [STANDARDS.md](../STANDARDS.md)). Re-check its equation, Table 4.1, and the interval rules against the current edition before relying on them.

1. **Equipment identity is unresolved.** The equipment numbers match, but the names differ (No. 1 and No. 2). WallScope withholds the combined remaining-life and interval results until the identity is confirmed from asset records and the evidence is recorded.
2. **Maximum liquid level is not stated.** The template takes H from the sum of course heights (7,657 mm), but the tank height is 8,575 mm. A 918 mm gap means a missing course, a wrong course height, or a wrong tank height. If the true liquid level is higher, t_min rises.
3. **Yield strength is entered as the tensile value in the calculation blocks.** B54, E54, and B67 hold 59,465.5 lbf/in² (410 MPa) where the design table gives Y = 250 MPa (36,260 lbf/in²). With these strengths the tensile term governs every course, so the stresses and t_min do not change. A plate grade where yield governs would be wrong.
4. **Stress factors in two blocks do not match Table 4.1.** The course 3 block uses `MIN(0.8Y, 0.472T)` instead of 0.88Y, and the course 4 block uses 0.429T instead of 0.472T. Neither changes today's results: course 3 is governed by 0.472T, and course 4 has zero height.
5. **Inspection intervals are not capped.** *Strake Inspection Interval* (B25:B27) is RCA/(4N) with no 5-year cap, giving 11.6, 40.9, and 4.0 years. API 653 limits the external visual interval to the lesser of 5 years and RCA/(4N), and the UT interval to the lesser of 15 years and RCA/(2N).
6. **Long-term rate divisor is hard-coded.** B20:B22 divide by 21 years, but construction (1998) to the second inspection (2020) is 22 years. This overstates the long-term rates by about 5%.
7. **Strake 1 minimum is a typed constant.** B14 is `=18.54`. The 2020 survey minimum is 19.19 mm (West), and no 2017 or 2020 reading is 18.54 mm. Confirm whether 18.54 mm comes from another survey.
8. **Remaining life uses typed t_min values.** B31:B33 use 15.31, 11.61, and 5 mm. Strake 3 uses 5 mm where its t_min is 5.06 mm, which is slightly unconservative.
9. **Sheet (b) is not a locally thinned area evaluation.** It is labelled 4.3.3.1(b) but repeats the whole-course calculation with a 2 mm corrosion allowance added. A locally thinned area evaluation takes H from the lowest point of the area.

## What WallScope shows if identity is confirmed

Using only paired 2017–2020 readings, course 1 West is the only location with a material positive rate: 19.80 → 19.19 mm, or 0.203 mm/yr. Its RCA is 3.85 mm, giving an external visual scenario of 4.7 years and a UT scenario of 9.5 years. Course 3 South-West (9.82 mm, RCA 4.74 mm) has no paired rate because its 2017 reading is zero, so it is shown with the 5-year unknown-rate scenario. The template's long-term rate for strake 3 (0.294 mm/yr) would give an external visual interval of 4.0 years and a UT interval of 8.1 years. Choosing the governing rate is still open in [CHECKLIST.md](../CHECKLIST.md).

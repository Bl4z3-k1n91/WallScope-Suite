# B31G corrosion fixtures

Run `python verify.py` from the repository root to check these fixtures offline. Install the application requirements and add `--ui` to check the Gradio handlers and CSV exports.

## Two pits from B31G-2023 Appendix A

`appendix-a-expected.csv` records the inputs and published failure stresses from Table A-4-1, Examples 1–3. The tests derive failure pressure, safe pressure, and estimated repair factor from the rounded source stresses and compare with a relative tolerance of 0.01%. [ASME B31G-2023 contents](https://www.asme.org/getmedia/6587a6cf-437c-4426-8d33-0ff00a5bbdbc/B31G_2023_ToC.pdf) · [Table A-4-1](https://studylib.net/doc/28482662/asme-b31g-2023-1)

Upload `ili-separate.csv` or `ili-interacting.csv` under **Corrosion · ASME B31G → ILI batch with interaction**. Use 24 in diameter, 0.313 in wall, 52,000 psi SMYS, 976 psi operating pressure, safety factor 1.39, and interaction multiplier 3. Leave optional caps and allowances blank. Both pits use the same circumferential interval to reproduce axial interaction. Their axial gaps are 1.0 in and 0.9 in, on either side of the 0.939 in cutoff.

## Published burst comparisons

`kiefner-burst-subset.csv` contains seven selected tests from Table 1 of the Kiefner report hosted by PHMSA. It covers both long-flaw branches, the regime between their cutoffs, a prediction above the measured burst, and a test outside WallScope's 80% depth limit. This is a selected regression set. [Kiefner report, Section 8, Table 1](https://primis.phmsa.dot.gov/rd/FileGet/323/Projno89_FinalRpt_11_Section_8_KiefnerRpt.pdf)

The test passes the reported yield and wall values to the pressure model for comparison with the report, with the optional tensile cap unset. This reproduces the research calculation basis. Use the appropriate specified material properties for a field assessment. The measured burst pressures are independent observations. The regression checks agreement with the report's rounded model outputs within 1 psi and records whether the prediction is above or below the observation. Test 1's Modified prediction is 1,642 psi against a measured 1,623 psi. Test 62 exceeds 80% depth and the app withholds its predicted pressure.

## Synthetic thickness grid

Upload `thickness-grid.csv` under **Single flaw → Evaluate from a thickness grid**. Use US customary units, 0.375 in nominal wall, 4 in station spacing, rows 1–2, and columns 1–4. The expected depth is 0.150 in, the bounding length is 12 in, and the deepest station is row 2, column 3.

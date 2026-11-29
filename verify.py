"""Verify the inspection engine with examples and, optionally, the original workbook and the UI.

python verify.py                                    calculation checks (standard library only)
python verify.py --ui                               also drive the Gradio handlers and check CSV exports
python verify.py --original-workbook path.xlsx      also run the 2017/2020 workbook regression
"""

import argparse
import csv
import math
from pathlib import Path

from engine import (B31G_METHODS, WORKFLOWS, abaqus_shell_deck, b31g_allowable_length, b31g_failure_stress, b31g_flaw, b31g_grid_profile, grid_analysis,
                    PART5_ACTION_COLUMNS, PART5_LOAD_COLUMNS, PART6_ACTION_COLUMNS, PART6_COUPLE_COLUMNS,
                    b31g_printed_lookup, ili_batch, part5_combined_stress_check, part5_local_thin_area, part5_pressure_from_loads,
                    part6_abaqus_pit_mesh, part6_detect_overlap, part6_layered_rsf, part6_layers_from_couples,
                    part6_longitudinal_check, part6_pair_nearest,
                    part6_stresses_from_loads, part6_widespread, review, tank_assessment, tank_design, tank_design_from_workbook,
                    tank_external_intervals, tank_governing_summary, tank_survey_equipment_id, tank_thickness,
                    tank_workbook)

HERE = Path(__file__).resolve().parent
SYNTHETIC = HERE / "fixtures" / "synthetic-matched-tank.xlsx"
TEMPLATE = HERE / "fixtures" / "synthetic-template-tank.xlsx"
B31G_FIXTURES = HERE / "fixtures" / "b31g"
COURSES = ("course,height_mm,yield_mpa,tensile_mpa,joint_efficiency,corrosion_allowance_mm\n"
           "1,2500,250,400,0.85,1.5\n2,2500,250,400,0.85,1.5\n3,2500,250,400,0.85,1.5")
ZERO = "Leave zero interpretation unresolved"
ROUNDNESS_CASE = ",".join(WORKFLOWS["roundness"].columns) + "\n" + WORKFLOWS["roundness"].sample
PART5_LEVEL1 = ("SI (mm, MPa)", 2449.4, 29.5, 3.2, 3.2, 250, 1520, 1, 1, 2.3095, 2.068, .9, 16, 191)
PART5_LEVEL2 = ("US customary (in, psi)", 60, 1, 0, 0, 20, 72, 1, 1, 571.8954, 570, .9)
PART5_PROFILE = "position,thickness\n" + "\n".join(
    f"{2 * i},{t}" for i, t in enumerate((1, .90, .85, .70, .45, .30, .40, .65, .85, .90, 1)))
PART6_LEVEL1 = ("SI (mm, MPa)", "Piping", 156.275, 7, 1, "Opposite sides", 10.1219, 2, .9)
PART6_LEVEL2 = ("SI (mm, MPa)", "Vessel", 1000, 11.98, .03, "Same side", 3.2514, 1.2, .9)
PART6_COUPLES = ",".join(PART6_COUPLE_COLUMNS) + "\n" + """1,127,30,2.54,2.54,5.08,2.54
2,76.2,45,5.08,5.08,2.54,2.54
3,50.8,20,3.18,3.18,3.3,3.56
4,127,25,3.81,3.81,2.54,1.27
5,101.6,115,1.52,1.52,1.27,1.52
6,76.2,30,0.51,0.51,0.76,0.51
7,152.4,270,4.57,4.57,3.56,3.05
8,177.8,90,4.06,4.06,3.3,2.79"""


def close(actual, expected, tol=1e-6):
    assert actual is not None and math.isclose(actual, expected, rel_tol=tol, abs_tol=1e-9), (actual, expected)


def raises(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError(f"{function.__name__}{args!r} should have been rejected")


def verify_examples():
    _, result = grid_analysis("12,,10\n8,0,9", 12)
    assert result["measured"] == 5
    assert result["minimum"] == 0
    assert result["mean"] == 7.8
    examples = {"brittle": 10, "pitting": 10, "hic": 10, "roundness": 0, "dent": 2,
                "bulge": 12, "fracture": .25, "creep": .05, "fire": -25, "fatigue": .02}
    for key, spec in WORKFLOWS.items():
        rows, _ = review(key, ",".join(spec.columns) + "\n" + spec.sample)
        assert all(len(row) == len(spec.outputs) for row in rows), key
        assert math.isclose(rows[0][spec.chart_column], examples[key]), key


def verify_tank_thickness():
    """Hand-worked case: D = 20 m, G = 1.0, three 2,500 mm courses, Y = 250 MPa, T = 400 MPa, E = 0.85.

    Fill to top (7.5 m) because the liquid level is left blank.
      Course 1: S = min(0.80*250, 0.429*400) = 171.6 MPa; H = 7.5 m
                t = 4.9*20*(7.5-0.3)*1.0/(171.6*0.85) = 705.6/145.86 = 4.837515 mm
      Course 2: H = 5.0 m; t = 4.9*20*4.7/145.86 = 460.6/145.86 = 3.157823 mm
      Course 3: S = min(0.88*250, 0.472*400) = 188.8 MPa; H = 2.5 m
                t = 4.9*20*2.2/(188.8*0.85) = 215.6/160.48 = 1.343470 mm -> 2.5 mm minimum
    """
    design = tank_design("T-1", 20, 1.0, None, COURSES)
    assert design["liquid_level_assumed"] and design["liquid_level_mm"] == 7500
    rows = tank_thickness(design)
    for row, (stress, calc, t_min, floor) in zip(rows, [(171.6, 4.837515, 4.837515, False),
                                                        (171.6, 3.157823, 3.157823, False),
                                                        (188.8, 1.343470, 2.5, True)]):
        close(row[7], stress)
        close(row[11], calc, 1e-6)
        close(row[12], t_min, 1e-6)
        assert row[13] is floor
    # Boundary: a level exactly at the top of course 2 leaves course 3 dry.
    dry = tank_thickness(tank_design("T-1", 20, 1.0, 5000, COURSES))
    assert dry[2][4].startswith("Dry") and dry[2][12] == 2.5
    # Boundary: head between 0 and 0.3 m is wetted but the formula gives zero.
    shallow = tank_thickness(tank_design("T-1", 20, 1.0, 5200, COURSES))
    assert shallow[2][4] == "Wetted" and shallow[2][11] == 0 and shallow[2][12] == 2.5
    raises(tank_design, "T-1", 20, 1.0, 7600, COURSES)                    # above shell height
    raises(tank_design, "T-1", 20, 1.0, None, COURSES.replace("0.85", "1.2", 1))   # E > 1
    raises(tank_design, "T-1", 20, 1.0, None, COURSES.replace("250,400", "450,400", 1))  # T < Y
    raises(tank_design, "T-1", 0, 1.0, None, COURSES)                                # zero diameter
    # Five 2,500 mm courses filled to 12.5 m. Courses 1-2 use S = 171.6 MPa and courses 3-5 use 188.8 MPa:
    #   4.9*20*(12.5-0.3)/(171.6*0.85) = 8.196901, 4.9*20*9.7/145.86 = 6.517208,
    #   4.9*20*7.2/(188.8*0.85) = 4.396810, 4.9*20*4.7/160.48 = 2.870140, 4.9*20*2.2/160.48 = 1.343470 -> 2.5
    five = COURSES + "".join(f"\n{course},2500,250,400,0.85,1.5" for course in (4, 5))
    rows = tank_thickness(tank_design("T-5", 20, 1.0, None, five))
    for row, (stress, t_min) in zip(rows, ((171.6, 8.196901), (171.6, 6.517208), (188.8, 4.396810),
                                           (188.8, 2.870140), (188.8, 2.5)), strict=True):
        close(row[7], stress)
        close(row[12], t_min, 1e-6)
    one = tank_thickness(tank_design("T-1", 20, 1.0, None, COURSES.split("\n2,")[0]))
    close(one[0][11], 4.9 * 20 * 2.2 / (171.6 * 0.85), 1e-9)                    # single course keeps the 0.80Y basis
    assert one[0][12] == 2.5
    # The three-course survey combines with a taller design record. A design missing a surveyed course is rejected.
    history, _, _ = tank_workbook(SYNTHETIC, ZERO)
    survey_id = tank_survey_equipment_id(SYNTHETIC)
    _, locations, _ = tank_assessment(history, tank_design(survey_id, 20, 1.0, None, five), survey_id)
    assert len(locations) == 24 and {row[3] for row in locations if row[0] == 3} == {rows[2][12]}
    raises(tank_assessment, history, tank_design(survey_id, 20, 1.0, None, COURSES.rsplit("\n", 1)[0]), survey_id)
    raises(tank_design, "T-1", 20, 1.0, None, COURSES.split("\n1,")[0])             # no courses
    raises(tank_design, "T-1", 20, 1.0, None, COURSES.replace("\n3,", "\n4,"))      # numbering gap
    raises(tank_design, "T-1", 20, 1.0, None, COURSES.split("\n")[0] + "".join(
        f"\n{course},500,250,400,0.85,0" for course in range(1, 22)))                # 21 courses
    # Product stress factors against rows of API 653 Table 4.1 (lbf/in², table rounded to 100).
    psi = 145.0377
    for y, t, lower, upper in ((30000, 55000, 23600, 26000), (36000, 58000, 24900, 27400),
                               (38000, 70000, 30000, 33000)):
        rows = tank_thickness(tank_design("T", 20, 1, None, COURSES.replace("250,400", f"{y / psi},{t / psi}")))
        assert all(abs(row[7] * psi - limit) <= 50 for row, limit in zip(rows, (lower, lower, upper)))
    # A537 Class 2 (T = 80,000 lbf/in²) sits on the tensile cap. WallScope caps T at 550 MPa, 0.3% below
    # 80,000 lbf/in² (551.6 MPa), so S falls about 100 lbf/in² under the table. Confirm the SI cap in the edition used.
    rows = tank_thickness(tank_design("T", 20, 1, None, COURSES.replace("250,400", f"{60000 / psi},{80000 / psi}")))
    assert all(0 < limit - row[7] * psi < 0.005 * limit for row, limit in zip(rows, (34300, 34300, 37800)))
    assert "capped at 550 MPa" in rows[0][8]


def verify_template_layout():
    """Template-layout design sheet: the hand-worked case above, fill to the top assumed, IDs from labels."""
    design = tank_design_from_workbook(TEMPLATE)
    assert design["source"].startswith("API 653 - tmin") and design["warnings"] == []
    assert design["equipment_id"] == tank_survey_equipment_id(TEMPLATE) == "ST-02 | Synthetic Template Tank"
    assert design["liquid_level_assumed"] and design["liquid_level_mm"] == 7500
    rows = tank_thickness(design)
    for row, expected, saved in zip(rows, (4.837515, 3.157823, 2.5), design["saved_limits"]):
        close(row[12], expected, 1e-6)
        assert abs(row[11] - design["reference_t_min"][row[0]]) < 1e-5     # unfloored formula value
        close(saved, row[11] + 1.5, 1e-6)                                  # template adds CA to its saved limit
    history, _, _ = tank_workbook(TEMPLATE, ZERO)
    assert tank_assessment(history, design, tank_survey_equipment_id(TEMPLATE))[1] is not None
    # A recorded confirmation combines mismatched records and is carried in the gate text.
    _, locations, gate = tank_assessment(history, design, "ST-02 | Other Name", "Asset register 2024-031")
    assert locations is not None and gate.startswith("Combined on recorded confirmation") and "2024-031" in gate
    assert tank_assessment(history, design, "ST-02 | Other Name", "  ")[1] is None   # blank evidence is not evidence


def verify_synthetic_workbook():
    history, _, summary = tank_workbook(SYNTHETIC, ZERO)
    assert [(row[1], row[2]) for row in summary] == [(3.0, "South-East"), (7.5, "South"), (5.7, "South-East")]
    assert len(history) == 24
    assert sum(row[-1] == "Earlier zero requires review" for row in history) == 1
    assert sum(row[-1] == "Missing reading" for row in history) == 1
    assert sum(row[-1] == "Paired" for row in history) == 22
    design = tank_design_from_workbook(SYNTHETIC)
    survey_id = tank_survey_equipment_id(SYNTHETIC)
    assert survey_id == design["equipment_id"] == "Synthetic Tank ST-01"
    assert design["liquid_level_mm"] == 5000 and not design["liquid_level_assumed"]
    courses, locations, gate = tank_assessment(history, design, survey_id)
    assert gate.startswith("Combined")
    close(courses[0][12], 3.157823, 1e-6)                    # 460.6 / 145.86
    assert courses[1][12] == 2.5 and courses[1][13]           # 1.478 mm calculated, minimum governs
    assert courses[2][4].startswith("Dry") and courses[2][12] == 2.5
    by = {(row[0], row[1]): row for row in locations}
    north = by[1, "North"]                                     # 10.0 -> 9.0 over 5 years
    close(north[4], 0.2)
    close(north[5], 9.0 - 3.157823, 1e-6)
    close(north[6], (9.0 - 3.157823) / 0.2, 1e-6)              # 29.21 years
    close(north[7], 5.0)                                       # RCA/(4N) = 7.30 > 5
    close(north[8], (9.0 - 3.157823) / 0.4, 1e-6)              # RCA/(2N) = 14.61 < 15
    below = by[1, "South-East"]                                # 3.0 mm is below 3.158 mm
    assert below[6] == 0 and below[7] is None and below[8] is None and below[9].startswith("At or below")
    zero = by[2, "North"]                                      # unresolved earlier zero
    assert zero[4] is None and zero[8] == 5.0 and "earlier zero" in zero[9]
    missing = by[3, "North-West"]
    assert missing[2] is None and missing[9] == "No latest reading"
    flat = by[1, "East"]
    assert flat[6] is None and flat[8] == 5.0 and flat[9].startswith("Nonpositive")
    # The gate withholds combined results for a different or missing equipment identifier.
    assert tank_assessment(history, design, "Synthetic Tank ST-02")[1] is None
    assert tank_assessment(history, design, "")[1] is None
    assert tank_assessment(history, design, "  synthetic   tank st-01 ")[1] is not None
    governing = tank_governing_summary(history, locations, gate, True)
    assert governing["governing_position"] == "South-East"
    assert governing["remaining_life_years"] == 0 and governing["shell_ut_years"] is None

    # Set complete comparisons with the highest rate and thinnest reading at different locations.
    complete = [row.copy() for row in history]
    for row in complete:
        latest = {"North": 8, "East": 6}.get(row[1], 9) if row[0] == 1 else 9
        rate = {"North": .4, "East": .1}.get(row[1], .1) if row[0] == 1 else .1
        row[4:6], row[7:] = [latest + rate * (row[3] - row[2]), latest], [rate, "Paired"]
    _, combined, gate = tank_assessment(complete, design, survey_id)
    governing = tank_governing_summary(complete, combined, gate, True)
    assert governing["governing_position"] == "North" and governing["governing_course"] == 1
    life = (8 - courses[0][12]) / .4
    close(governing["remaining_life_years"], life)
    close(governing["external_visual_years"], life / 4)
    close(governing["shell_ut_years"], life / 2)
    assert tank_governing_summary(complete, combined, gate)["shell_ut_years"] is None
    complete[0][7] = None
    _, incomplete, gate = tank_assessment(complete, design, survey_id)
    withheld = tank_governing_summary(complete, incomplete, gate, True)
    assert withheld["unavailable_positive_rate"] == 1 and withheld["shell_ut_years"] is None
    assert tank_governing_summary(complete, None, "Identifier mismatch", True)["status"] == "Identifier mismatch"


def verify_tank_published_case():
    """McGuire AFB Tank 2109, February 2018 inspection, Appendix A, lower two courses."""
    # Published results are in US units, while WallScope uses the rounded SI form and SI floor.
    psi_to_mpa = 0.006894757293168
    strengths = f"{30_000 * psi_to_mpa},{55_000 * psi_to_mpa}"
    table = COURSES.splitlines()[0] + "\n" + "\n".join(
        f"{i},{height_ft * 304.8},{strengths},.85,0" for i, height_ft in enumerate((7.25, 7.5, 25), 1))
    design = tank_design("2109", 45 * .3048, .84, 39.5 * 304.8, table)
    rows = tank_thickness(design)
    for row, expected in zip(rows[:2], (.18862313, .15310319), strict=True):
        assert abs(row[12] / 25.4 - expected) < .0001
    # The report lists 0.100 in for course 3, but its stated head and equation give about 0.106 in.
    # Check the floor at the published course 4 head instead.
    floor_design = tank_design("2109", 45 * .3048, .84, (14.75 + 17.25) * 304.8, table)
    assert tank_thickness(floor_design)[2][12] == 2.5
    for course, (previous, latest, threshold, expected_life) in enumerate(
            ((.312, .283, .18862313, 208), (.25, .235, .15310319, 349)), 1):
        rate = (previous - latest) * 25.4 / 64
        life = (latest - threshold) * 25.4 / rate
        assert round(life) == expected_life
        assert tank_external_intervals(life) == (5, 15), course


def verify_b31g():
    """D = 24 in, t = 0.375 in, d = 0.15 in, L = 12 in, SMYS = 52 ksi, P_o = 976 psi, SF = 1.39.

    z = 144/9 = 16; d/t = 0.4.
    Original: S_flow = 57,200; M = sqrt(13.8) = 3.714835
              S_F = 57,200*(0.733333)/(1 - 0.266667/3.714835) = 45,190.7 psi; P_F = 2*S_F*0.375/24 = 1,412.21 psi
    Modified: S_flow = 62,000; M = sqrt(1 + 10.04 - 0.864) = 3.189984
              S_F = 62,000*0.66/(1 - 0.34/3.189984) = 45,801.6 psi; P_F = 1,431.30 psi
    Level 0 basis: B = sqrt((0.4/0.29)^2 - 1) = 0.949998; L = 1.12*0.95*sqrt(9) = 3.192 in
    """
    result = b31g_flaw(24, .375, .15, 12, 52000, None, None, 976, 1.39, "US customary (in, psi)")
    original, modified = result["level1"]
    close(original[3], 16)
    close(original[4], math.sqrt(13.8))
    close(original[6], 45190.7, 1e-5)
    close(original[7], 1412.21, 1e-5)
    assert original[12] == "Meets method criterion"            # 1412.21/1.39 = 1016.0 >= 976
    close(modified[4], 3.189984, 1e-6)
    close(modified[6], 45801.6, 1e-5)
    close(modified[7], 1431.30, 1e-5)
    close(result["level0_allowable"], 3.192, 1e-5)
    assert result["level0"] == "Exceeds allowable length"
    # Limits and continuity
    assert b31g_allowable_length(0.05, 24, .375) == math.inf and b31g_allowable_length(0.85, 24, .375) is None
    close(b31g_allowable_length(0.175, 24, .375), 1.12 * 4 * 3, 2e-3)  # B -> 4 at d/t = 0.175
    _, m_low, _ = b31g_failure_stress(B31G_METHODS[1], .4, math.sqrt(50 * 9) - 1e-9, 24, .375, 1)
    _, m_high, _ = b31g_failure_stress(B31G_METHODS[1], .4, math.sqrt(50 * 9) + 1e-9, 24, .375, 1)
    assert abs(m_low - m_high) / m_high < 0.002
    _, _, intact = b31g_failure_stress(B31G_METHODS[0], 0, 5, 24, .375, 57200)
    close(intact, 57200)
    assert b31g_flaw(24, .375, .32, 12, 52000, None, None, 976, 1.39, "US customary (in, psi)")["level1"][0][12] \
        .startswith("Outside")                                   # d/t = 0.853
    raises(b31g_flaw, 24, .375, .4, 12, 52000, None, None, 976, 1.39, "US customary (in, psi)")
    # Uncertainty is added to depth (fraction of t) and length.
    widened = b31g_flaw(24, .375, .15, 12, 52000, None, None, 976, 1.39, "US customary (in, psi)", .1, 1)
    close(widened["depth"], .1875)
    close(widened["length"], 13)
    # Interaction: A1 and A2 are 15 mm apart axially and overlap circumferentially; 3t = 28.5 mm.
    text = "defect_id,axial_start,axial_end,circ_start,circ_end,depth\n" \
           "A1,100,160,40,70,2.5\nA2,175,200,50,90,3.8\nA3,600,640,300,330,1.5\nA4,1200,1500,10,60,4.6\n" \
           "A5,1505,1520,1900,1910,1.0"
    _, membership, groups, _ = ili_batch(text, 610, 9.5, 360, None, None, 7, 1.39, "SI (mm, MPa)",
                                         B31G_METHODS[1], 3)
    assert membership["A1"] == membership["A2"] != membership["A3"]
    assert membership["A4"] == membership["A5"]                  # 5 mm axial gap, 16.4 mm gap across 0 (pi*610 = 1916.4)
    first = groups[0]
    assert first[1] == "A1;A2" and first[4] == 100 and first[5] == 3.8
    assert len(groups) == 3


def verify_b31g_appendix_a():
    """ASME B31G-2023 Appendix A, Examples 1–3, Table A-4-1."""
    units = "US customary (in, psi)"
    with (B31G_FIXTURES / "appendix-a-expected.csv").open(encoding="utf-8", newline="") as file:
        cases = {row["case"]: row for row in csv.DictReader(file)}
    for filename, expected_groups in (("ili-separate.csv", {"P1", "P2"}), ("ili-interacting.csv", {"P1;P2"})):
        data = (B31G_FIXTURES / filename).read_text(encoding="utf-8")
        case = cases[sorted(expected_groups)[0]]
        diameter, wall, smys, pressure, factor = (float(case[k]) for k in (
            "diameter_in", "wall_in", "smys_psi", "operating_psi", "safety_factor"))
        pipe = (smys, None, None, pressure, factor, units)
        for method, stress_field in zip(B31G_METHODS, ("original_failure_stress_psi", "modified_failure_stress_psi"),
                                        strict=True):
            _, _, groups, _ = ili_batch(data, diameter, wall, *pipe, method, 3)
            assert {row[1] for row in groups} == expected_groups
            for group in groups:
                expected = cases[group[1]]
                depth, length, failure_stress = [float(expected[k]) for k in ("depth_in", "length_in", stress_field)]
                close(group[4], length)
                close(group[5], depth)
                # Convert rounded published failure stress before comparing pressures.
                failure = 2 * failure_stress * wall / diameter
                safe = failure / factor
                criterion = ("Meets method criterion" if expected["meets_criterion"] == "yes"
                             else "Does not meet method criterion")
                single = b31g_flaw(diameter, wall, depth, length, *pipe)["level1"][B31G_METHODS.index(method)]
                close(single[6], failure_stress, 1e-4)
                for actual in (single[7:9] + single[11:13], group[9:13]):
                    for value, expected_value in zip(actual[:3], (failure, safe, pressure / safe), strict=True):
                        close(value, expected_value, 1e-4)
                    assert actual[3] == criterion


def verify_b31g_burst_subset():
    """Kiefner report, Table 1. Match model predictions and keep measured bursts as separate observations."""
    fields = ("diameter_in", "wall_in", "depth_in", "length_in", "yield_psi")
    with (B31G_FIXTURES / "kiefner-burst-subset.csv").open(encoding="utf-8", newline="") as file:
        cases = list(csv.DictReader(file))
    regimes = set()
    for case in cases:
        diameter, wall, depth, length, measured_yield = (float(case[key]) for key in fields)
        level1 = b31g_flaw(diameter, wall, depth, length, measured_yield, None, None,
                           0, 1, "US customary (in, psi)")["level1"]
        if depth / wall > .8:
            assert all(row[7] is None and row[-1].startswith("Outside method") for row in level1)
            continue
        z = length ** 2 / (diameter * wall)
        regimes.add((z > 20, z > 50))
        measured = float(case["measured_burst_psi"])
        published = [float(case[key]) for key in ("published_original_psi", "published_modified_psi")]
        for row, expected in zip(level1, published, strict=True):
            assert abs(row[7] - expected) <= 1, (case["test_index"], row[0], row[7], expected)
            assert (row[7] > measured) == (expected > measured)
    assert regimes == {(False, False), (True, False), (True, True)}


def verify_b31g_grid_profile():
    grid = (B31G_FIXTURES / "thickness-grid.csv").read_text(encoding="utf-8")
    depth, length, rows = b31g_grid_profile(grid, .375, 4, 1, 2, 1, 4)
    close(depth, .15)
    close(length, 12)
    assert [row[:3] for row in rows] == [[1, 0, 1], [2, 4, 1], [3, 8, 2], [4, 12, 1]]
    raises(b31g_grid_profile, grid, .375, 4, 1, 2, 2, 4)
    raises(b31g_grid_profile, grid.replace("0.225", ""), .375, 4, 1, 2, 1, 4)
    raises(b31g_grid_profile, grid, .375, 4, 1, 2, 1.5, 4)


def verify_part5():
    # API 579-2/ASME PTB-14-2023 Examples 5.6 (Level 1) and 5.4 (Level 2).
    level1 = part5_local_thin_area(1, *PART5_LEVEL1)
    close(level1["tc"], 26.3)
    close(level1["parameter"], .967, 1e-4)
    close(level1["folias"], 1.188, 1e-4)
    close(level1["rsf"], .857, 1e-4)
    close(level1["assessment_mawp"], 2.1994, 2e-4)
    assert level1["status"].startswith("Meets")
    level2 = part5_local_thin_area(2, *PART5_LEVEL2, profile=PART5_PROFILE)
    window = level2["window"]
    assert (window["center"], window["start"], window["end"]) == (10, 5, 15)
    close(window["loss_area"], 4.9125)
    close(window["folias"], 1.4632, 1e-4)
    close(level2["rsf"], .7659, 1e-4)
    close(level2["assessment_mawp"], 486.683, 1e-4)
    assert level2["status"].startswith("Reduced MAWP is below")
    # The governing subsection need not be centered on a reading. Symmetric widening about each station
    # found RSF 0.7204 over 1-27 for this profile. The governing subsection is 19-27.
    uncentered = "position,thickness\n" + "\n".join(f"{2 * i},{t}" for i, t in enumerate(
        (1, .25, .89, .55, .78, .84, .67, .91, .8, .99, .27, .37, .28, .3, .97, .86, .82, .41, .86, .56, 1)))
    window = part5_local_thin_area(2, *PART5_LEVEL2, profile=uncentered)["window"]
    assert (window["start"], window["end"], window["center"]) == (19, 27, 20)
    close(window["rsf"], .68663, 1e-5)
    for index, value, expected in ((5, 400, "Circumferential"), (6, 100, "Distance"), (12, 4, "Remaining ligament")):
        args = list(PART5_LEVEL1)
        args[index] = value
        result = part5_local_thin_area(1, *args)
        assert result["assessment_mawp"] is None and expected in result["status"]
    for bad_profile in (PART5_PROFILE.replace("2,0.9", "3,0.9"), PART5_PROFILE.replace("0,1\n", "0,0.9\n")):
        raises(part5_local_thin_area, 2, *PART5_LEVEL2, None, None, bad_profile)


def verify_part6():
    chart = "rwt,rsf\n0.2,0.79\n0.4,0.85"
    result, rows = part6_widespread(1, *PART6_LEVEL1, 4, 10, "PTB-14 Example 6.2, Figure E6.2-2", chart)
    assert not rows
    close(result["ligament"], 2)
    close(result["wall_ratio"], 1 / 3)
    close(result["diameter_limit"], 11.967, 1e-4)
    close(result["rsf"], .83)
    close(result["pressure_limit"], 9.3347, 1e-5)
    raises(part6_widespread, 1, *PART6_LEVEL1, 4, 10, "No bracketing", "rwt,rsf\n.4,.85\n.6,.90")
    for depth, diameter, reason in ((5, 10, "ligament"), (4, 15, "local thin area")):
        blocked, _ = part6_widespread(1, *PART6_LEVEL1, depth, diameter, "Example 6.2", chart)
        assert blocked["pressure_limit"] is None and reason in blocked["status"]
    result, rows = part6_widespread(2, *PART6_LEVEL2, hoop=50.9326, axial=24.9934, couples=PART6_COUPLES)
    for row, expected in zip(rows, (.9983, 1, .9833, .997, 1, 1, 1, 1), strict=True):
        close(row[-2], expected, 1e-4)
    close(result["rsf"], .9973, 1e-4)
    close(result["pressure_limit"], 3.2514)
    close(result["equivalent_thickness"], 11.92, 3e-4)
    overlap = PART6_COUPLES.replace("1,127,30,", "1,3,30,")
    blocked, rows = part6_widespread(2, *PART6_LEVEL2, hoop=50.9326, axial=24.9934, couples=overlap)
    assert blocked["pressure_limit"] is None and rows[0][-1] == "Pit footprints touch or overlap"


def verify_abaqus_shell():
    deck, nodes, elements = abaqus_shell_deck(ROUNDNESS_CASE, 1000, 10, 200000, .3, .1, 2, 45)
    assert (nodes, elements) == (24, 16)
    coordinates, connectivity = deck.split("*Node\n")[1].split("*Element, type=S4R, elset=SHELL\n")
    points = {}
    for line in coordinates.splitlines():
        node, x, y, z = line.split(",")
        points[int(node)] = tuple(map(float, (x, y, z)))
    for node, radius in [(1, 500), (3, 490), (5, 502), (7, 509), (2, 495)]:
        close(math.hypot(*points[node][:2]), radius)
    assert {point[2] for point in points.values()} == {0, 500, 1000}
    elements = [tuple(map(int, line.split(","))) for line in connectivity.split("*Nset")[0].splitlines()]
    assert elements[7] == (8, 8, 1, 9, 16)  # closes the circumference
    for _, a, b, c, d in elements:
        assert len({a, b, c, d}) == 4
        # With an increasing z edge, this cross-product sign gives an outward normal.
        assert points[a][0] * points[b][1] - points[a][1] * points[b][0] > 0
        assert points[c][2] > points[b][2] and points[d][2] > points[a][2]
    assert "SHELL, SNEG" in deck and "INSIDE, P, 0.1" in deck and "BASE, 1, 6" in deck
    raises(abaqus_shell_deck, ROUNDNESS_CASE.replace("270,", "0,"), 1000, 10, 200000, .3, .1, 2, 45)
    raises(abaqus_shell_deck, ROUNDNESS_CASE.rsplit("\n", 1)[0], 1000, 10, 200000, .3, .1, 2, 45)


PRINTED_B31G = "depth,0.109,0.125\n0.02,1.94,2.44\n0.03,0.85,1.13"
PART5_LOADS = ",".join(PART5_LOAD_COLUMNS) + "\nweight case,weight,50.72,27.61,27.57,0,"
PART6_LOADS = "case,type,hoop_stress,longitudinal_stress,shear,compression_allowable\n"
PART6_LAYERS = "couple,layer,thickness,efficiency\nA,inside,2,.75\nA,outside,3,.8\nB,inside,1,.9"
PART5_SECTION = dict(net_area=38152 - 709, pressure_area=786107, ix=4706191666, iy=4881729656,
                     x_a=0, y_a=521.41, x_b=115.32, y_b=508.26, force_arm=9.41, pressure_arm=9.41 + .45,
                     torsion_area=746525 + 58014, ligament=8.89, circumferential_efficiency=1,
                     longitudinal_stress_factor=1.0662, hoop_per_pressure=50.72 / 1.2)
PART5_ACTIONS = ",".join(PART5_ACTION_COLUMNS) + "\nReport,weight,-16674.8,1160300,0,0,0,134.87"
PART6_ACTIONS = ",".join(PART6_ACTION_COLUMNS) + "\nReport,weight,-9015.5,532700,0,0,140.4"
PART6_MAPPED = "surface,pit,axial,circumferential,diameter,depth\ninside,I,0,0,2,1.5\noutside,O,1,0,2,2"
PART6_GRID = "axial,angle_deg,inside_depth,outside_depth\n" + "\n".join(
    f"{z},{angle}," + ("1,2" if z == 20 and angle == 0 else "0,0")
    for z in (0, 20, 40) for angle in range(0, 360, 60)
)


def verify_extended_corrosion():
    printed = b31g_printed_lookup(PRINTED_B31G, "B31G-2012 Table 3-1", .13, .025, 1.13)
    assert (printed["selected_wall"], printed["selected_depth"], printed["allowable_length"]) == (.125, .03, 1.13)
    assert printed["status"] == "Within tabulated length"
    assert b31g_printed_lookup(PRINTED_B31G, "Table 3-1", .13, .025, 1.131)["status"] == "Exceeds tabulated length"
    assert "80%" in b31g_printed_lookup(PRINTED_B31G, "Table 3-1", .13, .11, 1)["status"]
    assert "No length limit" in b31g_printed_lookup(PRINTED_B31G, "Table 3-1", .13, .012, 100)["status"]
    assert "no tabulated" in b31g_printed_lookup(PRINTED_B31G.replace("1.13", "…"), "Table 3-1", .13, .025, 1)["status"]

    wide = list(PART5_LEVEL1)
    wide[5] = 400
    result = part5_local_thin_area(1, *wide, vessel_allowable=35)
    preliminary = result["longitudinal_mawp"]
    required = preliminary * 1224.7 / (2 * 35 + .4 * preliminary)
    close(result["circumferential_required_wall"], required)
    close(result["assessment_mawp"], preliminary * 12.8 / required)
    result = part5_local_thin_area(1, *wide, vessel_allowable=108.93)
    close(result["assessment_mawp"], result["longitudinal_mawp"])
    case, = part5_combined_stress_check(PART5_LOADS, 138, .9)
    close(case[-4], 43.98, 2e-4)
    close(case[-3], 43.98, 2e-4)
    close(case[-2], 138 / .9)
    assert case[-1] == "Within entered limits"

    local, _ = part6_widespread(2, *PART6_LEVEL2, hoop=50.9326, axial=24.9934, couples=PART6_COUPLES,
                                local_length=381, local_width=200, discontinuity=300)
    assert local["geometry"] == "Equivalent local thin area"
    close(local["equivalent_lta_rt"], local["rsf"])
    assert local["pressure_limit"] == 3.2514
    wide_local, _ = part6_widespread(2, *PART6_LEVEL2, hoop=50.9326, axial=24.9934, couples=PART6_COUPLES,
                                     local_length=381, local_width=800, discontinuity=300, vessel_allowable=138)
    assert wide_local["equivalent_lta_circumferential_required_wall"] > 0
    assert wide_local["pressure_limit"] == 3.2514
    raises(part6_widespread, 2, *PART6_LEVEL2, None, None, "", "", 50.9326, 24.9934, PART6_COUPLES, 381)
    piping = list(PART6_LEVEL2)
    piping[1] = "Piping"
    local_pipe, _ = part6_widespread(2, *piping, hoop=50.9326, axial=24.9934, couples=PART6_COUPLES,
                                     local_length=381, local_width=200, discontinuity=300)
    close(local_pipe["pressure_limit"], 3.2514)
    assert local_pipe["ligament_floor"] == 1.3
    wide_pipe, _ = part6_widespread(2, *piping, hoop=50.9326, axial=24.9934, couples=PART6_COUPLES,
                                    local_length=381, local_width=800, discontinuity=300, vessel_allowable=50, pipe_y=.4)
    close(wide_pipe["equivalent_lta_circumferential_required_wall"], 3.2514 * 1023.9 / (4 * (50 + .4 * 3.2514)))
    published_lta = part5_local_thin_area(1, "US customary (in, psi)", 84.125, .9375, 0, 0, 15, 37,
                                         .85, .85, 327.1628, 315, .9, .7591, 25)
    close(published_lta["assessment_mawp"], 319.6000, 3e-4)
    paired = part6_pair_nearest("pit,axial,circumferential,diameter,depth\nA,0,0,1,.5\nB,3,0,1,.6\nC,3,5,1,.6")
    paired_rows = list(csv.DictReader(paired.splitlines()))
    assert [(float(row["spacing"]), float(row["angle_deg"])) for row in paired_rows] == [(3, 0), (5, 90)]
    # Published Codeware report, representative longitudinal load row.
    row, = part6_longitudinal_check(PART6_LOADS + "report,weight,51.07,24.58,0,", 138, .9)
    close(row[-3], 44.24, 2e-4)
    close(row[-2], 138 / .9)
    assert row[-1] == "Within entered limits"
    # Parts 5 and 6 share sigma_e <= Hf Sa / RSFa, with Hf = 3.0 for weight plus thermal.
    thermal, below = (part6_longitudinal_check(PART6_LOADS + f"thermal,weight+thermal,{hoop},0,0,", 100, .9)[0]
                      for hoop in (340, 330))
    close(thermal[-2], 3 * 100 / .9)
    assert thermal[-1] == "Exceeds a stress limit" and below[-1] == "Within entered limits"
    combined, = part5_combined_stress_check(PART5_LOADS.replace("weight case,weight", "thermal,weight+thermal"), 138, .9)
    close(combined[-2], thermal[-2] * 138 / 100)
    compressed, = part6_longitudinal_check(PART6_LOADS + "compressive,weight,1,-8,0,5", 138, .9)
    assert compressed[-1] == "Exceeds a stress limit"
    mean_rsf, layers = part6_layered_rsf(PART6_LAYERS, 10)
    close(layers[0][-1], .89)
    close(layers[1][-1], .99)
    close(mean_rsf, .94)
    published_layer, _ = part6_layered_rsf("couple,layer,thickness,efficiency\n1,affected,0.32,0.90", .97)
    close(published_layer, .9670, 2e-5)
    full_stack, _ = part6_layered_rsf("couple,layer,thickness,efficiency\n1,affected,0.32,0.90\n1,solid,0.65,1", .97)
    close(full_stack, published_layer)
    raises(part6_layered_rsf, PART6_LAYERS, 5)


def verify_section_loads_and_pit_layers():
    report, rows = part5_pressure_from_loads(PART5_SECTION, PART5_ACTIONS, 1.2, 138, .9)
    close(report["pressure_limit"], 1.2)
    close(rows[0][4], 27.61, 3e-4)
    close(rows[1][4], 27.57, 3e-4)
    close(rows[0][6], 43.98, 3e-4)
    section = dict(PART5_SECTION, net_area=10, pressure_area=10, y_a=0, y_b=0, x_a=0, x_b=0,
                   hoop_per_pressure=1, longitudinal_stress_factor=1)
    load_header = ",".join(PART5_ACTION_COLUMNS) + "\n"
    low_compression, _ = part5_pressure_from_loads(section, load_header + "A,weight,-100,0,0,0,0,5", 20, 100, 1)
    close(low_compression["minimum_pressure"], 5)
    close(low_compression["pressure_limit"], 20)
    reduced, _ = part5_pressure_from_loads(section, load_header + "A,weight,0,0,0,0,30,", 20, 10, 1)
    close(reduced["pressure_limit"], math.sqrt(100 - 3 * 3 ** 2))
    blocked, _ = part5_pressure_from_loads(section, load_header + "A,weight,0,0,0,0,100,", 20, 10, 1)
    assert blocked["pressure_limit"] is None
    lower, upper = part6_stresses_from_loads(PART6_ACTIONS, 1000, 11.95, .9973, "Outside", 1.2, 1, 138, .9)
    close(lower[2], 51.07, 2e-4)
    close(lower[3], 24.58, 3e-4)
    close(upper[3], 24.70, 3e-4)
    close(lower[6], 44.24, 2e-4)

    rows4 = (HERE / "fixtures" / "ptb14-6-4-couples.csv").read_text(encoding="utf-8")
    localized, couples = part6_widespread(2, "US customary (in, psi)", "Vessel", 84.125, 1, .0625, "Same side",
                                         327.1628, 315, .9, hoop=16849.4118, axial=8239.4118, couples=rows4,
                                         local_length=25, local_width=15, discontinuity=37, el=.85, ec=.85)
    assert len(couples) == 15
    close(localized["rsf"], .8097, 2e-5)
    close(localized["equivalent_thickness"], .7591, 1e-4)
    close(localized["pressure_limit"], 319.6000, 3e-4)
    rows6 = (HERE / "fixtures" / "ptb14-6-6-couples.csv").read_text(encoding="utf-8")
    layers = part6_layers_from_couples(rows6, .97, 21945.9875, 10752.0395)
    rsf, summary = part6_layered_rsf(layers, .97)
    # The published layer table models 0.20 in for couples 15 and 16. The inspection depths are 0.37 and 0.32 in.
    expected = (.9670, .9264, .9321, .9117, .9368, .8876, .9297, .9241, .8793, .8763, .8353, .9441,
                .8539, .8412, .80927835, .85410721, .8999, .7910, .8055, .8479)
    for row, value in zip(summary, expected, strict=True):
        close(row[-1], value, 7e-5)
    close(rsf, .88266553, 1e-6)
    close(339.2167 * rsf / .9, 332.6833, 1e-5)
    table_layers = "\n".join(line for line in layers.splitlines()
                             if not line.startswith(("15,outside-", "16,outside-"))
                             or line.startswith(("15,outside-1,", "16,outside-1,")))
    published_rsf, _ = part6_layered_rsf(table_layers, .97)
    close(published_rsf, .8898, 7e-5)
    close(339.2167 * published_rsf / .9, 335.3660, 7e-5)
    hit, = part6_detect_overlap(PART6_MAPPED, 5)
    assert hit == ["I", "O", 1, -1, 1.5]
    assert part6_detect_overlap(PART6_MAPPED.replace("O,1,0", "O,3,0"), 5) == []

    deck, mesh = part6_abaqus_pit_mesh(PART6_GRID, 100, 5, 2)
    assert mesh == dict(nodes=54, elements=24, overlap_stations=1, min_ligament=2)
    node_block = deck.split("*Node\n", 1)[1].split("*", 1)[0]
    nodes = {int(fields[0]): tuple(map(float, fields[1:])) for fields in csv.reader(node_block.splitlines())}
    assert nodes[19] == (51, 0, 20) and nodes[21] == (53, 0, 20)
    element_block = deck.split("elset=WALL\n", 1)[1].split("*", 1)[0]
    elements = [list(map(int, fields[1:])) for fields in csv.reader(element_block.splitlines())]
    assert elements[10][:4] == [16, 17, 2, 1]
    for element in elements:
        a, b, _, d, e, *_ = (nodes[node] for node in element)
        assert (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0]) > 0
        assert e[2] > a[2]
    for name, face in (("BORE", "S6"), ("OUTSIDE", "S4"), ("END_A", "S1"), ("END_B", "S2")):
        assert f"{name}_ELEMENTS, {face}" in deck
    raises(part6_abaqus_pit_mesh, PART6_GRID.replace("20,0,1,2", "20,0,3,2"), 100, 5, 2)
    raises(part6_abaqus_pit_mesh, PART6_GRID.replace("\n20,0,1,2", ""), 100, 5, 2)


def verify_original_workbook(path):
    history, _, summary = tank_workbook(path, ZERO)
    assert len(history) == 24
    assert sum(row[-1] == "Earlier zero requires review" for row in history) == 16
    assert sum(row[-1] == "Paired" for row in history) == 8
    expected = [(19.19, "West", .65), (15.50, "South-West", 0), (9.82, "South-West", 0)]
    for row, (minimum, location, difference) in zip(summary, expected, strict=True):
        assert math.isclose(row[1], minimum)
        assert row[2] == location
        assert math.isclose(row[7], difference, abs_tol=1e-10)
    design = tank_design_from_workbook(path)
    assert design["liquid_level_mm"] == 7657 and design["liquid_level_assumed"]
    assert design["equipment_id"].endswith("Thickener No. 2")
    survey_id = tank_survey_equipment_id(path)
    assert survey_id.endswith("Thickener No. 1")
    rows, combined, gate = tank_assessment(history, design, survey_id)
    assert combined is None and "different equipment" in gate
    assert len(rows) == 3 and len(design["saved_limits"]) == 3
    assert tank_design_from_workbook(path, 7000)["liquid_level_mm"] == 7000
    # Template consistency: tank height 8,575 mm vs 7,657 mm of courses; yield entered as tensile in three blocks.
    assert len(design["warnings"]) == 4
    assert "8,575" in design["warnings"][0] and all("410 MPa" in w for w in design["warnings"][1:])
    # SI form: 4.9*37.42*(H-0.3)*2/(S*1); S = 175.89 (courses 1-2), 193.52 MPa (course 3).
    for row, expected in zip(rows, (15.33873, 11.62758, 5.07854)):
        close(row[12], expected, 1e-5)
        assert 0 < row[11] / design["reference_t_min"][row[0]] - 1 < 0.005   # template's ft = mm/305 runs 0.2-0.3% low
    _, locations, gate = tank_assessment(history, design, survey_id, "verify.py check only")
    assert gate.startswith("Combined on recorded confirmation")
    west = next(row for row in locations if row[:2] == [1, "West"])          # 19.8 -> 19.19 mm, 2017 -> 2020
    close(west[4], 0.61 / 3)
    close(west[7], (19.19 - 15.33873) / (4 * 0.61 / 3), 1e-5)              # 4.74 years, below the 5-year cap
    close(west[8], (19.19 - 15.33873) / (2 * 0.61 / 3), 1e-5)


def verify_ui(original_workbook=None):
    """Drive the Tank shell and B31G handlers and read back the exported CSVs."""
    import app
    app.build()
    out = app.tank_run(str(SYNTHETIC), ZERO, "From workbook (WallScope Design sheet)", "", 20, 1, None, COURSES, "")
    status, _, summary, history, design_rows, locations, *files = out
    assert "Combined" in status and len(locations) == 24 and len(design_rows) == 3
    exported = {Path(f).stem: list(csv.DictReader(open(f, encoding="utf-8-sig"))) for f in files[:4]}
    assert set(exported) == {"tank-course-summary", "tank-survey-history", "tank-design-thickness", "tank-location-assessment"}
    row = next(r for r in exported["tank-location-assessment"] if r["course"] == "1" and r["position"] == "North")
    close(float(row["years_to_t_min"]), (9.0 - 3.157823) / 0.2, 1e-6)
    design = exported["tank-design-thickness"]
    assert design[0]["max_liquid_level_mm"] == "5000.0" and design[0]["liquid_level_basis"] == "Design record"
    assert design[0]["equipment_id"] == "Synthetic Tank ST-01" and design[0]["method"].startswith("API 653")
    with open(files[-1], encoding="utf-8-sig", newline="") as handle:
        governing = dict((r["field"], r["value"]) for r in csv.DictReader(handle))
    assert governing["governing_position"] == "South-East" and governing["remaining_life_years"] == "0.0"
    assert all(record["edition_basis"].startswith("Partly confirmed")
               for record in (design[0], row, governing))
    # Template layout: the workbook's own formula t_min is exported beside WallScope's.
    out = app.tank_run(str(TEMPLATE), ZERO, "From workbook", "", 20, 1, None, COURSES, "")
    with open(out[8], encoding="utf-8-sig", newline="") as handle:
        template_rows = list(csv.DictReader(handle))
    assert "Combined" in out[0] and template_rows[0]["design_source"].startswith("API 653 - tmin")
    assert abs(float(template_rows[0]["formula_difference_mm"])) < 1e-5
    # A mismatched manual design record withholds the combined table and its export.
    out = app.tank_run(str(SYNTHETIC), ZERO, "Entered below", "Other Tank", 20, 1, None, COURSES, "")
    assert "Withheld" in out[0] and out[5] is None and out[9] is None
    # Recorded evidence combines them, and the gate and evidence travel with each exported location.
    out = app.tank_run(str(SYNTHETIC), ZERO, "Entered below", "Other Tank", 20, 1, None, COURSES, "", False,
                       "Asset register 2024-031")
    with open(out[9], encoding="utf-8-sig", newline="") as handle:
        confirmed = list(csv.DictReader(handle))
    assert len(confirmed) == 24 and "2024-031" in confirmed[0]["equipment_gate"]
    if original_workbook:
        out = app.tank_run(original_workbook, ZERO, "From workbook", "", 20, 1, None, COURSES, "", True)
        assert "different equipment" in out[0] and out[5] is None and out[9] is None
        with open(out[-1], encoding="utf-8-sig", newline="") as handle:
            governing = {r["field"]: r["value"] for r in csv.DictReader(handle)}
        assert "different equipment" in governing["status"] and governing["shell_ut_years"] == ""
    single = app.b31g_run("US customary (in, psi)", 24, .375, .15, 12, 52000, None, None, 976, 1.39, None, None)
    assert "Original" in single[0] and len(single[1]) == 2 and Path(single[3]).exists()
    grid = app.b31g_grid_run(str(B31G_FIXTURES / "thickness-grid.csv"), "", 4, 1, 2, 1, 4,
                            "US customary (in, psi)", 24, .375, 52000, None, None, 976, 1.39, None, None)
    assert grid[1] == single[1]
    with open(grid[4], encoding="utf-8-sig", newline="") as handle:
        trace = list(csv.DictReader(handle))
    assert len(trace) == 4 and trace[2]["minimum_thickness_row"] == "2"
    appendix = app.ili_run(str(B31G_FIXTURES / "ili-interacting.csv"), "", "US customary (in, psi)",
                           24, .313, 52000, None, None, 976, 1.39, B31G_METHODS[1], 3, None, None)
    with open(appendix[4], encoding="utf-8-sig", newline="") as handle:
        group, = csv.DictReader(handle)
    assert group["members"] == "P1;P2" and group["level1_result"] == "Does not meet method criterion"
    close(float(group["failure_pressure"]), 949.72, 1e-4)
    batch = app.ili_run(None, "defect_id,axial_start,axial_end,circ_start,circ_end,depth\n" + app.ILI_SAMPLE,
                        "SI (mm, MPa)", 610, 9.5, 360, None, None, 7, 1.39, B31G_METHODS[1], 3, None, None)
    assert "3 groups" in batch[0] and len(batch[1]) == 3 and Path(batch[4]).exists()
    status, _, report = app.part5_run(True, "Level 2", *PART5_LEVEL2, None, None, PART5_PROFILE)
    with open(report, encoding="utf-8-sig", newline="") as handle:
        fields = {row["field"]: row["value"] for row in csv.DictReader(handle)}
    assert status.startswith("Reduced MAWP is below") and float(fields["governing_start"]) == 5
    assert float(fields["station_6_thickness"]) == .3
    status, _, _, report, couples = app.part6_run(True, "Level 2", *PART6_LEVEL2, None, None, "", "",
                                                  50.9326, 24.9934, PART6_COUPLES)
    assert "Circumferential assessment only" in status and Path(report).is_file()
    with open(couples, encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 8 and rows[0]["couple"] == "1"
    close(float(rows[0]["couple_rsf"]), .9983, 1e-4)
    localized, _, _, local_report, _ = app.part6_run(True, "Level 2", *PART6_LEVEL2, None, None, "", "",
                                                      50.9326, 24.9934, PART6_COUPLES, 381, 200, 300)
    assert "Equivalent Part 5 local thin area" in localized
    assert "equivalent_lta_length,381.0" in Path(local_report).read_text(encoding="utf-8-sig")
    suggested = app.part6_pair_run("pit,axial,circumferential,diameter,depth\nA,0,0,1,.5\nB,3,0,1,.6")
    assert len(list(csv.DictReader(suggested.splitlines()))) == 1
    status, deck = app.abaqus_shell_run(None, ROUNDNESS_CASE, 1000, 10, 200000, .3, .1, 2, 45)
    assert "24 nodes" in status and Path(deck).suffix == ".inp"
    assert Path(deck).read_text(encoding="ascii").endswith("*End Step\n")
    _, _, lookup = app.b31g_table_run(None, PRINTED_B31G, "B31G-2012 Table 3-1", "US customary (in, psi)", .13, .025, 1)
    assert "selected_wall,0.125" in Path(lookup).read_text(encoding="utf-8-sig")
    status, _, layered = app.part6_layers_run(True, PART6_LAYERS, 10, 3, 2, .9)
    assert "Meets required pressure" in status and Path(layered).is_file()
    _, longitudinal = app.part6_load_run(True, PART6_LOADS + "test,weight,51.07,24.58,0,", 138, .9)
    assert Path(longitudinal).is_file()
    _, combined = app.part5_load_run(True, PART5_LOADS, 138, .9)
    assert "equivalent_a,equivalent_b" in Path(combined).read_text(encoding="utf-8-sig")
    section_csv = "field,value\n" + "\n".join(f"{k},{v}" for k, v in PART5_SECTION.items())
    status, _, pressure_file = app.part5_pressure_run(True, section_csv, PART5_ACTIONS, 1.2, 138, .9)
    assert "to 1.2" in status and "case_pressure_max" in Path(pressure_file).read_text(encoding="utf-8-sig")
    _, derived_file = app.part6_derived_load_run(True, PART6_ACTIONS, 1000, 11.98, .03, .9973, "Outside", 1.2, 1, 138, .9)
    assert "Higher axial stress" in Path(derived_file).read_text(encoding="utf-8-sig")
    data6 = (HERE / "fixtures" / "ptb14-6-6-couples.csv").read_text(encoding="utf-8")
    layers, status, _ = app.part6_derive_layers_run(True, data6, "", .97, 21945.9875, 10752.0395)
    assert "inside-1" in layers and "ready" in status
    layers, status, overlap_file = app.part6_derive_layers_run(True, data6, PART6_MAPPED, 5, 21945.9875, 10752.0395)
    assert not layers and "intersection" in status and Path(overlap_file).is_file()
    status, pit_mesh = app.part6_pit_mesh_run(None, PART6_GRID, 100, 5, 2)
    assert "54 nodes" in status and "*Element, type=C3D8" in Path(pit_mesh).read_text(encoding="ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--original-workbook", help="Path to the unchanged 2017/2020 example workbook")
    parser.add_argument("--ui", action="store_true", help="Also exercise the Gradio handlers (needs requirements.txt)")
    args = parser.parse_args()
    verify_examples()
    verify_tank_thickness()
    verify_tank_published_case()
    verify_synthetic_workbook()
    verify_template_layout()
    verify_b31g()
    verify_b31g_appendix_a()
    verify_b31g_burst_subset()
    verify_b31g_grid_profile()
    verify_part5()
    verify_part6()
    verify_abaqus_shell()
    verify_extended_corrosion()
    verify_section_loads_and_pit_layers()
    if args.original_workbook:
        verify_original_workbook(args.original_workbook)
    if args.ui:
        verify_ui(args.original_workbook)
    print("Inspection calculations passed verification.")

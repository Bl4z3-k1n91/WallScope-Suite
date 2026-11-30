"""Verify the inspection engine with examples and, optionally, the original workbook and the UI.

python verify.py                                    calculation checks (standard library only)
python verify.py --ui                               also drive the Gradio handlers and check CSV exports
python verify.py --original-workbook path.xlsx      also run the 2017/2020 workbook regression
"""

import argparse
import csv
import math
from collections import Counter
from pathlib import Path

import dependent as shared
import dependent_extensions as extensions
from engine import (B31G_METHODS, WORKFLOWS, abaqus_shell_deck, b31g_allowable_length, b31g_failure_stress, b31g_flaw, b31g_grid_profile, grid_analysis,
                    PART5_ACTION_COLUMNS, PART5_LOAD_COLUMNS, PART5_PATH_COLUMNS, PART5_PRESSURE_ACTION_COLUMNS,
                    PART6_ACTION_COLUMNS, PART6_COUPLE_COLUMNS,
                    b31g_printed_lookup, ili_batch, part5_combined_stress_check, part5_local_thin_area, part5_pressure_from_loads,
                    part5_irregular_section, part5_pressure_from_irregular, part5_pressure_from_profile, part5_section_from_profile,
                    part6_abaqus_pit_analysis, part6_abaqus_pit_mesh, part6_compare_physical_test, part6_compare_riks_meshes,
                    part6_detect_depth_image,
                    part6_detect_overlap, part6_layered_rsf, part6_layers_from_couples,
                    part6_longitudinal_check, part6_pair_nearest, part6_riks_pressure_trace,
                    part6_stresses_from_loads, part6_widespread, review, tank_assessment, tank_design, tank_design_from_workbook,
                    tank_external_intervals, tank_governing_summary, tank_survey_equipment_id, tank_thickness,
                    tank_workbook)
from independent import (BULGE_COLUMNS, CREEP_LOADS, MAT_LOADS, NOZZLE_COLUMNS, abaqus_creep_subroutine,
                         brittle_envelope, bulged_nozzle_deck, creep_excursion, creep_rupture, fire_pressure,
                         fire_reinforcement, master_curve_toughness, roundness_strength, weld_residual_membrane)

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
# Codeware, API 579 Parts 5, 6 and 9, PDF pp. 22 and 28–29, circumferential CTP and supplemental load case.
PART5_CIRCUMFERENTIAL_PROFILE = (HERE / "fixtures" / "codeware-part5-circumferential-profile.csv").read_text(encoding="utf-8")
PART5_SECTION_BASIS = (1000, 12, 0, 0, 1, 1)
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
    # Parts 5 and 6 share sigma_e <= Hf Sa / RSFa, with Hf = 1.5 for weight plus thermal in the 2021 edition.
    thermal, below = (part6_longitudinal_check(PART6_LOADS + f"thermal,weight+thermal,{hoop},0,0,", 100, .9)[0]
                      for hoop in (170, 165))
    close(thermal[-2], 1.5 * 100 / .9)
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


def verify_part5_section_profile():
    section, details = part5_section_from_profile(PART5_CIRCUMFERENTIAL_PROFILE, *PART5_SECTION_BASIS)
    close(details["profile_width"], 228.6)
    close(details["minimum_thickness"], 8.89)
    close(details["width_parameter"], 2.6816, 2e-5)
    # Compare using the displayed precision, including sums of two rounded values.
    area_fields = {"net_area", "pressure_area", "torsion_area"}
    inertia_fields = {"ix", "iy"}
    factor_fields = {"circumferential_efficiency", "longitudinal_stress_factor", "hoop_per_pressure"}
    assert section.keys() == PART5_SECTION.keys()
    for key, expected in PART5_SECTION.items():
        if key in area_fields or key in inertia_fields:
            tolerance = 1
        elif key in factor_fields:
            tolerance = .00005
        else:
            tolerance = .01
        assert abs(section[key] - expected) <= tolerance, (key, section[key], expected)

    report, rows = part5_pressure_from_profile(PART5_CIRCUMFERENTIAL_PROFILE, *PART5_SECTION_BASIS,
                                                PART5_ACTIONS, 1.2, 138, .9)
    close(report["pressure_limit"], 1.2)
    assert [row[2] for row in rows] == ["A", "B"]
    for row, axial in zip(rows, (27.61, 27.57), strict=True):
        close(row[3], 50.72)
        close(row[4], axial, 2e-4)
        close(row[6], 43.98, 2e-4)
    # The printed Codeware hoop stress corresponds to RSF=1. Applying its
    # separately reported assessment RSF changes the hoop and equivalent stresses.
    _, adjusted_rows = part5_pressure_from_profile(PART5_CIRCUMFERENTIAL_PROFILE, *PART5_SECTION_BASIS[:-1], .9362,
                                                    PART5_ACTIONS, 1.2, 138, .9)
    close(adjusted_rows[0][3], 54.176458)
    close(adjusted_rows[0][6], 46.92104)
    # Pure pressure gives stresses linear in P. At a reduced limit the governing
    # equivalent stress reaches the material allowable.
    pressure_only = ",".join(PART5_ACTION_COLUMNS) + "\nP,weight,0,0,0,0,0,"
    reduced, rows = part5_pressure_from_profile(PART5_CIRCUMFERENTIAL_PROFILE, *PART5_SECTION_BASIS[:-1], .8,
                                                 pressure_only, 1.2, 20, 1)
    assert 0 < reduced["pressure_limit"] < 1.2
    close(rows[0][3], ((1000 / 24 + .6) / .8) * reduced["pressure_limit"])
    close(max(row[6] for row in rows), 20)

    # The same bore-side envelope can start at a different station, with unequal
    # spacing and different allowances inside and outside the flaw.
    shifted = "position\tthickness\n-100\t12.11\n-93\t9.89\n128.6\t12.11"
    adjusted, _ = part5_section_from_profile(shifted, 1000, 14, 2, 1, 1, PART5_SECTION_BASIS[-1])
    for key, expected in section.items():
        close(adjusted[key], expected)
    inches = "position,thickness\n0,0.45\n3,0.35\n9,0.45"
    customary, _ = part5_section_from_profile(inches, 1000 / 25.4, 12 / 25.4, 0, 0, 1, PART5_SECTION_BASIS[-1])
    powers = {**dict.fromkeys(factor_fields, 0), **dict.fromkeys(area_fields, 2), **dict.fromkeys(inertia_fields, 4)}
    for key, value in customary.items():
        close(value * 25.4 ** powers.get(key, 1), section[key])

    base = "position,thickness\n0,11\n1,9\n"
    limit_width = 9 * math.sqrt(1000 * 12) / 1.285
    _, at_limit = part5_section_from_profile(base + f"{limit_width},11", *PART5_SECTION_BASIS)
    close(at_limit["width_parameter"], 9)
    _, at_screening_limit = part5_section_from_profile(base + "2,2.4", *PART5_SECTION_BASIS)
    close(at_screening_limit["thickness_ratio"], .2)
    for bad_profile in (base, base + "1,11", base + "-1,11", base + "2,", base + ",12", base + "inf,11",
                        base + "2,0", base + "2,2.399", base + f"{limit_width + .001},11",
                        "position,thickness\n0,12\n1,12\n2,12"):
        raises(part5_section_from_profile, bad_profile, *PART5_SECTION_BASIS)
    for index, value in ((0, 0), (1, 0), (2, 12), (3, 8.89), (4, 1.01), (5, 0), (5, 1.01)):
        invalid = list(PART5_SECTION_BASIS)
        invalid[index] = value
        raises(part5_section_from_profile, PART5_CIRCUMFERENTIAL_PROFILE, *invalid)
    outside, basis = part5_section_from_profile(PART5_CIRCUMFERENTIAL_PROFILE, *PART5_SECTION_BASIS, "Outside")
    assert basis["flaw_surface"] == "Outside"
    close(basis["flaw_diameter"], 1017.78)
    close(outside["pressure_area"], math.pi * 500**2)
    close(outside["pressure_arm"], outside["force_arm"])
    close(outside["torsion_area"], math.pi * 506**2 - 228.6 * 3.11 / 4)
    close(outside["net_area"], math.pi * (512**2 - 500**2) - basis["half_angle_rad"] * (512**2 - 508.89**2))
    close(outside["y_a"] - outside["force_arm"], 508.89)

    # Pure bending with the maximum tensile stress at 0.1 rad from the midpoint.
    bend_x = outside["ix"]
    bend_y = outside["iy"] * math.tan(.1)
    header = ",".join(PART5_ACTION_COLUMNS)
    biaxial = f"{header}\nBend,weight,0,{bend_x},{bend_y},0,0,500"
    summary, rows = part5_pressure_from_profile(PART5_CIRCUMFERENTIAL_PROFILE, *PART5_SECTION_BASIS,
                                               biaxial, 1e-8, 1000, 1, "Outside")
    close(summary["pressure_limit"], 1e-8)
    close(rows[-1][4], outside["longitudinal_stress_factor"] * (outside["force_arm"] + 508.89 / math.cos(.1)))
    assert rows[-1][2] == "Arc maximum axial" and rows[-1][4] > max(rows[0][4], rows[1][4])
    reverse = f"{header}\nBend,weight,0,{bend_x},{-bend_y},0,0,500"
    reflected, reflected_rows = part5_pressure_from_profile(PART5_CIRCUMFERENTIAL_PROFILE, *PART5_SECTION_BASIS,
                                                           reverse, 1e-8, 1000, 1, "Outside")
    close(reflected["pressure_limit"], summary["pressure_limit"])
    close(reflected_rows[-1][4], rows[-1][4])

    # Compression between A and the negative B edge can rule out a pressure
    # that passes the checks at A and the positive B edge.
    cap = .4
    riskier_bend = f"{header}\nBend,weight,0,{-bend_x},{bend_y},0,0,545"
    two_points, _ = part5_pressure_from_loads(outside, riskier_bend, cap, 1000, 1)
    on_arc, extrema = part5_pressure_from_profile(PART5_CIRCUMFERENTIAL_PROFILE, *PART5_SECTION_BASIS,
                                                 riskier_bend, cap, 1000, 1, "Outside")
    assert two_points["pressure_limit"] == cap and on_arc["pressure_limit"] is None
    assert extrema[-2][4] < min(extrema[0][4], extrema[1][4])

    # PTB-14-2023 Example 5.3, §5.3 Step 10. Rounded published force/moments and RSF.
    profile = "position,thickness\n0,.26\n9,.26\n18,.26"
    published = (header + "\nWeight,weight,500,1790000,0,163000,137600,\n"
                 "Thermal,weight+thermal,3050,5600000,0,422000,176000,")
    result, rows = part5_pressure_from_profile(profile, 42.12, .5, .06, .06, 1, .7084, published, 220, 17500, .9)
    close(result["pressure_limit"], 220)
    for row, target in zip(rows, (15828.9628, 15569.8003, 23986.3345, 22833.0308), strict=True):
        close(row[6], target, 2e-4)
    close(rows[-1][7], 1.5 * 17500 / .9)
    thermal_case, = part5_combined_stress_check(PART5_LOADS.replace(",weight,", ",weight+thermal,"), 138, .9)
    close(thermal_case[-2], 1.5 * 138 / .9)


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
    affine = ",".join(PART5_PRESSURE_ACTION_COLUMNS) + "\nVariable,weight,0,0,0,0,0,,0,0,0,0,10"
    result, rows = part5_pressure_from_loads(section, affine, 20, 10, 1)
    # Per unit pressure, both normal stresses and shear are 1. Equivalent stress is 2P.
    close(result["pressure_limit"], 5)
    for row in rows:
        close(row[5], 5)
        close(row[6], 10)
    # A reversed shear slope leaves a feasible interior interval with both trial ends over the limit.
    reverse_shear = ",".join(PART5_PRESSURE_ACTION_COLUMNS) + "\nReverse,weight,0,0,0,0,120,,0,0,0,0,-30"
    result, rows = part5_pressure_from_loads(section, reverse_shear, 12, 6, 1)
    assert 0 < result["minimum_pressure"] < result["pressure_limit"] < 12
    close(rows[0][6], 6)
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
    analysis, info = part6_abaqus_pit_analysis(PART6_GRID, 100, 5, 3, 200000, .3, 250, 25, .6, 2, 2)
    assert (info["nodes"], info["elements"], info["overlap_stations"], info["min_ligament"]) == (240, 144, 9, 2)
    close(info["end_traction"] * (55**2 - 50**2), 25 * 50**2)
    assert "*Static, Riks" in analysis and "*Plastic\n250, 0." in analysis and "CYLINDER.BORE, P, 25" in analysis
    record = "arc_length,load_factor,radial_displacement\n0,0,0\n.1,1.2,.1\n.2,1.1,.6"
    result, trace = part6_riks_pressure_trace(record, 25)
    close(result["peak_recorded_pressure"], 30)
    close(result["final_pressure"], 27.5)
    assert len(trace) == 3
    raises(part6_riks_pressure_trace, record.replace(".2,1.1", ".1,1.1"), 25)


def verify_part5_irregular_and_nonlinear():
    profile = "start_deg,end_deg,thickness\n-30,0,8\n0,30,10"
    properties, basis, _ = part5_irregular_section(profile, 1000, 12, 0, 0, 1, .9, "Outside", 1.1, 804000)
    # Midpoint quadrature over the remaining wall provides an independent
    # check of the exact sector subtraction and centroid translation.
    terms = []
    for start, end, thickness in ((-180, -30, 12), (-30, 0, 8), (0, 30, 10), (30, 180, 12)):
        dt = math.radians(end-start) / 2000
        dr = thickness / 16
        for i in range(2000):
            theta = math.radians(start) + (i + .5) * dt
            for j in range(16):
                radius = 500 + (j + .5) * dr
                terms.append((radius * dt * dr, radius * math.sin(theta), radius * math.cos(theta)))
    area = math.fsum(a for a, _, _ in terms)
    cx = math.fsum(a * x for a, x, _ in terms) / area
    cy = math.fsum(a * y for a, _, y in terms) / area
    close(properties["net_area"], area)
    close(basis["force_arm_x"], -cx, 2e-6)
    close(properties["force_arm"], -cy, 2e-6)
    close(properties["ix"], math.fsum(a * (y-cy)**2 for a, _, y in terms), 2e-6)
    close(properties["iy"], math.fsum(a * (x-cx)**2 for a, x, _ in terms), 2e-6)
    close(basis["ixy"], math.fsum(a * (x-cx) * (y-cy) for a, x, y in terms), 2e-6)
    close(basis["pressure_arm_x"], -cx, 2e-6)
    inside, inside_basis, _ = part5_irregular_section(profile, 1000, 12, 0, 0, 1, .9, "Inside", 1.1, 804000)
    close(inside["pressure_area"], math.pi * 500**2 + inside_basis["lost_area"])
    assert inside_basis["pressure_arm_x"] < inside_basis["force_arm_x"]
    raises(part5_irregular_section, profile.replace("0,30,10", "1,30,10"), 1000, 12, 0, 0, 1, .9,
           "Inside", 1.1, 804000)

    header = ",".join(PART5_ACTION_COLUMNS)
    actions = header + "\nSection,weight,300000,30000000,-20000000,0,0,100"
    report, rows = part5_pressure_from_irregular(profile, 1000, 12, 0, 0, 1, .9, "Outside", 1.1, 804000,
                                                 actions, 1.2, 138, .9)
    pressure = report["pressure_limit"]
    thrust = pressure * math.pi * 500**2
    # Recover stress by solving force/moment equilibrium in the quadrature
    # section. The reported arc extrema agree with a dense stress sweep.
    iy = math.fsum(a * (x-cx)**2 for a, x, _ in terms)
    ix = math.fsum(a * (y-cy)**2 for a, _, y in terms)
    ixy = math.fsum(a * (x-cx) * (y-cy) for a, x, y in terms)
    force = 300000 + thrust
    mx, my = 30000000 - force * cy, -20000000 - force * cx
    by = (my - mx * ixy / ix) / (iy - ixy**2 / ix)
    bx = (mx - ixy * by) / ix
    stress = [1.1 * (force/area + bx * (r*math.cos(theta)-cy) + by * (r*math.sin(theta)-cx))
              for left, right, radius in ((-30, 0, 508), (0, 30, 510))
              for r in (500, radius)
              for theta in (math.radians(left + (right-left)*i/1000) for i in range(1001))]
    close(rows[0][4], min(stress), 2e-6)
    close(rows[1][4], max(stress), 2e-6)

    section = dict(PART5_SECTION, net_area=10, pressure_area=10, y_a=0, y_b=0, x_a=0, x_b=0,
                   hoop_per_pressure=1, longitudinal_stress_factor=1)
    load_path = ",".join(PART5_PATH_COLUMNS) + "\n" + "\n".join(
        f"Nonlinear,weight,{p},0,0,0,0,{force}," for p, force in ((0,0), (2,100), (4,0), (6,0)))
    nonlinear, rows = part5_pressure_from_loads(section, load_path, 6, 10, 1)
    first, second = nonlinear["feasible_pressure_intervals"]
    close(first[0], 0)
    close(first[1], 10 / math.sqrt(76))
    close(second[0], (600 - math.sqrt(600**2 - 4*76*1100)) / (2*76))
    close(second[1], 6)
    assert nonlinear["minimum_pressure"] == second[0] and rows[0][3] == 6
    # The other case removes the high band and truncates the lower interval.
    other = "\nSecond,weight,0,0,0,0,0,0,\nSecond,weight,6,0,0,0,0,600,"
    intersected, _ = part5_pressure_from_loads(section, load_path + other, 6, 10, 1)
    assert len(intersected["feasible_pressure_intervals"]) == 1
    close(intersected["pressure_limit"], 10/math.sqrt(301))
    raises(part5_pressure_from_loads, section, load_path, 7, 10, 1)
    raises(part5_pressure_from_loads, section, load_path + "\nNonlinear,weight,2,0,0,0,0,100,", 6, 10, 1)


def verify_part5_published_irregular_geometry():
    from scripts.part5_section_benchmark import ALLOWANCE, DIAMETER, REFERENCE_WALL, profile_csv

    with (HERE / "fixtures" / "lu-wang-2020-m6-abaqus.csv").open(newline="", encoding="ascii") as handle:
        row, = csv.DictReader(handle)
        reference = {key: float(value) for key, value in row.items()}
    force = reference["force"]
    mx = reference["moment_x_centroid"] + force * reference["centroid_y"]
    my = reference["moment_y_centroid"] + force * reference["centroid_x"]
    loads = ",".join(PART5_ACTION_COLUMNS) + f"\nElastic,weight,{force},{mx},{my},0,0,"
    result, rows = part5_pressure_from_irregular(
        profile_csv(), DIAMETER, REFERENCE_WALL, ALLOWANCE, ALLOWANCE, 1, 1, "Inside", 1,
        math.pi * (DIAMETER / 2)**2, loads, 1e-8, 138, .9)
    # The independent Abaqus model uses chords between the exact arc endpoints.
    for key in ("net_area", "ix", "iy", "ixy"):
        close(result[key], reference[key], .0004)
    close(-result["force_arm_x"], reference["centroid_x"], .0004)
    close(-result["force_arm"], reference["centroid_y"], .0004)
    close(rows[0][4], reference["flaw_stress_min"], .0003)
    close(rows[1][4], reference["flaw_stress_max"], .0003)


def verify_part5_irregular_under_published_loads():
    # Use each published reading over the interval closest to that station.
    # Convert arc distance at the nominal mid-wall radius to a centered angle.
    readings = [(float(row["position"]), float(row["thickness"]))
                for row in csv.DictReader(PART5_CIRCUMFERENTIAL_PROFILE.splitlines())]
    start, end = readings[0][0], readings[-1][0]
    diameter, wall, *_ = PART5_SECTION_BASIS
    inner, outer = diameter / 2, diameter / 2 + wall
    midwall = (inner + outer) / 2
    boundaries = [start] + [(left[0] + right[0]) / 2 for left, right in zip(readings, readings[1:])] + [end]
    angles = [(distance - (start + end) / 2) / midwall for distance in boundaries]
    sectors = [(left, right, outer - thickness) for left, right, (_, thickness) in zip(angles, angles[1:], readings)]
    profile = "start_deg,end_deg,thickness\n" + "\n".join(
        f"{math.degrees(left)},{math.degrees(right)},{thickness}"
        for left, right, (_, thickness) in zip(angles, angles[1:], readings))
    rsf, factor, pressure = .9362, 1.0662, 1.2
    result, rows = part5_pressure_from_irregular(
        profile, *PART5_SECTION_BASIS[:-1], rsf, "Inside", factor, 804539, PART5_ACTIONS, pressure, 138, .9)
    close(result["pressure_limit"], pressure)

    # Integrate the remaining steel and the projected bore directly using
    # angular midpoint quadrature and exact moments along each sampled radius.
    full_circle = [(-math.pi, angles[0], inner), *sectors, (angles[-1], math.pi, inner)]
    area = bore_area = qx = qy = bore_qx = bore_qy = ix = iy = ixy = 0.0
    for left, right, bore in full_circle:
        step = (right - left) / 2000
        steel = step * (outer**2 - bore**2) / 2
        bore_slice = step * bore**2 / 2
        steel_q = step * (outer**3 - bore**3) / 3
        bore_q = step * bore**3 / 3
        steel_i = step * (outer**4 - bore**4) / 4
        for i in range(2000):
            theta = left + (i + .5) * step
            sine, cosine = math.sin(theta), math.cos(theta)
            area += steel
            bore_area += bore_slice
            qx += steel_q * sine
            qy += steel_q * cosine
            bore_qx += bore_q * sine
            bore_qy += bore_q * cosine
            ix += steel_i * cosine**2
            iy += steel_i * sine**2
            ixy += steel_i * sine * cosine
    cx, cy = qx / area, qy / area
    ix, iy, ixy = ix - area * cy**2, iy - area * cx**2, ixy - area * cx * cy
    force, mx = -16674.8, 1160300
    thrust = pressure * bore_area
    mx += -force * cy + pressure * (bore_qy - bore_area * cy)
    my = -force * cx + pressure * (bore_qx - bore_area * cx)
    by = (my - mx * ixy / ix) / (iy - ixy**2 / ix)
    bx = (mx - ixy * by) / ix
    stress = [factor * ((force + thrust) / area + bx * (radius * math.cos(theta) - cy)
                        + by * (radius * math.sin(theta) - cx))
              for left, right, bore in sectors
              for radius in (bore, outer)
              for theta in (left + (right - left)*i/2000 for i in range(2001))]
    hoop = pressure * (inner / wall + .6) / rsf
    for row, axial in zip(rows, (min(stress), max(stress)), strict=True):
        close(row[4], axial, 2e-6)
        close(row[3], hoop)
        close(row[6], math.sqrt(axial**2 + hoop**2 - axial * hoop), 2e-6)
    with (HERE / "fixtures" / "codeware-part5-stepped-abaqus.csv").open(newline="", encoding="ascii") as handle:
        solver_row, = csv.DictReader(handle)
    solver = {key: float(value) for key, value in solver_row.items()}
    close(solver["bore_area"], bore_area, .0002)
    close(solver["axial_force"], force + thrust, .0002)
    close(solver["moment_x"], mx + (force + thrust) * cy, .001)
    close(solver["moment_y"], my + (force + thrust) * cx, .002)
    for row, key in zip(rows, ("flaw_stress_min", "flaw_stress_max"), strict=True):
        assert abs(row[4] - solver[key]) < .001


DEPTH_RASTER = (0,0,0,0,0,0,0,
                0,4,0,0,0,4,999,
                0,0,6,0,0,0,0,
                0,0,0,0,0,0,0,
                0,4,0,0,0,0,0)


def verify_part6_image_and_mesh():
    rows = part6_detect_depth_image(DEPTH_RASTER, 7, 5, 2, 3, .5, 0, 2, 101, 200, 999)
    assert rows[0][:3] == ["P1", 104, 204.5] and rows[0][4:] == [3, 2, 12, "Complete footprint"]
    close(rows[0][3], math.hypot(4, 6))
    assert [row[-1] for row in rows[1:]] == ["Adjacent to missing data", "Touches image edge"]
    assert part6_detect_depth_image(DEPTH_RASTER, 7, 5, 2, 3, .5, 0, 4, nodata=999) == []
    raises(part6_detect_depth_image, DEPTH_RASTER, 7, 5, 2, 3, .5, -1, 2)
    coarse = "arc_length,load_factor,radial_displacement\n0,0,0\n.1,.8,.5\n.2,.81,1.0\n.3,.812,1.5"
    fine = coarse.replace(".81,1.0", ".809,1.0")
    summary, reports = part6_compare_riks_meshes(coarse, fine, 25, .75, 1.25, 2)
    assert summary["within_tolerance"]
    close(reports[0][1], 25 * .805)
    raises(part6_compare_riks_meshes, coarse, fine, 25, .75, 1.75, 2)
    grid = (HERE / "fixtures" / "abaqus-opposing-pit-grid.csv").read_text(encoding="utf-8")
    deck, mesh = part6_abaqus_pit_analysis(grid, 100, 5, 3, 200000, .3, 250, 25, 1.2, 2, 2, True)
    assert mesh["symmetry"] and (mesh["nodes"], mesh["elements"]) == (260, 144)
    assert "*Equation\n2\nGAUGE_0, 1" in deck
    bending_deck, bending_mesh = part6_abaqus_pit_analysis(grid, 100, 5, 3, 200000, .3, 250, 25,
                                                           1.2, 2, 2, True, "C3D8I")
    assert bending_mesh["element_type"] == "C3D8I"
    assert bending_deck == deck.replace("type=C3D8,", "type=C3D8I,")
    raises(part6_abaqus_pit_analysis, grid, 100, 5, 3, 200000, .3, 250, 25, 1.2, 2, 2, True, "C3D20")
    raises(part6_abaqus_pit_analysis, grid.replace("60,30,0,0", "60,30,0,1"),
           100, 5, 3, 200000, .3, 250, 25, 1.2, 2, 2, True)
    fixtures = HERE / "fixtures" / "abaqus-part6"
    uniform = (fixtures / "uniform_benchmark.csv").read_text(encoding="utf-8")
    result, _ = part6_riks_pressure_trace(uniform, 25)
    close(result["peak_recorded_pressure"], 2 * 250 / math.sqrt(3) * math.log(53/51), .002)
    comparison = (fixtures / "pit_refined.csv").read_text(encoding="utf-8")
    original_mesh = (fixtures / "pit_coarse.csv").read_text(encoding="utf-8")
    alternative_mesh = (fixtures / "pit_alternate.csv").read_text(encoding="utf-8")
    coarse_check, _ = part6_compare_riks_meshes(original_mesh, comparison, 25, .8, 1.2, 2)
    fine_check, _ = part6_compare_riks_meshes(alternative_mesh, comparison, 25, .8, 1.2, 2)
    assert not coarse_check["within_tolerance"] and fine_check["within_tolerance"]
    close(fine_check["max_mesh_difference_percent"], .6803140515910879)
    later, estimates = part6_compare_riks_meshes(alternative_mesh, comparison, 25, 1.6, 2.3, 2)
    assert later["within_tolerance"]
    close(later["max_mesh_difference_percent"], .507339256614811)
    close(estimates[1][2], 21.232241126902608)


def verify_part6_brick_formulation():
    fixtures = HERE / "fixtures" / "abaqus-part6"
    standard, coarse, fine, alternate, standard_work, fine_work, alternate_work = (
        (fixtures / name).read_text(encoding="ascii") for name in (
            "pit_refined.csv", "pit_coarse_c3d8i.csv", "pit_refined_c3d8i.csv", "pit_alternate_c3d8i.csv",
            "pit_refined_c3d8_work.csv", "pit_refined_c3d8i_work.csv", "pit_alternate_c3d8i_work.csv"))
    coarse_check, _ = part6_compare_riks_meshes(coarse, fine, 25, .8, 1.2, 2)
    assert not coarse_check["within_tolerance"]
    for start, end in ((.8, 1.2), (1.6, 2.3)):
        mesh, _ = part6_compare_riks_meshes(fine, alternate, 25, start, end, 2)
        assert mesh["within_tolerance"] and mesh["max_mesh_difference_percent"] < .3
        for riks, work in ((standard, standard_work), (fine, fine_work), (alternate, alternate_work)):
            method, _ = part6_compare_physical_test(riks, work, 25, start, end, .05)
            assert method["within_tolerance"]
        formula, differences = part6_compare_physical_test(standard, fine_work, 25, start, end, 2)
        assert not formula["within_tolerance"] and min(row[-1] for row in differences) > 8
    uniform = (fixtures / "uniform_c3d8i.csv").read_text(encoding="ascii")
    result, _ = part6_riks_pressure_trace(uniform, 25)
    close(result["peak_recorded_pressure"], 2 * 250 / math.sqrt(3) * math.log(53/51), .002)


def verify_part6_dnv_test1():
    fixtures = HERE / "fixtures" / "abaqus-part6"

    def read(name):
        with (fixtures / f"dnv-96-3393-test1-{name}.csv").open(newline="", encoding="ascii") as handle:
            return [[float(value) for value in row.values()] for row in csv.DictReader(handle)]

    measured = read("measured")
    assert len(measured) == 8 and measured[-1] == [110.9, 319, 1814, 152, 657]
    for label in "abc":
        calculated = read(label)
        for observed, modeled in zip(measured[1:], calculated[1:], strict=True):
            close(modeled[0], observed[0])
            local_hoop = modeled[2] / (observed[2] - measured[0][2]) - 1
            sound_hoop = modeled[4] / (observed[4] - measured[0][4]) - 1
            # Preserve the measured disagreement at the defect in the regression.
            assert -.36 < local_hoop < -.30 and abs(sound_hoop) < .05


TEST_MODEL_PRESSURE = "arc_length,load_factor,radial_displacement\n0,0,0\n.1,.4,.5\n.2,.8,1.0"
TEST_MEASURED_PRESSURE = "radial_displacement,pressure\n0,0\n.3,6\n.75,15\n1,20"


def verify_part6_physical_test_comparison():
    from engine import part6_compare_limit_load

    summary, rows = part6_compare_physical_test(TEST_MODEL_PRESSURE, TEST_MEASURED_PRESSURE, 25, .25, 1, 2)
    assert summary["within_tolerance"]
    assert [row[0] for row in rows] == [.25, .3, .5, .75, 1]
    assert all(math.isclose(row[1], row[2]) for row in rows)
    more_pressure = TEST_MEASURED_PRESSURE.replace(".75,15", ".75,17")
    mismatch, rows = part6_compare_physical_test(TEST_MODEL_PRESSURE, more_pressure, 25, .25, 1, 2)
    assert not mismatch["within_tolerance"]
    close(mismatch["max_absolute_error_percent"], 100 * (1 - 15/17))
    raises(part6_compare_physical_test, TEST_MODEL_PRESSURE, TEST_MEASURED_PRESSURE, 25, .25, 1.1, 2)
    raises(part6_compare_physical_test, TEST_MODEL_PRESSURE,
           TEST_MEASURED_PRESSURE.replace(".75,15", ".2,15"), 25, .25, 1, 2)
    # Use the independently calculated annulus limit, including the full selected pressure band.
    uniform = (HERE / "fixtures" / "abaqus-part6" / "uniform_benchmark.csv").read_text(encoding="ascii")
    exact_limit = 2 * 250 / math.sqrt(3) * math.log(53 / 51)
    comparison, rows = part6_compare_limit_load(uniform, exact_limit, 25, .08, .09, .2)
    assert comparison["within_tolerance"] and [rows[0][0], rows[-1][0]] == [.08, .09]
    comparison, _ = part6_compare_limit_load(uniform, exact_limit, 25, .06, .09, .2)
    assert not comparison["within_tolerance"]
    raises(part6_compare_limit_load, uniform, exact_limit, 25, .09, .06, .2)
    raises(part6_compare_limit_load, uniform, 0, 25, .06, .09, .2)


INDEPENDENT_BULGES = ",".join(BULGE_COLUMNS) + "\n300,100,100,130,12"
INDEPENDENT_NOZZLES = ",".join(NOZZLE_COLUMNS) + "\n600,15,84,4,50\n800,250,110,6,70"
INDEPENDENT_MESH = (500, 1100, 10, 200000, .3, 115)
INDEPENDENT_MAT = ",".join(MAT_LOADS) + "\nOperating,240,-10\nDesign,250,-10\nAbove cap,251,-10"
INDEPENDENT_MAT_CURVE = "stress_ratio,temperature_reduction\n.558,74\n.671,63\n.699,60"
INDEPENDENT_MAT_BASIS = (31, -155, 30, 45.125, .875, 18600, 1, 250, "Thickness")
INDEPENDENT_CREEP_COEFFICIENTS = (43.981719, -.84656117, -40.483005, .26236081, 15.37365, .049673781, .66049429)
INDEPENDENT_CREEP_BASIS = (20, 1, 7, 900, 1200)
INDEPENDENT_CREEP = ",".join(CREEP_LOADS) + "\n" + "\n".join(
    f"{block},{hours},{temp},{stress},{stress / 2},0" for block, (hours, temp, stress) in enumerate(
        zip((43800, 43800, 41640, 336, 1824, 43800), (1130, 1130, 1130, 1200, 1130, 1130),
            (2.943, 3.223, 3.542, 3.545, 3.56, 3.973)), 1))
INDEPENDENT_FIRE = "location,measured_hb,baseline_hb\nExposed,132,152\nComparison,152,152"
INDEPENDENT_FIRE_CURVE = "brinell,tensile_strength\n132,65000\n152,75000"
INDEPENDENT_FIRE_BASIS = (4, 17500, 17500, 75.0925, .47, .85, 1)
INDEPENDENT_REINFORCEMENT = "source,available_area,source_allowable\nShell,100,100\nNozzle,60,75\nPad,20,120"
INDEPENDENT_OVAL_SURVEY = "angle_deg,measured_radius_mm,reference_radius_mm\n" + "\n".join(
    f"{angle},{500 + 3*math.cos(math.radians(2*angle))},500" for angle in range(0, 360, 30))
INDEPENDENT_OVAL_BASIS = (3, 495, 10, .2, 200000, .3, 1, 15, 1, .9)


def verify_independent_calculations():
    # Independent analytical second-harmonic ring solution.
    result, rows = roundness_strength(INDEPENDENT_OVAL_SURVEY, *INDEPENDENT_OVAL_BASIS)
    close(result["rms_residual"], 0)
    stress = .2 * (495 / 10 + .6)
    bending = stress * 1.8 / (1 + 4 * (1 - .3**2) * .2 / 200000 * (495 / 10)**3)
    close(rows[0][6], bending)
    close(result["rsf"], 15 / (stress + bending), 4e-6)
    assert not result["within_rsf"]
    raises(roundness_strength, INDEPENDENT_OVAL_SURVEY.replace("30,", "31,", 1), *INDEPENDENT_OVAL_BASIS)
    with (HERE / "fixtures/abaqus-roundness.csv").open(newline="", encoding="ascii") as handle:
        _, circular, _, oval_mid, oval_fine = list(csv.DictReader(handle))
    close(float(circular["mean_hoop_mpa"]), 10, .004)
    close(float(oval_mid["peak_bending_mpa"]), float(oval_fine["peak_bending_mpa"]), .001)
    close(bending, float(oval_fine["peak_bending_mpa"]), .01)

    # PTB-14 Example 8.5 Table E8.5-1. Use the real Nyquist term once.
    radii = (83.90, 85.65, 88.65, 93.90, 101.27, 108.52, 116.52, 125.52, 133.02, 141.15, 146.15, 148.52,
             148.40, 145.15, 140.15, 132.27, 124.27, 114.77, 106.27, 99.27, 94.52, 89.15, 85.40, 83.65)
    survey = INDEPENDENT_OVAL_SURVEY.splitlines()[0] + "\n" + "\n".join(
        f"{15*i},{25.4*r},{25.4*114}" for i, r in enumerate(radii))
    example, profile = roundness_strength(survey, 12, 25.4*114.125, 25.4*1.375, 265, 27520000, .3, 1, 23200, 3, .9)
    first, second = example["coefficients"][:2]
    close(first[1] / 25.4, -32.0762, 3e-5)
    close(first[2] / 25.4, 4.8868, 6e-5)
    close(second[1] / 25.4, 2.1673, .002)
    close(profile[0][5], 22154, 4e-5)
    close(example["base_mawp"], 277.5, .0002)
    assert example["within_rsf"] and example["rsf"] == 1

    # PTB-14 Example 3.4, warm-side curve segment with qualified PWHT adjustment.
    operating, design, blocked = brittle_envelope(INDEPENDENT_MAT, INDEPENDENT_MAT_CURVE, *INDEPENDENT_MAT_BASIS)
    assert operating[3:5] == [1, -11] and blocked[6:8] == [None, None]
    close(operating[5], .671, .001)
    close(operating[6], -32, .002)
    close(design[6], -29, .002)
    close(operating[8], 250)
    close(master_curve_toughness(0, 0, 25.4, .5), 100, .003)
    close(weld_residual_membrane(38, 10, .3), 14.4)  # PTB-14 Example 3.11
    raises(master_curve_toughness, 51, 0, 25.4, .05)

    # The two rounded stress/time ordinates are from the two components of
    # Example 10.1 at the same 975 °F assessment temperature.
    isotherm = "stress_ksi,permissible_hours\n9.049,2293.3\n9.091,2231.8"
    screen = creep_excursion(isotherm, True, 82.6, 950, 20, True, 60, .375, .1, 0, 1)
    assert screen[0] == 975 and screen[-1].startswith("Meets")
    close(screen[3], 9.091, 1e-4)
    close(screen[4], 4.504, 1e-4)
    close(screen[7], 2231.8, .001)
    raises(creep_excursion, isotherm, False, 82.6, 950, 20, True, 60, .375, .1, 0, 1)
    damage, rows = creep_rupture(INDEPENDENT_CREEP, INDEPENDENT_CREEP_COEFFICIENTS, *INDEPENDENT_CREEP_BASIS)
    for row, expected in zip(rows, (.1160, .1659, .2370, .0223, .0106, .4279), strict=True):
        assert abs(row[-2] - expected) < .0003
    close(damage, .9797, 5e-4)
    close(rows[0][6], 2.7665, 1e-5)
    close(rows[0][7], 40.667, 1e-5)
    close(rows[0][8], 10**5.5769, 5e-4)
    routine = abaqus_creep_subroutine(1.6e-16, 5, -.2)
    assert max(map(len, routine.splitlines())) <= 72 and "T1=TIME(3)" in routine and "DECRA(5)=AN*DECRA(1)/Q" in routine
    raises(abaqus_creep_subroutine, 1.6e-16, 5, -1)

    # Example 11.2 fire allowables and arithmetic of its printed hoop formula.
    fire = fire_pressure(INDEPENDENT_FIRE, INDEPENDENT_FIRE_CURVE, *INDEPENDENT_FIRE_BASIS)
    assert fire[:3] == [132, 65000, 16250]
    close(fire[3], 86.12826619082051)
    assert fire[-1] == fire[3]
    raises(fire_pressure, INDEPENDENT_FIRE.replace("132,152", "131,152"), INDEPENDENT_FIRE_CURVE, *INDEPENDENT_FIRE_BASIS)
    meets, rows = fire_reinforcement(INDEPENDENT_REINFORCEMENT, 100, 165)
    assert meets and [row[4] for row in rows] == [100, 45, 20]
    assert not fire_reinforcement(INDEPENDENT_REINFORCEMENT, 100, 165.01)[0]
    # PTB-14 Example 4.6 provides the individually allowed construction-code areas.
    published = "source,available_area,source_allowable\nShell,1.239,1\nNeck,1.338,1\nNeck weld,.141,1"
    published += "\nPad weld,.141,1\nPad,1.625,1"
    meets, rows = fire_reinforcement(published, 1, 3.709)
    assert meets
    close(rows[0][-1], 4.484)


def verify_independent_nozzle_geometry():
    deck, summary = bulged_nozzle_deck(INDEPENDENT_BULGES, INDEPENDENT_NOZZLES, *INDEPENDENT_MESH)
    blocks = deck.split("*Element, type=S4R, elset=")
    nodes = [tuple(map(float, line.split(",")[1:])) for line in blocks[0].split("*Node\n")[1].splitlines()]
    groups = [tuple(tuple(map(int, line.split(",")[1:])) for line in block.split("*", 1)[0].splitlines()[1:])
              for block in blocks[1:]]
    assert len(nodes) == summary["nodes"] and sum(map(len, groups)) == summary["elements"]
    assert len(groups) == 3 and summary["nozzles"] == 2
    center = [math.hypot(x, y) for x, y, z in nodes if z == 300 and
              math.isclose(math.degrees(math.atan2(y, x)), 100, abs_tol=1e-7)]
    assert len(center) == 1
    close(center[0], 512)
    edges = Counter(tuple(sorted((a, b))) for group in groups for cell in group
                    for a, b in zip(cell, (*cell[1:], cell[0])))
    assert max(edges.values()) == 2
    for branch, z, angle, dia, wall, projection in ((groups[1], 600, 15, 84, 4, 50), (groups[2], 800, 250, 110, 6, 70)):
        theta = math.radians(angle)
        opens = set(index for cell in branch for index in cell
                    if math.isclose(nodes[index - 1][0] * math.cos(theta) + nodes[index - 1][1] * math.sin(theta),
                                    500 + projection, abs_tol=1e-7))
        assert len(opens) >= 8
        for index in opens:
            x, y, vertical = nodes[index - 1]
            close(math.hypot(y * math.cos(theta) - x * math.sin(theta), vertical - z), (dia - wall) / 2)
    raises(bulged_nozzle_deck, INDEPENDENT_BULGES, INDEPENDENT_NOZZLES.replace("800,250", "610,15"), *INDEPENDENT_MESH)


FAD_CASE = ",".join(shared.FAD_COLUMNS) + "\nPTB9.5,15.6131,27.2502,1.173925,16.929,38,53.5231,1.2"
SPAN_CASE = (24, .508, .02, 207, 350, 1200, 0)
CRACK_PLATE_CASE = (200, 350, 20, 20, 200000, .3, 50, 1)
SN_CASE = "stress_range_mpa,allowable_cycles\n10,100000000\n50,1000000\n100,100000\n200,10000"
GOUGE_CASE = ",".join(shared.GOUGE_COLUMNS) + "\nG1,508,12.7,.5,3,35,274.8076,175.9808,300,1000,6.3,137.9,1,.4,.9"
DENT_CASE = ",".join(shared.DENT_COLUMNS) + "\nDG1,508,12.7,.5,25.4,17.78,65,1.27,.8,300,1000,6,137.9,1,.4,290,414,207000,27,.9"
DENT_1183_SPECTRUM = ",".join(shared.DENT_SPECTRUM) + "\nBlock 1,.1,.2,90,6.0873,-.773"
DENT_1183_QUADRANTS = ",".join(shared.DENT_QUADRANTS) + "\n" + "\n".join(
    f"{ax}-{tr},{a10},{a15},{t15},{a30},{a75},{l10},{l15},{l30},{l50},{l75},{t70},{t75},{t80}"
    for ax, a10, a15, a30, a75, l10, l15, l30, l50, l75 in (
        ("US", 17009, 13463, 6341, 412, 990, 840, 520, 260, 125),
        ("DS", 16771, 12890, 5875, 431, 1000, 860, 540, 315, 160))
    for tr, t15, t70, t75, t80 in (("CW", 1735, 52, 47, 41), ("CCW", 2291, 104, 95, 85)))


def verify_dependent_calculations():
    # PTB-14 Example 9.5, primary, secondary and collapse inputs at the deepest point.
    row, = shared.fracture_batch(FAD_CASE)
    close(row[-4], .4455, 2e-4)
    close(row[-3], .8894, 2e-4)
    close(row[-2], .9688, 2e-4)
    assert row[-1] == "Inside FAD"
    assert shared.fracture_fad(0, 0, 1, 450, 250, 100, 1.2)[-1] == "Outside FAD"

    ksi, inch = 6.894757293168, .0254
    q = 1 + 1.464 * (.2 / 1.6)**1.65
    inputs = [.2*inch, q, 1.191824, 0, 0, 0, 0, (2 * .275 * 61**2 / (61**2 - 60**2))*ksi,
              0, 0, 0, 0, 29.52*ksi, 0, 0, 0, 0, 0, 0, 1.173925, 16.929*ksi, 38*ksi,
              53.5231*ksi*math.sqrt(inch), 1.2]
    poly_case = ",".join(shared.METHOD_A_COLUMNS) + "\nExample,KCSCLE2,PTB-14 9.5," + ",".join(map(str, inputs))
    row, = shared.fracture_method_a(poly_case)
    close(row[-6] / (ksi*math.sqrt(inch)), 15.6131, 2e-4)
    close(row[-5] / (ksi*math.sqrt(inch)), 27.2502, 2e-4)
    for geometry in shared.FRACTURE_GEOMETRIES:
        assert shared.fracture_method_a(poly_case.replace("KCSCLE2", geometry))[0][1] == geometry
    raises(shared.fracture_method_a, poly_case.replace("KCSCLE2", "unknown"))

    # The simple J history makes Jcrit = 40.95 N/mm and the J crossing
    # occurs earlier than either the primary elastic K or collapse limit.
    j = "load,j_ep_n_mm,k_el_mpa_sqrt_m,reference_mpa\n0,0,0,0\n4,20,45,100\n8,60,75,200"
    maximum, rows = shared.fracture_method_c(j, 200000, .3, 300, math.sqrt(40.95*200000/910), 1.2)
    close(maximum, 6.095)
    close(rows[1][-2], 45 / math.sqrt(20*200000/910))
    assert rows[-1][-1] == "Outside evaluated limits"
    raises(shared.fracture_method_c, j.replace("8,60", "8,10"), 200000, .3, 300, 100, 1.2)

    # Part 7 Example 7.1 Area 4 with dimensions converted from inches.
    mm = 25.4
    records = [(0,7,0,4.5,.25,.55,28,50), (29,30,0,1,.3,.4,28,50)]
    hic = ",".join(shared.HIC_COLUMNS) + "\n" + "\n".join(
        name + "," + ",".join(str(value*mm) for value in fields) for name, fields in zip(("A4", "B"), records))
    basis = (1.125*mm, 96.25*mm, .8, 403, .9, True)
    result = shared.hic_groups(hic, *basis)
    close(result[0][9], .9403, 2e-4)
    assert result[0][-1] == "Supply both Part 9 directions"
    cases = ",".join(shared.FAD_COLUMNS) + "\nHIC-A4-axial,40,0,1,120,250,100,1.2\nHIC-A4-circ,30,0,1,120,250,100,1.2"
    assert shared.hic_groups(hic, *basis, cases, 487, damage_controlled=True)[0][-1] == "Screened pressure limit 403"
    assert "prevented or limited" in shared.hic_groups(hic, *basis, cases, 487)[0][-1]
    close_cluster = ",".join(shared.HIC_COLUMNS) + "\nC,0,20,0,15,2,4,200,500\nD,21,40,0,15,2,4,200,500"
    combined, = shared.hic_groups(close_cluster, 10, 400, .8, 4, .9, False)
    assert combined[:3] == ["HIC-C", "C; D", 40.]

    fatigue = "asset,block,cycles,stress_range_mpa\nP1,A,50000,50\nP1,B,10000,100\nP2,A,1000,100"
    usage = shared.fatigue_sn(fatigue, SN_CASE)
    close(usage[0][-1], .15)
    close(usage[2][-1], .01)
    raises(shared.fatigue_sn, fatigue.replace("1000,100", "1000,300"), SN_CASE)
    methodc, = shared.fatigue_method_c_screen(",".join(shared.FATIGUE_SCREEN_COLUMNS) +
                                            "\n8.6,full_pressure,1,1,69,4656")
    close(methodc[-2], 69/4656)
    assert methodc[-1] == "Meets entered screening limits"
    growth = "block,cycles,minimum_mpa,maximum_mpa\nRun,1000,0,100"
    row, = shared.fatigue_crack_growth(growth, 3, 10, 1.1, 1, 1e-8, 2, 0, 350, 130, 1.2)
    close(row[6], 3 * math.exp(1000 * 1e-8 * math.pi * 110**2))
    limited, = shared.fatigue_crack_growth(growth, 3, 3.01, 1.1, 1, 1e-8, 2, 0, 350, 130, 1.2)
    assert limited[4] < 1000 and limited[6] == 3.01 and limited[-1] == "Qualified depth limit reached"
    # PTB-14 Example 9.8 first growth increment. Compare depth only, with
    # the published initial driving force and fixed geometry over 100 cycles.
    k_conversion = ksi * math.sqrt(inch)
    first_stress = 15.6131 * k_conversion / math.sqrt(math.pi * .2 * inch)
    row, = shared.fatigue_crack_growth(growth.replace("1000,0,100", f"100,0,{first_stress}"),
        5.08, 5.2, 1, 16.929*ksi/first_stress, 8.61e-10*inch/k_conversion**3, 3,
        1.8*k_conversion, 38*ksi, 53.5231*k_conversion, 1.2, 27.2502*1.173925*k_conversion)
    close((row[6]-5.08)/25.4, 3.277e-4, .003)

    dent, = shared.part12_dents(DENT_CASE, True)
    close(dent[-3], .6413, 2e-4)
    close(dent[-2], 4.8122, 2e-4)
    assert dent[-1].startswith("Above")
    gouge, = shared.part12_dressed_gouges(GOUGE_CASE, True)
    close(gouge[-3], .8241, 2e-4)
    close(gouge[-2], 6.1838, 2e-4)
    gltf, = shared.dent_fatigue("case,stress_range_mpa,stress_concentration,uts_mpa,confidence_factor,weld_multiplier,applied_cycles"
                              "\nPTB12.2,44.3454,5.6961,414,6.42,1,1000")
    # The printed equation and operands in 12.2 give 747.3 cycles, not
    # the adjacent printed result of 40,855. Retain the calculation basis.
    close(gltf[-2], 747.30681)
    api1183 = shared.dent_1183_restrained(DENT_1183_QUADRANTS, DENT_1183_SPECTRUM, 812.8, 7.9248, 28.5, 358)
    close(api1183[0][3], 37.49, 2e-4)
    close(api1183[0][7], 10.81, .002)
    close(api1183[0][-3], 194085, .002)

    caliper = ",".join(shared.CALIPER_COLUMNS) + "\n" + "\n".join(
        f"{z},{angle},{254 if z else 249}" for z in (-50, 0, 50) for angle in range(0, 360, 45))
    rows = shared.dent_caliper(caliper, 254, 10)
    assert rows[0][-1] is None and rows[8][3] == 5
    close(rows[8][4], .004)
    close(rows[8][5], 1/249)
    raises(shared.dent_caliper, caliper.rsplit("\n", 1)[0], 254, 10)

    span = shared.free_span(*SPAN_CASE)
    close(span[5], .0273915398)
    close(span[6], 86400)
    close(span[8], 2.00533828)
    assert shared.free_span(*SPAN_CASE[:-1], span[3])[8] is None
    compressed = shared.free_span(*SPAN_CASE[:-1], span[3] / 2)
    close(compressed[8], span[8] / math.sqrt(2))
    response = "reduced_velocity,amplitude_over_diameter\n2,.1\n8,.1"
    viv = f"block,current_m_s,exposure_hours\nCase,{4 * span[8] * SPAN_CASE[1]},1"
    row, = shared.span_viv(viv, response, SN_CASE, *SPAN_CASE[:5], SPAN_CASE[-1], 1)
    close(row[4], 4)
    close(row[5], .0508)
    close(row[7], span[8]*3600)
    close(row[9], row[7] / row[8])


def dependent_extension_examples():
    """Runnable examples for the calculation functions and app CSV handlers."""
    def table(columns, *rows):
        return "\n".join(",".join(map(str, row)) for row in (columns, *rows))

    ksi = 6.894757293168
    q = 1 + 1.464 * (.2 / 1.6)**1.65
    good_case = ("A", "Inside-base", 5.08, 40.64, 2*.275*61**2/(61**2 - 60**2)*ksi, 0, 0, 0, 0,
                 29.52*ksi, 0, 0, 0, 0, 0, 0, 1.173925, 16.5*ksi, 38*ksi, 53.5231*ksi*math.sqrt(.0254), 1.2)
    circum_q = 1 + 1.464 * (4 / 7.5)**1.65
    library = table(extensions.FRACTURE_LIBRARY, ("Inside-base", "KCSCLE2", "PTB-14 9.5 uniform stress", 5.08,
                   40.64, 1, q, .2, 1.191824, 0, 0, 0, 0, 16927.1865/16500),
                   ("Full-ring", "KCSCCL2", "PTB-14 9.6", 3, math.pi * 249.235, 1, 1, 3/9.53,
                    1.575783, .845760, .603165, .478949, .418926, 1),
                   ("Outside-base", "KCSCCE2", "PTB-14 9.7 deepest point", 4, 7.5, 1, circum_q, 4/9.53,
                    1.1907, .7396, "", "", "", 1))
    full_ring = ("B", "Full-ring", 3, math.pi * 249.235, 75.5152, -.7563, 0, 0, 0,
                 61.8, 12.36, 1520.28, -3457.71, 2172.27, 0, 0, 1.123271, .453462*240, 240, 68.9801, 1.25)
    # Use the 9.7 input stress table. The later printed substitution mistypes its cubic term.
    outside = ("C", "Outside-base", 4, 7.5, 55.3569, 0, 0, 0, 0,
               61.8, 12.36, 1520.28, -3457.71, 2172.27, 1.1697*20.1583*math.sqrt(math.pi*.004/circum_q),
               0, 1, 121.9209, 240, 68.9801, 1.25)
    ref = table(extensions.AXIAL_REFERENCE, ("PTB-14-9.5", 60*25.4, 25.4, 5.08, 40.64, .275*ksi))
    hic = table(shared.HIC_COLUMNS, ("H1", 0, 100, 0, 40, 3, 6, 100, 500))
    indications = table(extensions.HYDROGEN_INDICATIONS, ("B1", "blister", 0, 90, 0, 80, 3, 7, 100, 500),
                        ("S1", "sohic", 200, 230, 0, 30, 1, 11, 20, 500))
    blisters = table(extensions.HYDROGEN_GEOMETRY, ("B1", "Inside", 12, "", 4, "no", "no", "yes", "Screening example"))
    fad_cases = table(shared.FAD_COLUMNS, ("S1-axial", 18, 0, 1, 100, 250, 80, 1.2),
                      ("S1-circ", 15, 0, 1, 70, 250, 80, 1.2))
    fatigue = table(extensions.METHOD_C_LOADS, ("F1", "full_pressure", 69, 0, 0, 0, 1.2, 1),
                    ("T1", "mechanical", 25, 8, 10, 50, 1.3, 1))
    front = table(extensions.FRONT_NODES, *((a, c, .1 + .05*a, .15, 1) for a in (1, 8) for c in (2, 12)))
    growth = table(shared.GROWTH_COLUMNS, ("G1", 100, 0, 100))
    shapes = table(extensions.DENT_SHAPE_COLUMNS, *((key, 2725.8, 308.37, 688.84, 28.64, 12.099, 22.082,
                   477.17, 172.3, 70.497, 35.899, 26.15, 82.992, 28.955, 25.267, 21.579, 17.605, 0, 0)
                  for key in ("US-CW", "US-CCW", "DS-CW", "DS-CCW")))
    bins = table(extensions.DENT_SHAPE_LOADS, ("one", "shallow_restrained", .1, .2, 157, 6.342043, -.82187, 1, 1, "Annex A.4"),
                 ("two", "shallow_restrained", .2, .4, 55, 6.248888, -1.01345, 1, 1, "Annex A.4"),
                 ("three", "shallow_restrained", .3, .6, 36, 5.831431, -.83388, 1, 1, "Annex A.4"))
    span = (*SPAN_CASE[:5], 0)
    modal_blocks = table(extensions.MULTIMODE_BLOCKS, ("V1", 1, 4, 1, .7), ("V1", 2, 4, 1, .3))
    modal_curves = table(extensions.MODAL_CURVE, (1, .5, .06), (1, 8, .06), (2, .5, .045), (2, 8, .045))
    modal_history = table(extensions.SPAN_MODAL_HISTORY, (0,1,0), (0,2,0), (1,1,.01), (1,2,.007), (2,1,0), (2,2,0))
    wave = table(extensions.WAVE_BLOCKS, ("W1", 2, .4, .6, 1, 1025, 1, 1.5, .05))
    published = (HERE / "fixtures" / "free-span-viv-ormen-lange.csv").read_text(encoding="utf-8")
    return {
        "fracture_library": (extensions.fracture_library_cases,
                             (table(extensions.FRACTURE_CASES, good_case, full_ring, outside), library), "kr"),
        "axial_reference": (extensions.axial_cylinder_reference, (ref,), "reference_mpa"),
        "hic_circ": (extensions.hic_circumferential, (hic, 12, 508, .8, 2, .9, False, "", 8, True, 140, 1, 1, "Vessel", None),
                     "combined_pressure_limit"),
        "hydrogen_advanced": (extensions.hydrogen_advanced, (indications, blisters, fad_cases, 12, 508, 4, 140, .9, 96, True,
                              "Entered operating load and hydrogen-service toughness"), "equivalent_lta_mpa"),
        "method_c_screen_derived": (extensions.fatigue_method_c_derived, (fatigue, SN_CASE, 100), "allowable_cycles"),
        "growing_front": (extensions.fatigue_growing_front, (growth, front, 2, 4, 1e-7, 2e-7, 1, 0, 350, 130, 1.2), "final_depth_mm"),
        "dent_shallow_unrestrained": (extensions.dent_shape_fatigue, (shapes, bins, 24*25.4, .281*25.4, .015*24*25.4,
                                      358, 0, True), "governing_bin_cycles"),
        "span_viv_modes": (extensions.span_viv_multimode, (modal_blocks, modal_curves, SN_CASE, *span), "antinode_amplitude_m"),
        "span_modal_history": (extensions.span_simultaneous_fatigue, (modal_history, SN_CASE, 24, .508, 207, .25, 100), "range_mpa"),
        "span_wave": (extensions.span_wave_response, (wave, SN_CASE, *span, 5), "drag_harmonic_n_m"),
        "span_benchmark": (extensions.span_benchmark, (published,), "signed_error_percent"),
    }


def verify_dependent_extensions():
    cases = dependent_extension_examples()
    rows = {key: method(*inputs) for key, (method, inputs, _) in cases.items()}
    close(rows["axial_reference"][0][-1] / 6.894757293168, 16.9271865, 5e-5)
    close(rows["fracture_library"][0][-8], .8894, 2e-4)
    close(rows["fracture_library"][1][-8], .40246, 2e-4)
    close(rows["fracture_library"][2][-11], 8.1403, 2e-4)
    close(rows["fracture_library"][2][-10], 12.3804, 2e-4)
    method, (cases_a, grid), _ = cases["fracture_library"]
    for geometry in shared.FRACTURE_GEOMETRIES:
        assert method(cases_a, grid.replace("KCSCLE2", geometry))[0][1] == geometry
    raises(method, cases_a.replace("5.08,40.64", "6,40.64"), grid)
    close(rows["hic_circ"][0][-3], 9.6)
    assert rows["hic_circ"][0][-2:] == ["Outside", 2]
    assert rows["hydrogen_advanced"][0][9] > 0
    assert rows["hydrogen_advanced"][1][8] == "Both directions inside FAD at entered load"
    assert rows["hydrogen_advanced"][1][9] is None
    method, (typed, *basis), _ = cases["hydrogen_advanced"]
    linked = method(typed.replace("200,230", "95,125"), *basis)
    assert linked[0][-6:-1] == ["H-B1", 125, 80, 10, 0]
    assert linked[0][9] is None and linked[1][11].startswith("Interacting indications")
    close(rows["hydrogen_advanced"][0][-1], 8)
    close(rows["method_c_screen_derived"][0][8], 180)
    close(rows["method_c_screen_derived"][0][-3], 69 / (100000 * 1.8**(-math.log(10)/math.log(2))))
    close(rows["growing_front"][0][7], 4 * math.exp(.0005 * 100) - 2, 2e-5)
    close(rows["growing_front"][0][8], 4.3)
    close(rows["dent_shallow_unrestrained"][0][11], 30.57, 2e-4)
    close(rows["dent_shallow_unrestrained"][0][-3], 1600521, .002)
    close(1 / rows["dent_shallow_unrestrained"][0][-1], 1739.2, .002)
    method, (shapes, bins, *basis), _ = cases["dent_shallow_unrestrained"]
    unrestrained = shapes.replace("2725.8,308.37", "2725.8,2725.8").replace("172.3,70.497", "172.3,165")
    unrestrained_bins = ",".join(extensions.DENT_SHAPE_LOADS) + "\nA,unrestrained,.1,.2,100,6,-1,1,1,Test coefficients"
    close(method(unrestrained, unrestrained_bins, *basis)[0][17], 893793.870514)
    modes = rows["span_viv_modes"]
    close(modes[90][6], 2.00533828)
    close(modes[90][8], .508*.06)
    close(modes[181+90][-3], 0)  # mode 2 has a node at midspan
    assert modes[181+45][-2] > modes[181+45][-3] > 0
    simultaneous = rows["span_modal_history"]
    stress = 207000 * .508 / 2 * (math.pi/24)**2 * (.01/math.sqrt(2) + .007*4)
    close(simultaneous[0][1], stress)
    close(sum(row[3] for row in simultaneous), 100)
    waves = rows["span_wave"]
    close(waves[90][11], 1025 * .508 * .6 * .4)
    close(waves[90][12], 1025 * 1.5 * math.pi * .508**2 / 4 * .4 * math.pi)
    assert waves[90][13] > 0 and waves[0][-3] == 0
    assert len(rows["span_benchmark"]) >= 3
    assert {row[-1] for row in rows["span_benchmark"]} == {"Within entered tolerance", "Outside entered tolerance"}
    history = (HERE / "fixtures" / "abaqus-edge-crack-j.csv").read_text(encoding="utf-8")
    maximum, points = shared.fracture_method_c(history, 200000, .3, 250, 50, 1.2)
    close(maximum, 170.23870748)
    close(points[-1][1], 14.76)
    assert points[-1][-1] == "Outside evaluated limits"
    with (HERE / "fixtures" / "abaqus-dependent-extensions.csv").open(newline="", encoding="utf-8") as handle:
        results = {row["quantity"]: row for row in csv.DictReader(handle)}
    edge = results["mid_thickness_outer_k"]
    assert 0 < float(edge["reference"]) - float(edge["refined_or_reversal"]) < .05 * float(edge["reference"])
    contact = results["compressed_shoulder_nodes"]
    assert (int(contact["coarse"]), int(contact["refined_or_reversal"])) == (24, 0)


def nasa_two_front_growth():
    """Compare two-front growth shape with the 9% Ni specimen in NASA TP-1578 Figure 12."""
    with (HERE / "fixtures" / "two-front-growth-nasa-tp1578.csv").open(newline="", encoding="utf-8") as handle:
        start, *measured = list(csv.DictReader(handle))
    thickness = 12.
    initial_depth = thickness * float(start["a_over_t"])
    initial_length = initial_depth / float(start["measured_a_over_c"])
    for mark in measured:
        target = thickness * float(mark["a_over_t"])
        depths = [initial_depth + (target - initial_depth) * i / 24 for i in range(24)] + [target]
        grid = [",".join(extensions.FRONT_NODES)]
        for a in depths:
            for c in (initial_length + i * .3 for i in range(36)):
                ratio, depth_ratio = a / c, a / thickness
                shape = 1 + 1.464 * ratio**1.65
                m1 = 1.13 - .09 * ratio
                m2 = -.54 + .89 / (.2 + ratio)
                m3 = .5 - 1 / (.65 + ratio) + 14 * (1 - ratio)**24
                # The finite-width factor multiplies both K values and cancels in the shape relation.
                deepest = (m1 + m2 * depth_ratio**2 + m3 * depth_ratio**4) * math.sqrt(math.pi * a / (1000 * shape))
                surface = deepest * math.sqrt(ratio) * (1.1 + .35 * depth_ratio**2)
                grid.append(f"{a:.16g},{c:.16g},{deepest:.12g},{surface:.12g},1")
        block = ",".join(shared.GROWTH_COLUMNS) + "\nShape,10000000000,0,100"
        row, = extensions.fatigue_growing_front(block, "\n".join(grid), float(format(initial_depth, ".16g")),
                                               float(format(initial_length, ".16g")), 1e-10, .9**4 * 1e-10, 4,
                                               0, 500, 250, 1.2)
        assert row[-1] == "Qualified grid limit reached"
        close(row[7], target)
        yield float(mark["a_over_t"]), row[7] / row[8], float(mark["measured_a_over_c"]), float(mark["published_prediction_a_over_c"])


def verify_nasa_two_front_growth():
    values = list(nasa_two_front_growth())
    assert len(values) == 5
    assert max(abs(actual - predicted) for _, actual, _, predicted in values) < .025
    assert max(abs(actual - measured) for _, actual, measured, _ in values) < .06


def verify_edge_contour_convergence():
    data = HERE / "fixtures" / "abaqus-edge-crack-convergence.csv"
    with data.open(newline="", encoding="utf-8") as handle:
        full, coarse, medium, fine = list(csv.DictReader(handle))
    for quantity in ("k_contour_3_mpa_sqrt_mm", "j_contour_3_n_per_mm"):
        close(float(full[quantity]), float(medium[quantity]))
    assert float(coarse["k_contour_7_mpa_sqrt_mm"]) < 0  # Coarse outer contour is unusable.
    close(float(fine["j_contour_7_n_per_mm"]), float(medium["j_contour_7_n_per_mm"]), .02)
    close(float(fine["j_contour_6_n_per_mm"]), float(fine["j_contour_7_n_per_mm"]), .01)
    close(float(fine["k_contour_7_mpa_sqrt_mm"]), 469.14658, .03)
    close(float(medium["method_c_limit_mpa"]), float(fine["method_c_limit_mpa"]), .01)
    history = (HERE / "fixtures" / "abaqus-edge-crack-converged-j.csv").read_text(encoding="ascii")
    limit, _ = shared.fracture_method_c(history, 200000, .3, 250, 50, 1.2)
    close(limit, float(fine["method_c_limit_mpa"]))
    deck, nodes, elements = shared.abaqus_cracked_plate(200, 350, 20, 20, 200000, .3, 190, 3,
        "Single edge crack", "true_stress_mpa,plastic_strain\n250,0\n325,.01\n400,.05", opening_symmetry=True, contours=7)
    assert (nodes, elements) == (int(fine["nodes"]), int(fine["elements"]))
    assert "type=J, surface normal=BOTH, symm" in deck and "BOTTOM, P3" not in deck


def verify_published_span_cycle_count():
    # ASTM E1049 Figure 6, realized at midspan as two concurrent bending modes.
    stress = (-2, 1, -3, 5, -1, 3, -4, 4, -2)
    scale = 207000 * .508 / 2 * (math.pi / 24)**2
    history = [",".join(extensions.SPAN_MODAL_HISTORY)]
    for time, value in enumerate(stress):
        history.extend((f"{time},1,{60 * value / scale:.16g}", f"{time},3,{-40 * value / (9 * scale):.16g}"))
    sn = "stress_range_mpa,allowable_cycles\n100,1000000\n1000,1000"
    rows = extensions.span_simultaneous_fatigue("\n".join(history), sn, 24, .508, 207, .5, 1)
    tally = Counter()
    for _, stress_range, _, cycles, _, _, _ in rows:
        tally[round(stress_range)] += cycles
    assert tally == {300: .5, 400: 1.5, 600: .5, 800: 1, 900: .5}
    close(rows[-1][-1], sum(cycles * (amplitude / 100)**3 / 1e6 for amplitude, cycles in tally.items()))


def verify_published_hydrogen_geometry():
    mm = 25.4
    psi = .006894757293168
    # PTB-14 7.1 Area 4 only. The published longitudinal limit includes the global 0.85 efficiency.
    cases = ",".join(shared.HIC_COLUMNS) + "\nArea4," + ",".join(str(value * mm) for value in (0, 7, 0, 4.5, .25, .55, 28, 50))
    row, = extensions.hic_circumferential(cases, 1.125*mm, 96.25*mm, .8, 343*psi, .9, True, "", 8,
                                         True, 17500*psi, .85, .85, "Vessel", None)
    close(row[-3], .885*mm)
    assert row[-2] == "Outside" and row[-5] is None and row[-4] == "Supply both Part 9 directions"
    # PTB-14 7.2 Blister B. Run in isolation to test the projection criterion on the published specimen.
    boxes = ",".join(extensions.HYDROGEN_INDICATIONS) + "\nB,blister," + ",".join(str(value*mm) for value in
        (0, 5.5, 0, 5, .80, .90, 5, 20))
    geometry = ",".join(extensions.HYDROGEN_GEOMETRY) + f"\nB,Outside,{.30*mm},,{(.80-.125)*mm},no,no,yes,PTB-14 7.2 B"
    row, = extensions.hydrogen_advanced(boxes, geometry, "", 1.015*mm, 96.25*mm, 364*psi, 17500*psi,
                                        .9, 8*mm, True, "")
    close(row[-1], .5*mm)
    assert row[9] is None and row[11].startswith("Within supplied projection limit")


def verify_unrestrained_dent_life():
    # Zhu 2023 Table 1.4, one quadrant. XL and XH already include the pressure scaling.
    bins = ((.1, .2, 157, 70.10, 4.74, 6.061, -.423, 70.10, 190500),
            (.2, .4, 55, 57.52, 4.12, 5.238, -.358, 39.68, 46360),
            (.3, .6, 36, 54.44, 3.92, 4.786, -.339, 23.42, 20970))
    damage = 0.
    for pmin, pmax, cycles, low, high, log_a, exponent, reported_shape, reported_life in bins:
        weight = 1.5685 - 2.3053 * (.5 * (pmax**2 - pmin**2))**(1/3)
        shape, life = extensions._dent_shape_life(low, high, 1, weight, log_a, exponent)
        close(shape, reported_shape, .002)
        close(life, reported_life, .005)
        damage += cycles / life
    close(damage, .00373, .005)


def verify_creep_coupon():
    data = HERE / "fixtures" / "abaqus-creep-coupon.csv"
    with data.open(newline="", encoding="ascii") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 6
    previous_time = 0.
    for row in rows:
        time = float(row["time_s"])
        modeled = float(row["creep_strain"])
        expected = 1.6e-16 * 100**5 * time**.8 / .8
        assert time > previous_time
        close(float(row["exact_strain"]) / expected, 1., 1e-8)
        close(modeled / expected, 1., 1e-7)
        previous_time = time
    close(previous_time, 100.)


def verify_dependent_decks():
    crack, nodes, elements = shared.abaqus_cracked_plate(*CRACK_PLATE_CASE)
    assert nodes < 1000 and elements > 0 and "RIGHT_2, 1, 0, 0" in crack
    assert "TOP, P5, -50" in crack and "BOTTOM, P3, -50" in crack
    coordinates = crack.split("*Node\n")[1].split("*Element", 1)[0].splitlines()
    assert sum(line.endswith(", 0, 0, 0") for line in coordinates) == 2
    beam, span_nodes, span_elements = shared.abaqus_free_span(*SPAN_CASE, 48)
    assert (span_nodes, span_elements) == (49, 48)
    assert "*Frequency, eigensolver=SUBSPACE" in beam
    spring, _, _ = shared.abaqus_free_span(*SPAN_CASE, 48, 6, 1e6)
    assert "type=SPRING1" in spring and "250000" in spring
    raises(shared.abaqus_free_span, *SPAN_CASE, 48, 6, 0)
    with (HERE / "fixtures/abaqus-dependent.csv").open(newline="", encoding="ascii") as file:
        crack_ref, beam_ref, spring_ref = list(csv.DictReader(file))
    k3 = float(crack_ref["ki_contour_3_mpa_sqrt_mm"])
    close(float(crack_ref["ki_contour_2_mpa_sqrt_mm"]), k3, .012)
    close(k3 / math.sqrt(1000), shared.middle_crack_k(200, 20, 50), .02)
    span = shared.free_span(*SPAN_CASE)
    close(float(beam_ref["midspan_deflection_m"]), span[5], .004)
    close(float(beam_ref["first_frequency_hz"]), span[8], .003)
    assert float(spring_ref["midspan_deflection_m"]) > span[5]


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
    from PIL import Image
    from workbench import ASSESSMENTS, CATEGORIES, assessment_matches

    components = app.build().config["components"]
    routes = {component["props"].get("id") for component in components if component["type"] == "tabitem"}
    assert {tab for tab, *_ in ASSESSMENTS} == routes - {"home", "scope", None}
    assert [tab for (tab, *_), match in zip(ASSESSMENTS, assessment_matches(CATEGORIES[0], "API 579 part 6"))
            if match] == ["api579-part6"]
    assert not any(assessment_matches("Geometry & loading", "pitting"))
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
    status, _, profile_report = app.part5_pressure_run(
        True, "", PART5_ACTIONS, 1.2, 138, .9, "Inspection profile", PART5_CIRCUMFERENTIAL_PROFILE,
        *PART5_SECTION_BASIS, "SI (mm, MPa)")
    with open(profile_report, encoding="utf-8-sig", newline="") as handle:
        profile_rows = list(csv.DictReader(handle))
    assert "to 1.2" in status and [row["point"] for row in profile_rows] == ["A", "B"]
    profile_input = list(csv.DictReader(PART5_CIRCUMFERENTIAL_PROFILE.splitlines()))
    exported_input = list(csv.DictReader(profile_rows[0]["circumferential_profile_input"].splitlines()))
    for original, exported in zip(profile_input, exported_input, strict=True):
        for key in ("position", "thickness"):
            close(float(exported[key]), float(original[key]))
    assert not profile_rows[1]["circumferential_profile_input"]
    case, = csv.DictReader(PART5_ACTIONS.splitlines())
    for row in profile_rows:
        assert row["section_source"] == "Inspection profile" and row["section_method"] and row["units"] == "SI (mm, MPa)"
        for action in PART5_ACTION_COLUMNS[2:]:
            close(float(row[action]), float(case[action]))
        close(float(row["profile_width"]), 228.6)
        close(float(row["assessment_rsf"]), 1)
        close(float(row["net_area"]), 37442.75256)
        close(float(row["equivalent_stress"]), 43.98, 2e-4)
    affine_loads = ",".join(PART5_PRESSURE_ACTION_COLUMNS) + "\nApplied,weight,0,0,0,0,0,134.87,0,0,1000,0,0"
    _, _, outside_report = app.part5_pressure_run(True, "", affine_loads, 1.2, 138, .9, "Inspection profile",
                                                 PART5_CIRCUMFERENTIAL_PROFILE, *PART5_SECTION_BASIS,
                                                 "SI (mm, MPa)", "Outside")
    with open(outside_report, encoding="utf-8-sig", newline="") as handle:
        outside_rows = list(csv.DictReader(handle))
    assert outside_rows[-1]["point"] == "Arc maximum axial"
    assert outside_rows[-1]["flaw_surface"] == "Outside" and float(outside_rows[-1]["moment_y_per_pressure"]) == 1000
    _, derived_file = app.part6_derived_load_run(True, PART6_ACTIONS, 1000, 11.98, .03, .9973, "Outside", 1.2, 1, 138, .9)
    assert "Higher axial stress" in Path(derived_file).read_text(encoding="utf-8-sig")
    data6 = (HERE / "fixtures" / "ptb14-6-6-couples.csv").read_text(encoding="utf-8")
    layers, status, _ = app.part6_derive_layers_run(True, data6, "", .97, 21945.9875, 10752.0395)
    assert "inside-1" in layers and "ready" in status
    layers, status, overlap_file = app.part6_derive_layers_run(True, data6, PART6_MAPPED, 5, 21945.9875, 10752.0395)
    assert not layers and "intersection" in status and Path(overlap_file).is_file()
    status, pit_mesh = app.part6_pit_mesh_run(None, PART6_GRID, 100, 5, 2)
    assert "54 nodes" in status and "*Element, type=C3D8" in Path(pit_mesh).read_text(encoding="ascii")
    status, pit_model = app.part6_pit_mesh_run(None, PART6_GRID, 100, 5, 3, 200000, .3, 250, 25, .6, 2, 2)
    bending_status, bending_model = app.part6_pit_mesh_run(None, PART6_GRID, 100, 5, 3, 200000, .3, 250, 25,
                                                          .6, 2, 2, False, "C3D8I")
    assert "C3D8I" in bending_status and "type=C3D8I, elset=WALL" in Path(bending_model).read_text(encoding="ascii")
    assert "240 nodes" in status and "*Static, Riks" in Path(pit_model).read_text(encoding="ascii")
    status, pit_history = app.part6_riks_trace_run(None, "arc_length,load_factor,radial_displacement\n0,0,0\n.1,1.2,.6", 25)
    assert "Peak recorded pressure 30" in status
    assert "0.1,1.2,0.6,30.0,25.0" in Path(pit_history).read_text(encoding="utf-8-sig")
    irregular_profile = "start_deg,end_deg,thickness\n-10,0,8\n0,10,9"
    nonlinear = ",".join(PART5_PATH_COLUMNS) + "\nPath,weight,0,0,0,0,0,0,\nPath,weight,1.2,0,0,0,0,0,"
    label, _, nonlinear_file = app.part5_pressure_run(
        True, "", nonlinear, 1.2, 138, .9, "Irregular profile", irregular_profile, *PART5_SECTION_BASIS,
        "SI (mm, MPa)", "Inside", 1.1, 804000)
    assert "Feasible pressure bands 0 to 1.2" in label
    with open(nonlinear_file, encoding="utf-8-sig", newline="") as handle:
        extracted = next(csv.DictReader(handle))
    assert extracted["load_path_input"] == nonlinear and extracted["flaw_surface"] == "Inside"
    assert extracted["circumferential_profile_input"].startswith("start_deg,end_deg,thickness")
    image_path = Path(app.TEMP.name) / "calibrated-fixture.tiff"
    with Image.new("I", (7, 5)) as image:
        image.putdata(DEPTH_RASTER)
        image.save(image_path)
    status, _, audit, coordinates = app.part6_image_run(str(image_path), "SI (mm, MPa)", 2, 3, .5, 0, 2, 101, 200, 999)
    assert "3 candidate regions. 1 have" in status
    with open(audit, encoding="utf-8-sig", newline="") as handle:
        candidates = list(csv.DictReader(handle))
    assert len(candidates) == 3 and candidates[0]["no_data_value"] == "999"
    with open(coordinates, encoding="utf-8-sig", newline="") as handle:
        complete, = list(csv.DictReader(handle))
    assert complete["pit"] == "P1"
    mesh_folder = HERE / "fixtures" / "abaqus-part6"
    status, _, mesh_report = app.part6_mesh_comparison_run(str(mesh_folder / "pit_alternate.csv"),
        str(mesh_folder / "pit_refined.csv"), 25, .8, 1.2, 2)
    assert status.startswith("Within tolerance") and "max_mesh_difference_percent" in Path(mesh_report).read_text(encoding="utf-8-sig")
    model = Path(app.TEMP.name) / "model-history.csv"
    measured = Path(app.TEMP.name) / "test-history.csv"
    model.write_text(TEST_MODEL_PRESSURE, encoding="ascii")
    measured.write_text(TEST_MEASURED_PRESSURE, encoding="ascii")
    status, _, test_report = app.part6_test_comparison_run(str(model), str(measured), 25, .25, 1, 2)
    assert status.startswith("Within tolerance") and "measured_pressure,predicted_pressure" in Path(test_report).read_text(encoding="utf-8-sig")
    exact_limit = 2 * 250 / math.sqrt(3) * math.log(53 / 51)
    status, _, limit_report = app.part6_limit_comparison_run(str(mesh_folder / "uniform_benchmark.csv"),
                                                            exact_limit, 25, .08, .09, .2)
    with open(limit_report, encoding="utf-8-sig", newline="") as handle:
        limits = list(csv.DictReader(handle))
    assert status.startswith("Within tolerance") and float(limits[0]["reference_limit_pressure"]) == exact_limit
    assessment_cases = (
        ("roundness", (None, INDEPENDENT_OVAL_SURVEY, *INDEPENDENT_OVAL_BASIS), "conservative_section_rsf"),
        ("brittle", (INDEPENDENT_MAT, INDEPENDENT_MAT_CURVE, *INDEPENDENT_MAT_BASIS), "envelope_pressure"),
        ("toughness", (0, 0, 25.4, .05, 260, 69, .3), "residual_mpa"),
        ("creep", (INDEPENDENT_CREEP, ",".join(map(str, INDEPENDENT_CREEP_COEFFICIENTS)),
                   *INDEPENDENT_CREEP_BASIS), "rupture_hours"),
        ("creep_screen", ("stress_ksi,permissible_hours\n9.049,2293.3\n9.091,2231.8", True,
                          82.6, 950, 20, True, 60, .375, .1, 0, 1), "permissible_hours"),
        ("fire", (None, INDEPENDENT_FIRE, INDEPENDENT_FIRE_CURVE, *INDEPENDENT_FIRE_BASIS), "shell_pressure_limit"),
        ("nozzle", (INDEPENDENT_REINFORCEMENT, 100, 165), "total_credited_area"),
    )
    for key, inputs, column in assessment_cases:
        status, rows, export = app.independent_run(key, *inputs)
        with open(export, encoding="utf-8-sig", newline="") as handle:
            exported = list(csv.DictReader(handle))
        assert status and len(rows) == len(exported) and exported[0][column] != ""
    status, deck = app.independent_model_run("bulge", INDEPENDENT_BULGES, INDEPENDENT_NOZZLES, *INDEPENDENT_MESH)
    assert "2 nozzles" in status and "elset=NOZZLE_2" in Path(deck).read_text(encoding="ascii")
    _, routine = app.independent_model_run("creep", 1.6e-16, 5, -.2)
    assert Path(routine).suffix == ".for"
    assert Path(routine).read_text(encoding="ascii") == abaqus_creep_subroutine(1.6e-16, 5, -.2)
    hic = ",".join(shared.HIC_COLUMNS) + "\nA,0,30,0,20,3,5,300,1000"
    fatigue = ",".join(shared.FATIGUE_COLUMNS) + "\nP1,A,50000,50"
    method_a = ",".join(shared.METHOD_A_COLUMNS) + "\nA,KCSCLE2,Example,.01,1,1,0,0,0,0,100,0,0,0,0,0,0,0,0,0,0,0,1,100,300,100,1.2"
    j_history = "load,j_ep_n_mm,k_el_mpa_sqrt_m,reference_mpa\n0,0,0,0\n4,20,45,100\n8,60,75,200"
    screening = ",".join(shared.FATIGUE_SCREEN_COLUMNS) + "\nA,full_pressure,1,1,69,4656"
    growth = ",".join(shared.GROWTH_COLUMNS) + "\nA,1000,0,100"
    caliper = ",".join(shared.CALIPER_COLUMNS) + "\n" + "\n".join(
        f"{z},{angle},{254 if z else 249}" for z in (-50, 0, 50) for angle in range(0, 360, 45))
    dent_fatigue = ",".join(shared.DENT_FATIGUE_COLUMNS) + "\nA,44.3454,5.6961,414,6.42,1,1000"
    response = "reduced_velocity,amplitude_over_diameter\n2,.1\n8,.1"
    viv = "block,current_m_s,exposure_hours\nA,4,1"
    checks = (
        ("fad", (FAD_CASE,), "fad_limit"),
        ("method_a", (method_a,), "fad_limit"),
        ("method_c", (j_history, 200000, .3, 300, 100, 1.2), "highest_load_within_evaluated_limits"),
        ("hic_part7", (hic, 12, 508, .8, 2, .9, False, "", 2, 8, True), "combined_pressure_limit"),
        ("fatigue_sn", (fatigue, SN_CASE), "asset_total_damage"),
        ("fatigue_screen", (screening,), shared.FATIGUE_SCREEN_OUTPUT[-2]),
        ("crack_growth", (growth, 3, 10, 1.1, 1, 1e-8, 2, 0, 350, 130, 1.2), shared.GROWTH_OUTPUT[6]),
        ("caliper", (caliper, 254, 10), shared.CALIPER_OUTPUT[3]),
        ("part12", (DENT_CASE, True), "screened_pressure_limit_mpa"),
        ("dressed_gouge", (GOUGE_CASE, True), "pressure_limit_mpa"),
        ("dent_fatigue", (dent_fatigue,), shared.DENT_FATIGUE_OUTPUT[-2]),
        ("dent_1183", (DENT_1183_QUADRANTS, DENT_1183_SPECTRUM, 812.8, 7.9248, 28.5, 358), "governing_block_cycles"),
        ("free_span", SPAN_CASE, "frequency_1_hz"),
        ("viv", (viv, response, SN_CASE, *SPAN_CASE[:5], SPAN_CASE[-1], 1), shared.VIV_OUTPUT[9]),
    )
    for key, values, field in checks:
        status, rows, path = app.dependent_run(key, *values)
        with open(path, encoding="utf-8-sig", newline="") as handle:
            exported = list(csv.DictReader(handle))
        assert status and len(exported) == len(rows) and exported[0][field]
    for key, (_, values, field) in dependent_extension_examples().items():
        status, rows, path = app.dependent_run(key, *values)
        with open(path, encoding="utf-8-sig", newline="") as handle:
            exported = list(csv.DictReader(handle))
        assert status and len(rows) == min(250, len(exported)) and exported[0][field]
    _, deck = app.dependent_model_run("cracked_plate", *CRACK_PLATE_CASE)
    assert "*Contour Integral" in Path(deck).read_text(encoding="ascii")
    _, deck = app.dependent_model_run("span_beam", *SPAN_CASE, 48, 6, 1e6)
    assert "*Element, type=SPRING1" in Path(deck).read_text(encoding="ascii")
    _, deck = app.dependent_model_run("span_beam", *SPAN_CASE, 48, 6, 1e6, "Compression only", 0, 120)
    assert "*Step, name=LIFTOFF" in Path(deck).read_text(encoding="ascii")
    _, deck = app.dependent_model_run("advanced_crack", *CRACK_PLATE_CASE, "Single edge crack",
                                     "true_stress_mpa,plastic_strain\n250,0\n325,.01")
    content = Path(deck).read_text(encoding="ascii")
    assert "*Plastic" in content and "type=J" in content and "crack name=LEFT" not in content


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
    verify_part5_section_profile()
    verify_part5_irregular_and_nonlinear()
    verify_part5_published_irregular_geometry()
    verify_part5_irregular_under_published_loads()
    verify_part6()
    verify_part6_image_and_mesh()
    verify_part6_brick_formulation()
    verify_part6_dnv_test1()
    verify_part6_physical_test_comparison()
    verify_independent_calculations()
    verify_independent_nozzle_geometry()
    verify_dependent_calculations()
    verify_dependent_extensions()
    verify_nasa_two_front_growth()
    verify_edge_contour_convergence()
    verify_published_span_cycle_count()
    verify_published_hydrogen_geometry()
    verify_unrestrained_dent_life()
    verify_creep_coupon()
    verify_dependent_decks()
    verify_abaqus_shell()
    verify_extended_corrosion()
    verify_section_loads_and_pit_layers()
    if args.original_workbook:
        verify_original_workbook(args.original_workbook)
    if args.ui:
        verify_ui(args.original_workbook)
    print("Inspection calculations passed verification.")

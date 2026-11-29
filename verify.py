"""Verify the inspection engine with examples and, optionally, the original workbook."""

import argparse
import math

from engine import (WORKFLOWS, grid_analysis, known_rate_intervals, review, tank_assessment,
                    tank_course_calculation, tank_projections, welded_course_thickness)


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


def verify_original_workbook(path):
    history, _, summary, projections, basis = tank_assessment(path, "Leave zero interpretation unresolved")
    assert len(history) == 24
    assert sum(row[-1] == "Earlier zero requires review" for row in history) == 16
    assert sum(row[-1] == "Paired" for row in history) == 8
    expected = [(19.19, "West", .65), (15.50, "South-West", 0), (9.82, "South-West", 0)]
    for row, (minimum, location, difference) in zip(summary, expected, strict=True):
        assert math.isclose(row[1], minimum)
        assert row[2] == location
        assert math.isclose(row[7], difference, abs_tol=1e-10)
    assert "identifiers differ" in basis
    by_location = {(row[0], row[1]): row for row in projections}
    assert math.isclose(by_location[1, "West"][10], (19.19 - 15.31173118750246) / ((19.8 - 19.19) / 3))
    assert math.isclose(by_location[2, "West"][10], (15.97 - 11.604592787916719) / 0.01)
    assert sum(r[10] is not None for r in projections) == 2
    assert all(r[10] is None for r in projections if r[0] == 3)
    design, intervals, basis = tank_course_calculation(path, "Leave zero interpretation unresolved")
    for row, expected_mm in zip(design, (15.332256, 11.620249, 5.070611), strict=True):
        assert math.isclose(row[13], expected_mm, abs_tol=0.000001)
        assert math.isclose(row[15] - row[16], row[17])
    assert len(intervals) == 24 and all(r[10:13] == [None, None, None] for r in intervals)
    assert all(r[13] == basis for r in intervals)
    low_fill, _, _ = tank_course_calculation(path, "Leave zero interpretation unresolved", 1780)
    assert low_fill[0][6] == 1780 and all(r[13] is None for r in low_fill[1:])


def verify_course_calculation():
    # US-unit hand case: S=20,000 psi, 100 ft diameter, 21 ft head, E=0.8.
    # t = 5200 / 16000 = 0.325 in = 8.255 mm.
    psi_to_mpa = 0.006894757293168
    args = [1, 30_480, 6400.8, 1, 25_000 * psi_to_mpa, 60_000 * psi_to_mpa, .8]
    stress, minimum = welded_course_thickness(*args)
    assert math.isclose(stress, 20_000 * psi_to_mpa)
    assert math.isclose(minimum, 8.255)
    assert math.isclose(welded_course_thickness(3, *args[1:])[0], 22_000 * psi_to_mpa)
    assert math.isclose(welded_course_thickness(1, 60_960, 304.8, 1, 500, 800, 1)[1], 2.54)
    assert math.isclose(welded_course_thickness(1, 60_960, 6100, 1, 500, 800, 1)[0], .429 * 80_000 * psi_to_mpa)
    for index, invalid in ((1, 60_961), (2, -1), (3, 0), (6, 1.01)):
        inputs = args.copy()
        inputs[index] = invalid
        try:
            welded_course_thickness(*inputs)
        except ValueError:
            continue
        raise AssertionError("Expected invalid course input to fail")
    assert known_rate_intervals(12) == (3, 6)
    assert known_rate_intervals(40) == (5, 15)


def verify_tank_projections():
    def evaluate(latest, rate, pair="Paired", limits=None):
        history = [[1, "North", 2017, 2020, 12, latest, 12, rate, pair]]
        return tank_projections(history, {1: 8} if limits is None else limits)[0]

    assert evaluate(10, 0.5)[9:11] == [2, 4]
    for latest in (8, 7):
        assert evaluate(latest, None, "Missing reading")[10] == 0
    for rate in (0, -0.1):
        assert evaluate(10, rate)[10:12] == [None, "No positive measured loss rate"]
    assert evaluate(10, None, "Earlier zero requires review")[10:12] == [None, "Earlier zero requires review"]
    assert evaluate(None, None)[10:12] == [None, "Missing latest reading"]
    assert evaluate(10, 0.5, limits={})[10:12] == [None, "Missing or invalid required thickness"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-workbook", help="Path to the unchanged 2017/2020 example workbook")
    args = parser.parse_args()
    verify_examples()
    verify_tank_projections()
    verify_course_calculation()
    if args.original_workbook:
        verify_original_workbook(args.original_workbook)
    print("Inspection calculations passed verification.")

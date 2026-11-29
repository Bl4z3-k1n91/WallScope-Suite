"""Local inspection calculations. This module does not issue acceptance verdicts."""

import csv
import io
import math
from dataclasses import dataclass
from pathlib import Path
from statistics import mean


@dataclass(frozen=True)
class Workflow:
    tab: str
    title: str
    columns: tuple
    outputs: tuple
    sample: str
    description: str
    chart_column: int = 0


WORKFLOWS = {
    "brittle": Workflow("Brittle fracture", "Temperature margin", ("case", "operating_c", "reference_mat_c"),
        ("case", "operating_c", "reference_mat_c", "temperature_margin_c"), "Startup,-10,-20\nNormal,25,-20",
        "Compare operating temperatures with a minimum allowable temperature supplied by your engineer.", 3),
    "pitting": Workflow("Pitting", "Measured pit inventory", ("pit", "x_mm", "y_mm", "diameter_mm", "depth_mm", "wall_mm"),
        ("pit", "x_mm", "y_mm", "diameter_mm", "depth_mm", "reference_wall_mm", "estimated_ligament_mm"), "P1,0,0,6,2,12\nP2,15,5,4,3,12",
        "Review measured pit dimensions and estimate local ligament as reference wall minus measured pit depth.", 6),
    "hic": Workflow("Hydrogen-induced cracking", "Indication dimensions", ("indication", "x_start_mm", "x_end_mm", "y_start_mm", "y_end_mm"),
        ("indication", "center_x_mm", "center_y_mm", "length_x_mm", "length_y_mm"), "H1,10,20,5,12\nH2,25,40,6,13",
        "Summarize rectangular inspection indications on an unwrapped shell. Coordinates come from the inspection.", 3),
    "roundness": Workflow("Out-of-roundness", "Radial deviation survey", ("angle_deg", "measured_radius_mm", "reference_radius_mm"),
        ("angle_deg", "measured_radius_mm", "reference_radius_mm", "radial_deviation_mm"), "0,500,500\n90,490,500\n180,502,500\n270,509,500",
        "Compare each measured radius with the supplied reference radius. All radii must share the same center.", 3),
    "dent": Workflow("Dent and gouge", "Dent and gouge survey", ("location", "dent_depth_mm", "pipe_od_mm", "gouge_depth_mm", "reference_wall_mm"),
        ("location", "dent_depth_mm", "dent_percent_od", "gouge_depth_mm", "estimated_ligament_mm"), "D1,8,400,2,12\nD2,12,400,0,12",
        "Normalize dent depth by pipe diameter and review gouge depth and estimated local ligament.", 2),
    "bulge": Workflow("Bulge and nozzle", "Radial survey and nozzle register", ("location", "axial_mm", "angle_deg", "reference_radius_mm", "measured_radius_mm", "nozzle_od_mm"),
        ("location", "axial_mm", "angle_deg", "radial_deviation_mm", "nozzle_od_mm"), "B1,200,90,500,512,0\nN1,350,120,500,500,75",
        "Record measured bulges and nozzle locations. Use zero nozzle OD for a location without a nozzle.", 3),
    "fracture": Workflow("Fracture mechanics", "Fracture input ratios", ("case", "applied_k", "material_toughness_k", "reference_stress", "yield_strength"),
        ("case", "applied_k", "material_toughness_k", "reference_stress", "yield_strength", "k_ratio", "stress_ratio"), "F1,20,80,50,250\nF2,30,80,80,250",
        "Compare independently supplied stress intensity and reference stress with their reference values. Use matching units within each pair.", 5),
    "creep": Workflow("Creep", "Exposure time fractions", ("block", "exposure_hours", "reference_rupture_hours"),
        ("block", "exposure_hours", "reference_rupture_hours", "time_fraction"), "B1,1000,20000\nB2,300,10000",
        "Sum elapsed-time fractions using rupture times supplied for each exposure condition.", 3),
    "fire": Workflow("Fire damage", "Post-fire hardness comparison", ("location", "measured_hb", "baseline_hb"),
        ("location", "measured_hb", "baseline_hb", "change_hb", "change_percent"), "Shell north,145,170\nShell south,165,170",
        "Compare Brinell hardness readings against the supplied baseline. This workflow summarizes hardness measurements.", 3),
    "fatigue": Workflow("Fatigue", "Cycle usage fractions", ("block", "applied_cycles", "reference_cycles"),
        ("block", "applied_cycles", "reference_cycles", "cycle_fraction"), "Pressure ramp,200,10000\nThermal ramp,500,20000",
        "Sum applied-to-reference cycle fractions using allowable cycle counts established separately for each load block.", 3),
}


def number(value, field, *, minimum=None, positive=False):
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a number.") from None
    if not math.isfinite(result) or (positive and result <= 0) or (minimum is not None and result < minimum):
        raise ValueError(f"{field} is outside the supported range.")
    return result


def csv_rows(text):
    content = text.lstrip("\ufeff").strip("\r\n")
    if len(content) > 5_000_000:
        raise ValueError("Input exceeds 5 MB of text.")
    return list(csv.reader(io.StringIO(content), delimiter="\t" if "\t" in content.split("\n", 1)[0] else ",", strict=True))


def grid_analysis(text, nominal=None):
    rows = csv_rows(text)
    if not rows or not rows[0] or len(rows) * len(rows[0]) > 250_000:
        raise ValueError("Enter a grid of up to 250,000 cells.")
    width = len(rows[0])
    grid = []
    measured = []
    for r, row in enumerate(rows, 1):
        row = row or [""] * width
        if len(row) != width:
            raise ValueError(f"Row {r} has {len(row)} cells. Expected {width}.")
        line = []
        for c, value in enumerate(row, 1):
            reading = number(value, f"Row {r}, column {c}", minimum=0) if value.strip() else None
            line.append(reading)
            if reading is not None:
                measured.append((reading, r, c))
        grid.append(line)
    if not measured:
        raise ValueError("The grid has no measured cells.")
    reference = None if nominal is None else number(nominal, "Nominal thickness", positive=True)
    low, r, c = min(measured)
    summary = dict(minimum=low, row=r, column=c, mean=mean(item[0] for item in measured),
                   maximum=max(item[0] for item in measured), measured=len(measured), cells=len(grid) * width,
                   loss_percent=None if reference is None else 100 * (1 - low / reference))
    return grid, summary


def evaluate_row(key, label, values):
    if key == "brittle":
        operating, reference = values
        return [label, operating, reference, operating - reference]
    if key == "pitting":
        x, y, diameter, depth, wall = values
        if diameter <= 0 or not 0 <= depth <= wall or wall <= 0:
            raise ValueError("Pit diameter and wall thickness must be positive, with depth between zero and wall thickness.")
        return [label, x, y, diameter, depth, wall, wall - depth]
    if key == "hic":
        x1, x2, y1, y2 = values
        if x1 > x2 or y1 > y2:
            raise ValueError("Indication start coordinates must precede end coordinates.")
        return [label, x1 + (x2 - x1) / 2, y1 + (y2 - y1) / 2, x2 - x1, y2 - y1]
    if key in {"roundness", "bulge"}:
        if key == "roundness":
            angle = number(label, "Angle", minimum=0)
            measured, reference = values
        else:
            axial, angle, reference, measured, nozzle = values
            if nozzle < 0:
                raise ValueError("Nozzle OD cannot be negative.")
        if not 0 <= angle < 360 or min(reference, measured) <= 0:
            raise ValueError("Use positive radii and an angle from 0 up to 360 degrees.")
        if key == "roundness":
            return [angle, measured, reference, measured - reference]
        return [label, axial, angle, measured - reference, nozzle]
    if key == "dent":
        depth, od, gouge, wall = values
        if not 0 <= depth < od or not 0 <= gouge <= wall or wall <= 0:
            raise ValueError("Check dent depth against pipe OD and gouge depth against wall thickness.")
        return [label, depth, 100 * (depth / od), gouge, wall - gouge]
    if key == "fracture":
        applied, toughness, stress, strength = values
        if min(applied, stress) < 0 or min(toughness, strength) <= 0:
            raise ValueError("Use nonnegative loads and positive material references.")
        return [label, *values, applied / toughness, stress / strength]
    observed, reference = values
    if observed < 0 or reference <= 0:
        raise ValueError("Use a nonnegative measurement and a positive reference.")
    if key == "fire":
        if observed == 0:
            raise ValueError("Measured hardness must be positive.")
        return [label, observed, reference, observed - reference, 100 * (observed / reference - 1)]
    return [label, observed, reference, observed / reference]


def review(key, text):
    spec = WORKFLOWS[key]
    rows = csv_rows(text)
    if not rows or tuple(field.strip().lower() for field in rows[0]) != spec.columns:
        raise ValueError("Use this header: " + ",".join(spec.columns))
    if not 1 <= len(rows) - 1 <= 20_000:
        raise ValueError("Enter between 1 and 20,000 data rows.")
    result = []
    for index, record in enumerate(rows[1:], 2):
        try:
            if len(record) != len(spec.columns) or not record[0].strip():
                raise ValueError("Row is incomplete.")
            values = [number(value, field) for field, value in zip(spec.columns[1:], record[1:])]
            row = evaluate_row(key, record[0].strip(), values)
            if any(isinstance(value, float) and not math.isfinite(value) for value in row):
                raise ValueError("Computed value is outside the supported range.")
            result.append(row)
        except ValueError as error:
            raise ValueError(f"Row {index}: {error}") from None
    detail = f"{len(result):,} records"
    if key in {"fatigue", "creep"}:
        total = sum(row[-1] for row in result)
        if not math.isfinite(total):
            raise ValueError("The combined fraction is outside the supported range.")
        detail += f" · Sum of fractions {total:.6g}"
    return result, detail


DIRECTIONS = ("North", "North-East", "East", "South-East", "South", "South-West", "West", "North-West")


def _tank_sheets(path):
    """Read survey cells and the course design sheet's equipment identifiers."""
    import posixpath
    import xml.etree.ElementTree as ET
    from zipfile import ZipFile

    if not path or Path(path).stat().st_size > 10_000_000:
        raise ValueError("Select an XLSX workbook of up to 10 MB.")
    ns = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    rows = [[None] * 7 for _ in range(57)]
    with ZipFile(path) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > 60_000_000:
            raise ValueError("Expanded workbook exceeds 60 MB.")
        book = ET.fromstring(archive.read("xl/workbook.xml"))
        sheets = {item.get("name"): item for item in book.findall("./x:sheets/x:sheet", ns)}
        if "Remaining Life" not in sheets:
            raise ValueError("The workbook needs the template's Remaining Life sheet.")
        refs = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        targets = {ref.get("Id"): ref.get("Target") for ref in refs if ref.get("TargetMode") != "External"}
        def sheet_cells(name):
            rid = sheets[name].get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            if rid not in targets:
                raise ValueError("The workbook has no embedded sheet for " + name)
            target = targets[rid]
            entry = posixpath.normpath(target.lstrip("/") if target.startswith("/") else "xl/" + target)
            return ET.fromstring(archive.read(entry)).findall("./x:sheetData/x:row/x:c", ns)
        def xml_text(node):
            return "".join(part.text or "" for part in node.findall(".//x:t", ns))
        strings = []
        if "xl/sharedStrings.xml" in archive.namelist():
            strings = [xml_text(item) for item in ET.fromstring(archive.read("xl/sharedStrings.xml"))]
        def cell_value(cell):
            raw = cell.findtext("x:v", namespaces=ns)
            kind = cell.get("t", "n")
            if kind == "inlineStr":
                return xml_text(cell)
            if raw is not None and kind == "s":
                return strings[int(raw)]
            if raw is not None and kind == "n":
                return float(raw)
            return raw

        for cell in sheet_cells("Remaining Life"):
            address = cell.get("r", "")
            if len(address) < 2 or address[0] not in "ABCDEFG" or not address[1:].isdigit():
                continue
            row = int(address[1:])
            if not 1 <= row <= len(rows):
                continue
            rows[row - 1][ord(address[0]) - ord("A")] = cell_value(cell)
        design = {}
        design_sheet = "API 653 - tmin 4.3.3.1 (a)"
        if design_sheet in sheets:
            fields = {"C4", "H4", "D10", "E11", "E12", "D13", "G9", "I9", "G10", "I10",
                      "B15", "B16", "B17", "B18", "A49", "D49", "A62", "B56", "E56", "B69",
                      "B79", "B81", "B83", "A11", "A12", "A13", "B14", "G8", "I8"}
            design = {c.get("r"): cell_value(c) for c in sheet_cells(design_sheet) if c.get("r") in fields}
    return rows, design


def _tank_surveys(rows, zero_policy):
    if zero_policy not in ("Leave zero interpretation unresolved", "Treat earlier zeros as missing",
                           "Use earlier zeros as numeric readings"):
        raise ValueError("Select a supported earlier-zero interpretation.")
    for start in (39, 50):
        for course, column in enumerate((0, 3, 5), 1):
            title = str(rows[start - 2][column]).strip().casefold()
            if title != f"strake number: {course}":
                raise ValueError("The workbook course labels do not match the supported survey layout.")
        for index, expected in enumerate(DIRECTIONS):
            for column in (0, 3, 5):
                if str(rows[start + index - 1][column]).strip().casefold() != expected.casefold():
                    raise ValueError("This workbook does not have the supported compass survey layout.")
    prior = number(rows[47][0], "Earlier inspection year")
    current = number(rows[36][0], "Latest inspection year")
    if (not prior.is_integer() or not current.is_integer() or
            not 1900 <= prior < current <= 2200 or rows[8][1] != prior or rows[9][1] != current):
        raise ValueError("Inspection block years must match the summary years and be chronological.")
    report, matrix, course_summary = [], [], []
    for course, column in enumerate((1, 4, 6), 1):
        nominal = number(rows[course + 12][4], f"Course {course} nominal thickness", positive=True)
        line = []
        for index, direction in enumerate(DIRECTIONS):
            values = []
            for start in (50, 39):
                raw = rows[start + index - 1][column]
                value = None if raw in (None, "") else number(raw, "Thickness", minimum=0)
                values.append(value)
            earlier, latest = values
            if zero_policy == "Treat earlier zeros as missing" and earlier == 0:
                earlier = None
            if zero_policy == "Leave zero interpretation unresolved" and earlier == 0:
                earlier = None
                history = "Earlier zero requires review"
            else:
                history = "Missing reading" if earlier is None or latest is None else "Paired"
            rate = None if earlier is None or latest is None else (earlier - latest) / (current - prior)
            report.append([course, direction, int(prior), int(current), values[0], latest, nominal, rate, history])
            line.append(latest)
        matrix.append(line)
        valid = [(value, i) for i, value in enumerate(line) if value is not None]
        if valid:
            low, index = min(valid)
            sheet_min = rows[course + 12][1]
            discrepancy = None if not isinstance(sheet_min, (int, float)) else low - sheet_min
            course_summary.append([course, low, DIRECTIONS[index], mean(item[0] for item in valid),
                                   nominal, 100 * (1 - low / nominal), sheet_min, discrepancy])
    if not course_summary:
        raise ValueError("The latest survey has no measurements.")
    return report, matrix, course_summary


def tank_workbook(path, zero_policy):
    """Return the paired history, latest measurements and course statistics."""
    rows, _ = _tank_sheets(path)
    return _tank_surveys(rows, zero_policy)


def tank_projections(history, limits):
    """Project time from the latest inspection to a supplied course thickness at the same location."""
    results = []
    for course, position, prior, current, earlier, latest, _, rate, pair_status in history:
        limit = limits.get(course)
        if type(limit) not in (int, float) or not math.isfinite(limit) or limit <= 0:
            limit = None
        margin = None if latest is None or limit is None else latest - limit
        years = None
        if latest is None:
            outcome = "Missing latest reading"
        elif limit is None:
            outcome = "Missing or invalid required thickness"
        elif margin <= 0:
            years = 0.0
            outcome = "Already at or below threshold at latest survey"
        elif rate is None:
            outcome = pair_status
        elif rate <= 0:
            outcome = "No positive measured loss rate"
        else:
            years = number(margin / rate, "Projected years from latest survey")
            outcome = "Projected at constant paired rate"
        results.append([course, position, prior, current, earlier, latest, pair_status, rate, limit, margin,
                        years, outcome])
    return results


def tank_assessment(path, zero_policy):
    rows, design = _tank_sheets(path)
    history, matrix, summary = _tank_surveys(rows, zero_policy)
    limits = {}
    if str(rows[23][3]).strip().casefold() == "minimum thickness required" and str(rows[23][4]).strip() == "(mm)":
        for course in range(1, 4):
            label, value = rows[23 + course][3:5]
            if str(label).strip().casefold() == f"strake {course}:":
                limits[course] = value
    _, basis = _equipment_check(rows, design)
    projections = tank_projections(history, limits)
    for result in projections:
        result.extend([f"Remaining Life!E{24 + result[0]}", basis, zero_policy])
    return history, matrix, summary, projections, basis


def _equipment_check(rows, design):
    survey_asset = (rows[3][2], rows[3][6])
    design_asset = (design.get("C4"), design.get("H4"))
    if not all((*survey_asset, *design_asset)):
        return False, "Equipment identity incomplete across survey and design sheets"
    if tuple(str(x).strip().casefold() for x in survey_asset) != tuple(str(x).strip().casefold() for x in design_asset):
        return False, "Equipment identifiers differ between survey and design sheets"
    return True, "Equipment labels match; design limits require engineering verification"


def welded_course_thickness(course, diameter_mm, head_mm, gravity, yield_mpa, tensile_mpa, efficiency):
    """Whole wetted course, existing welded shell, product loading. Return allowable MPa and structural mm."""
    diameter = number(diameter_mm, "Nominal diameter", positive=True)
    head = number(head_mm, "Course liquid head", positive=True)
    gravity = number(gravity, "Product specific gravity", positive=True)
    strength = number(yield_mpa, "Minimum yield strength", positive=True)
    tensile = number(tensile_mpa, "Minimum tensile strength", positive=True)
    efficiency = number(efficiency, "Weld joint efficiency", positive=True)
    if type(course) is not int or course < 1 or diameter > 60_960 or efficiency > 1 or strength > tensile:
        raise ValueError("Check course number, 200 ft diameter limit, weld efficiency, and material strengths.")
    psi_per_mpa = 1_000_000 / 6894.757293168
    capped_tensile = min(tensile, 80_000 / psi_per_mpa)
    allowable = min(.8 * strength, .429 * capped_tensile) if course <= 2 else min(.88 * strength, .472 * capped_tensile)
    denominator = number(allowable * psi_per_mpa * efficiency, "Allowable joint stress", positive=True)
    pressure_inches = number(2.6 * (diameter / 304.8) * max(0.0, head / 304.8 - 1) * gravity / denominator,
                             "Hydrostatic thickness")
    return allowable, number(25.4 * max(0.1, pressure_inches), "Minimum thickness")


def known_rate_intervals(years):
    """Location-level external visual and ultrasonic known-rate scenarios, in years."""
    life = number(years, "Time to structural thickness", minimum=0)
    return min(5.0, life / 4), min(15.0, life / 2)


def tank_course_calculation(path, zero_policy, liquid_level_mm=None):
    """Recalculate the three-course template and reconcile with its saved design-sheet results."""
    rows, design = _tank_sheets(path)
    expected_labels = {"A49": "Strake Number: 1", "D49": "Strake Number: 2", "A62": "Strake Number: 3",
                       "B14": "(mm)", "G8": "Yield (MPa)", "I8": "Tensile (MPa)",
                       "A11": "Nominal Diameter (ft) & (mm):", "A12": "Height (ft) & (mm):", "A13": "Specific Gravity:"}
    if any(str(design.get(cell)).strip() != label for cell, label in expected_labels.items()):
        raise ValueError("Whole-course calculation requires the supported three-course welded design sheet (a) and its labeled units.")
    if number(design.get("B18"), "Fourth course height", minimum=0) != 0:
        raise ValueError("This workbook importer supports three active courses.")
    heights = [number(design.get(cell), "Course height (mm)", positive=True) for cell in ("B15", "B16", "B17")]
    level_source = "Entered liquid level" if liquid_level_mm is not None else "Sum of modeled course heights"
    level = number(sum(heights) if liquid_level_mm is None else liquid_level_mm, "Maximum liquid level", positive=True)
    if level > min(sum(heights), number(design.get("E12"), "Tank height", positive=True)):
        raise ValueError("Maximum liquid level exceeds the tank height or modeled courses.")
    allowance = number(design.get("D10"), "Added corrosion allowance (inches)", minimum=0) * 25.4
    matches, basis = _equipment_check(rows, design)
    design_rows, structural_limits = [], {}
    elevation = 0.0
    for course, joint_cell, saved_cell in ((1, "B56", "B79"), (2, "E56", "B81"), (3, "B69", "B83")):
        strength_row = 9 if course == 1 else 10
        yield_mpa, tensile_mpa = design.get(f"G{strength_row}"), design.get(f"I{strength_row}")
        head = max(0.0, level - elevation)
        stress = minimum = with_allowance = difference = None
        saved = design.get(saved_cell)
        if head > 0:
            stress, minimum = welded_course_thickness(course, design.get("E11"), head, design.get("D13"),
                                                      yield_mpa, tensile_mpa, design.get(joint_cell))
            structural_limits[course] = minimum
            with_allowance = number(minimum + allowance, "Thickness with allowance")
            if isinstance(saved, float) and math.isfinite(saved):
                difference = with_allowance - saved
        design_rows.append([course, design.get("C4"), design.get("H4"), level_source, level, elevation, head,
                            design.get("E11"), design.get("D13"), yield_mpa, tensile_mpa, design.get(joint_cell),
                            stress, minimum, allowance, with_allowance, saved, difference,
                            "Product head only" if head > 0 else "Above liquid level", basis])
        elevation += heights[course - 1]
    history, _, _ = _tank_surveys(rows, zero_policy)
    inspection_rows = []
    for result in tank_projections(history, structural_limits if matches else {}):
        years = result[10]
        visual = ultrasonic = None
        status = result[11]
        if not matches:
            status = basis
        elif result[0] not in structural_limits:
            status = "Above liquid level"
        elif years == 0:
            status = "Threshold reached; engineering review required"
        elif years is not None:
            visual, ultrasonic = known_rate_intervals(years)
        inspection_rows.append([*result[:11], visual, ultrasonic, status, basis, zero_policy])
    return design_rows, inspection_rows, basis

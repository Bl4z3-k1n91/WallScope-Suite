"""Local inspection calculations. Method criteria are reported with their validation status; this module does not make continued-service decisions."""

import csv
import io
import math
from bisect import bisect_left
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


def abaqus_shell_deck(text, height, thickness, modulus, poisson, pressure, axial_elements, max_sector_degrees):
    """Generate an open-ended, base-clamped shell with a repeated radial survey at each elevation."""
    rows, _ = review("roundness", text)
    readings = sorted((angle, measured) for angle, measured, _, _ in rows)
    if len(readings) < 3 or len({angle for angle, _ in readings}) != len(readings):
        raise ValueError("Use at least three distinct survey angles around the full circumference.")
    last_angles = readings[1:] + [(readings[0][0] + 360, readings[0][1])]
    if any(end - start >= 180 for (start, _), (end, _) in zip(readings, last_angles)):
        raise ValueError("Supply full circumferential coverage with less than 180 degrees between stations.")
    height = number(height, "Shell height (mm)", positive=True)
    thickness = number(thickness, "Wall thickness (mm)", positive=True)
    modulus = number(modulus, "Elastic modulus (MPa)", positive=True)
    poisson = number(poisson, "Poisson ratio")
    pressure = number(pressure, "Internal pressure (MPa)", positive=True)
    axial = number(axial_elements, "Axial elements", positive=True)
    sector = number(max_sector_degrees, "Maximum sector angle", positive=True)
    if not axial.is_integer() or axial > 100 or not 1 <= sector <= 45:
        raise ValueError("Use 1 to 100 whole axial elements and a maximum sector angle from 1 to 45 degrees.")
    if not -1 < poisson < .5 or thickness >= min(radius for _, radius in readings):
        raise ValueError("Check the elastic Poisson ratio and shell thickness relative to the measured radius.")
    axial = int(axial)
    ring = []
    for (start, radius), (end, next_radius) in zip(readings, last_angles):
        divisions = math.ceil((end - start) / sector)
        for index in range(divisions):
            fraction = index / divisions
            angle = math.radians(start + (end - start) * fraction)
            interpolated = radius + (next_radius - radius) * fraction
            ring.append((interpolated * math.cos(angle), interpolated * math.sin(angle)))
    count = len(ring)
    if count * axial > 50_000:
        raise ValueError("Use fewer axial elements or a coarser survey for the 50,000-element export limit.")
    lines = ["*Heading", "WallScope radial survey shell", "** Units: mm, N, MPa.",
             "** Survey is the midsurface and repeats at every elevation.",
             "** Open top and clamped base. Uniform internal pressure on shell only.",
             "** Linear elastic material. Geometrically nonlinear static step.", "*Node"]
    for layer in range(axial + 1):
        z = height * (layer / axial)
        for station, (x, y) in enumerate(ring, 1):
            lines.append(f"{layer * count + station}, {x:.12g}, {y:.12g}, {z:.12g}")
    lines.append("*Element, type=S4R, elset=SHELL")
    for layer in range(axial):
        for station in range(count):
            start = layer * count + station + 1
            following = layer * count + (station + 1) % count + 1
            lines.append(f"{start}, {start}, {following}, {following + count}, {start + count}")
    lines.extend(("*Nset, nset=BASE, generate", f"1, {count}, 1", "*Material, name=ELASTIC_SHELL",
                  "*Elastic", f"{modulus:.12g}, {poisson:.12g}",
                  "*Shell Section, elset=SHELL, material=ELASTIC_SHELL", f"{thickness:.12g}, 5",
                  "*Surface, name=INSIDE, type=ELEMENT", "SHELL, SNEG",
                  "*Boundary", "BASE, 1, 6", "*Step, name=PRESSURIZE, nlgeom=YES",
                  "*Static", "0.1, 1.0, 1.e-06, 0.1", "*Dsload", f"INSIDE, P, {pressure:.12g}",
                  "*Output, field", "*Node Output", "U, RF", "*Element Output, elset=SHELL", "S, LE",
                  "*End Step"))
    return "\n".join(lines) + "\n", count * (axial + 1), count * axial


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


def xlsx_sheets(path, names):
    """Return saved cell values for the named sheets as {name: {(row, column_letters): value}}.

    Formulas are not evaluated. A requested sheet that is absent maps to None.
    """
    import posixpath
    import re
    import xml.etree.ElementTree as ET
    from zipfile import ZipFile

    if not path or Path(path).stat().st_size > 10_000_000:
        raise ValueError("Select an XLSX workbook of up to 10 MB.")
    ns = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    found = {}
    with ZipFile(path) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > 60_000_000:
            raise ValueError("Expanded workbook exceeds 60 MB.")
        book = ET.fromstring(archive.read("xl/workbook.xml"))
        refs = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))

        def xml_text(node):
            return "".join(part.text or "" for part in node.findall(".//x:t", ns))
        strings = []
        if "xl/sharedStrings.xml" in archive.namelist():
            strings = [xml_text(item) for item in ET.fromstring(archive.read("xl/sharedStrings.xml"))]
        for name in names:
            sheet = next((item for item in book.findall("./x:sheets/x:sheet", ns) if item.get("name") == name), None)
            if sheet is None:
                found[name] = None
                continue
            rid = sheet.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            target = next((ref.get("Target") for ref in refs if ref.get("Id") == rid
                           and ref.get("TargetMode") != "External"), None)
            if target is None:
                raise ValueError(f"The workbook has no embedded {name} sheet.")
            sheet_path = posixpath.normpath(target.lstrip("/") if target.startswith("/") else "xl/" + target)
            root = ET.fromstring(archive.read(sheet_path))
            cells = {}
            for cell in root.findall("./x:sheetData/x:row/x:c", ns):
                match = re.fullmatch(r"([A-Z]{1,3})([0-9]+)", cell.get("r", ""))
                if not match:
                    continue
                raw = cell.findtext("x:v", namespaces=ns)
                kind = cell.get("t", "n")
                if kind == "inlineStr":
                    raw = xml_text(cell)
                elif raw is not None and kind == "s":
                    raw = strings[int(raw)]
                elif raw is not None and kind == "n":
                    raw = float(raw)
                cells[(int(match.group(2)), match.group(1))] = raw
            found[name] = cells
    return found


def tank_workbook(path, zero_policy):
    """Read the supplied template's named survey blocks without evaluating formulas."""
    cells = xlsx_sheets(path, ["Remaining Life"])["Remaining Life"]
    if cells is None:
        raise ValueError("The workbook needs the template's Remaining Life sheet.")
    rows = [[None] * 7 for _ in range(57)]
    for (row, column), raw in cells.items():
        if len(column) == 1 and column in "ABCDEFG" and 1 <= row <= len(rows):
            rows[row - 1][ord(column) - ord("A")] = raw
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


# ---------------------------------------------------------------------------
# Tank shell: API 653 whole-course minimum thickness for product load
# ---------------------------------------------------------------------------
# Method basis (confirm against the edition you assess to):
#   t_min = 4.9 D (H - 0.3) G / (S E)       [mm; D and H in m; S in MPa]
#   S (product): courses 1-2 lesser of 0.80Y and 0.429T; higher courses lesser of 0.88Y and 0.472T
#   t_min is not taken below 2.5 mm for any course.
#   Remaining corrosion allowance RCA = latest thickness - t_min; N = measured loss rate.
#   External visual scenario: lesser of 5 years and RCA/(4N). UT scenario: lesser of 15 years and
#   RCA/(2N) when a positive rate is established, otherwise the 5-year unknown-rate maximum.

TANK_METHOD = "API 653 whole-course t_min, product load (SI form)"
TANK_EDITION_BASIS = ("Partly confirmed. Current edition: API 653 5th Ed. (Nov 2014) with Addenda 1-4 and Errata 1-2. "
                      "The 4.3.3.1(a) equation, Table 4.1 product factors, 0.1 in minimum, 200 ft limit and the 6.3.2.1 "
                      "and 6.3.3.2 intervals match the 2003 text; the 5th Ed. SI table and 550 MPa cap are unverified. "
                      "See STANDARDS.md")
PSI_PER_MPA = 145.0377
TANK_FLOOR_MM = 2.5
TANK_MAX_COURSES = 20
TANK_COURSE_COLUMNS = ("course", "height_mm", "yield_mpa", "tensile_mpa", "joint_efficiency", "corrosion_allowance_mm")
TANK_DESIGN_SHEET = "WallScope Design"
TANK_TEMPLATE_SHEET = "API 653 - tmin 4.3.3.1 (a)"
TANK_DESIGN_SAMPLE = "course,height_mm,yield_mpa,tensile_mpa,joint_efficiency,corrosion_allowance_mm\n" \
    "1,2500,250,400,0.85,1.5\n2,2500,250,400,0.85,1.5\n3,2500,250,400,0.85,1.5"
TANK_COURSE_OUTPUTS = ("course", "bottom_elevation_mm", "height_mm", "liquid_head_m", "fill_condition", "yield_mpa",
                       "tensile_mpa", "allowable_stress_mpa", "stress_basis", "joint_efficiency",
                       "corrosion_allowance_mm", "t_calc_mm", "t_min_mm", "floor_applied")
TANK_LOCATION_OUTPUTS = ("course", "position", "latest_mm", "t_min_mm", "loss_rate_mm_per_yr", "rca_mm",
                         "years_to_t_min", "visual_interval_scenario_yr", "ut_interval_scenario_yr", "basis")


def equipment_key(value):
    return " ".join(str(value or "").split()).casefold()


def tank_design(equipment_id, diameter_m, specific_gravity, liquid_level_mm, course_text):
    """Validate a welded-shell design record of 1 to TANK_MAX_COURSES courses, numbered from the bottom.

    A blank liquid level assumes fill to the top of the modeled shell.
    """
    rows = csv_rows(course_text)
    if not rows or tuple(field.strip().lower() for field in rows[0]) != TANK_COURSE_COLUMNS:
        raise ValueError("Use this course header: " + ",".join(TANK_COURSE_COLUMNS))
    if not 2 <= len(rows) <= TANK_MAX_COURSES + 1:
        raise ValueError(f"Enter 1 to {TANK_MAX_COURSES} shell courses, numbered from 1 at the bottom.")
    courses = []
    for index, record in enumerate(rows[1:], 1):
        if len(record) != len(TANK_COURSE_COLUMNS):
            raise ValueError(f"Course row {index} is incomplete.")
        course = number(record[0], "Course")
        if course != index:
            raise ValueError("Number the courses 1, 2, 3 from the bottom.")
        height, yield_mpa, tensile = (number(record[i], TANK_COURSE_COLUMNS[i], positive=True) for i in (1, 2, 3))
        efficiency = number(record[4], "joint_efficiency", positive=True)
        allowance = number(record[5], "corrosion_allowance_mm", minimum=0)
        if efficiency > 1:
            raise ValueError("Joint efficiency must be greater than 0 and at most 1.")
        if tensile < yield_mpa:
            raise ValueError(f"Course {index}: tensile strength must not be below yield strength.")
        courses.append(dict(course=index, height_mm=height, yield_mpa=yield_mpa, tensile_mpa=tensile,
                            joint_efficiency=efficiency, corrosion_allowance_mm=allowance))
    total = sum(item["height_mm"] for item in courses)
    assumed = liquid_level_mm in (None, "")
    level = total if assumed else number(liquid_level_mm, "Maximum liquid level", positive=True)
    if level > total + 1e-9:
        raise ValueError(f"Maximum liquid level exceeds the shell height of {total:g} mm.")
    diameter = number(diameter_m, "Tank diameter", positive=True)
    if diameter > 60.96:
        raise ValueError("The supported whole-course method is limited to tanks up to 200 ft (60.96 m) in diameter.")
    return dict(equipment_id=" ".join(str(equipment_id or "").split()),
                diameter_m=diameter,
                specific_gravity=number(specific_gravity, "Specific gravity", positive=True),
                liquid_level_mm=level, liquid_level_assumed=assumed, shell_height_mm=total, courses=courses)


def tank_design_from_workbook(path, template_level=None):
    """Read a WallScope Design sheet: key/value rows in A:B, then a course table headed 'course'."""
    sheets = xlsx_sheets(path, [TANK_DESIGN_SHEET, TANK_TEMPLATE_SHEET])
    cells = sheets[TANK_DESIGN_SHEET]
    if cells is None:
        legacy = sheets[TANK_TEMPLATE_SHEET]
        return None if legacy is None else _tank_template_design(legacy, template_level)
    columns = "ABCDEF"
    last = max((row for row, _ in cells), default=0)
    values, table = {}, []
    for row in range(1, last + 1):
        line = [cells.get((row, column)) for column in columns]
        key = str(line[0] or "").strip().lower()
        if table or key == "course":
            if any(value not in (None, "") for value in line):
                table.append(",".join("" if v is None else (f"{v:g}" if isinstance(v, float) else str(v)) for v in line))
        elif key:
            values[key] = line[1]
    for required in ("equipment_id", "diameter_m", "specific_gravity"):
        if values.get(required) in (None, ""):
            raise ValueError(f"The {TANK_DESIGN_SHEET} sheet is missing {required}.")
    return tank_design(values["equipment_id"], values["diameter_m"], values["specific_gravity"],
                       values.get("max_liquid_level_mm"), "\n".join(table))


def _tank_template_identity(cells, name_column):
    fields = (cells.get((4, "C")), cells.get((4, name_column)))
    if not all(equipment_key(value) for value in fields):
        return ""
    return " | ".join(" ".join(str(value).split()) for value in fields)


def _tank_template_design(cells, level):
    labels = {
        (11, "A"): "Nominal Diameter (ft) & (mm):", (12, "A"): "Height (ft) & (mm):",
        (13, "A"): "Specific Gravity:", (14, "B"): "(mm)", (8, "G"): "Yield (MPa)", (8, "I"): "Tensile (MPa)",
        (49, "A"): "Strake Number: 1", (49, "D"): "Strake Number: 2", (62, "A"): "Strake Number: 3",
    }
    if any(equipment_key(cells.get(key)) != equipment_key(label) for key, label in labels.items()):
        raise ValueError("The original design sheet does not match the supported labeled three-course layout.")
    if number(cells.get((18, "B")), "Fourth course height", minimum=0):
        raise ValueError("The original template importer supports three active courses.")
    allowance = number(cells.get((10, "D")), "Corrosion allowance (inches)", minimum=0) * 25.4
    course_table = [",".join(TANK_COURSE_COLUMNS)]
    for course, strength_row, weld in ((1, 9, (56, "B")), (2, 10, (56, "E")), (3, 10, (69, "B"))):
        fields = (course, cells.get((14 + course, "B")), cells.get((strength_row, "G")),
                  cells.get((strength_row, "I")), cells.get(weld), allowance)
        course_table.append(",".join(str(value) for value in fields))
    diameter = number(cells.get((11, "E")), "Nominal diameter (mm)", positive=True) / 1000
    design = tank_design(_tank_template_identity(cells, "H"), diameter, cells.get((13, "D")),
                         level, "\n".join(course_table))
    if design["liquid_level_mm"] > number(cells.get((12, "E")), "Tank height (mm)", positive=True):
        raise ValueError("Maximum liquid level exceeds the original template's tank height.")
    design["source"] = TANK_TEMPLATE_SHEET
    design["saved_limits"] = tuple(cells.get((row, "B")) for row in (79, 81, 83))
    design["reference_t_min"] = {course: cells.get((row, column)) for course, (row, column)
                                 in zip((1, 2, 3), ((58, "B"), (58, "E"), (71, "B"))) if isinstance(cells.get((row, column)), float)}
    design["warnings"] = _tank_template_warnings(cells, design)
    return design


def _tank_template_warnings(cells, design):
    """Flag template values that disagree with each other. WallScope uses the design table in each case."""
    warnings = []
    total, height = design["shell_height_mm"], cells.get((12, "E"))
    if isinstance(height, float) and abs(height - total) > 0.5:
        warnings.append(f"Tank height E12 is {height:,.0f} mm but the course heights sum to {total:,.0f} mm. "
                        + (f"The maximum liquid level is assumed at {total:,.0f} mm, as in the template. Verify it."
                           if design["liquid_level_assumed"] else "Confirm the entered liquid level against both."))
    blocks = ((1, ((54, "B"), (55, "B"))), (2, ((54, "E"), (55, "E"))), (3, ((67, "B"), (68, "B"))))
    for course, addresses in blocks:
        item = design["courses"][course - 1]
        for label, address, design_mpa in zip(("yield", "tensile"), addresses, (item["yield_mpa"], item["tensile_mpa"])):
            used = cells.get(address)
            if isinstance(used, float) and abs(used / PSI_PER_MPA - design_mpa) > 0.01 * design_mpa:
                warnings.append(f"Course {course}: the template's calculation uses {label} {used:,.0f} lbf/in² "
                                f"({used / PSI_PER_MPA:.0f} MPa) but its design table gives {design_mpa:g} MPa. "
                                "WallScope uses the design table.")
    return warnings


def tank_survey_equipment_id(path):
    """Find a survey equipment label on the Remaining Life sheet, such as 'Equipment ID' or 'Tank No.'."""
    import re
    cells = xlsx_sheets(path, ["Remaining Life"])["Remaining Life"] or {}
    if equipment_key(cells.get((4, "A"))) == "equipment number:" and equipment_key(cells.get((4, "F"))) == "equipment:":
        return _tank_template_identity(cells, "G")
    label = re.compile(r"^(equipment|tank)\s*(id|no\.?|number|name|tag)\s*:?\s*(.*)$", re.IGNORECASE)

    def column_after(column):
        value = 0
        for char in column:
            value = value * 26 + ord(char) - 64
        value += 1
        result = ""
        while value:
            value, rest = divmod(value - 1, 26)
            result = chr(65 + rest) + result
        return result
    for (row, column), value in sorted(cells.items()):
        match = label.match(str(value).strip()) if isinstance(value, str) else None
        if match:
            inline = match.group(3).strip()
            neighbour = cells.get((row, column_after(column)))
            found = inline or (" ".join(str(neighbour).split()) if neighbour not in (None, "") else "")
            if found:
                return found
    return ""


def tank_thickness(design):
    rows, bottom = [], 0.0
    diameter, gravity, level = design["diameter_m"], design["specific_gravity"], design["liquid_level_mm"]
    for item in design["courses"]:
        head = (level - bottom) / 1000
        y, t = item["yield_mpa"], min(item["tensile_mpa"], 550.0)
        if item["course"] <= 2:
            stress, basis = min(0.80 * y, 0.429 * t), "lesser of 0.80Y, 0.429T"
        else:
            stress, basis = min(0.88 * y, 0.472 * t), "lesser of 0.88Y, 0.472T"
        if head <= 0:
            fill, calc = "Dry (at or above maximum liquid level)", 0.0
        else:
            fill = "Wetted"
            calc = max(0.0, 4.9 * diameter * (head - 0.3) * gravity / (stress * item["joint_efficiency"]))
        t_min = max(calc, TANK_FLOOR_MM)
        if t < item["tensile_mpa"]:
            basis += "; tensile strength capped at 550 MPa"
        rows.append([item["course"], bottom, item["height_mm"], max(head, 0.0), fill, y, item["tensile_mpa"], stress, basis,
                     item["joint_efficiency"], item["corrosion_allowance_mm"], calc, t_min, calc < TANK_FLOOR_MM])
        bottom += item["height_mm"]
    return rows


def tank_assessment(history, design, survey_equipment_id, confirmation=""):
    """Combine the survey history with the design t_min. Returns (course_rows, location_rows or None, gate).

    Combined results are withheld when identifiers are missing or differ, unless a reviewer records the evidence
    that design and survey describe the same equipment in `confirmation`.
    """
    course_rows = tank_thickness(design)
    design_id, survey_id = design["equipment_id"], " ".join(str(survey_equipment_id or "").split())
    confirmation = " ".join(str(confirmation or "").split())
    problem = None
    if not design_id or not survey_id:
        problem = "equipment identifier missing for the " + \
            " and ".join(name for name, value in (("design", design_id), ("survey", survey_id)) if not value)
    elif equipment_key(design_id) != equipment_key(survey_id):
        problem = f"design record '{design_id}' and survey '{survey_id}' identify different equipment"
    if problem and not confirmation:
        return course_rows, None, f"Withheld: {problem}."
    gate = (f"Combined on recorded confirmation ({problem}): {confirmation}" if problem
            else f"Combined: design and survey both identify '{design_id}'.")
    t_min = {row[0]: row[12] for row in course_rows}
    uncovered = sorted({row[0] for row in history if row[4] is not None or row[5] is not None} - t_min.keys())
    if uncovered:
        raise ValueError(f"The design record has {len(course_rows)} courses but the survey has readings on course "
                         f"{', '.join(map(str, uncovered))}. Enter every surveyed course.")
    locations = []
    for course, position, _, _, _, latest, _, rate, status in history:
        threshold = t_min.get(course)    # None only for an unmodeled course with no readings
        rca = years = visual = ut = None
        if latest is None:
            basis = "No latest reading"
        elif latest <= threshold:
            rca, years = latest - threshold, 0.0
            basis = "At or below t_min: requires engineering evaluation"
        else:
            rca = latest - threshold
            if rate is not None and rate > 0:
                years = rca / rate
                visual, ut = tank_external_intervals(years)
                basis = "Positive measured loss rate"
            else:
                visual, ut = 5.0, 5.0
                basis = ("No paired rate (" + status.lower() + ")" if rate is None else "Nonpositive measured rate") + \
                        ": unknown-rate scenario"
        locations.append([course, position, latest, threshold, rate, rca, years, visual, ut, basis])
    return course_rows, locations, gate


def tank_external_intervals(years):
    """Return external visual and UT known-rate interval caps in years."""
    return min(5.0, years / 4), min(15.0, years / 2)


def tank_governing_summary(history, locations, identity_status, basis_confirmed=False):
    """Return the most restrictive paired location when the survey basis is complete."""
    result = dict(status=identity_status, latest_survey_year=history[0][3], basis_confirmed=basis_confirmed,
                  assessed_locations=len(history), missing_latest=None, unavailable_positive_rate=None,
                  governing_course=None, governing_position=None, latest_mm=None, t_min_mm=None,
                  loss_rate_mm_per_yr=None, remaining_life_years=None, external_visual_years=None, shell_ut_years=None)
    if locations is None:
        return result
    missing = sum(row[2] is None for row in locations)
    unknown = sum(row[4] is None or row[4] <= 0 for row in locations)
    result.update(missing_latest=missing, unavailable_positive_rate=unknown)
    below = [row for row in locations if row[6] == 0]
    if below:
        governing = min(below, key=lambda row: row[5])
        result.update(status="At or below threshold. Engineering evaluation required.", remaining_life_years=0.0)
    elif missing or unknown or not basis_confirmed:
        result["status"] = ("Governing interval withheld. Verify design, survey coverage, and rates. "
                            f"Missing latest readings: {missing}. Locations without a positive paired rate: {unknown}.")
        return result
    else:
        governing = min(locations, key=lambda row: row[6])
        result.update(status="Governing measured-location scenario", remaining_life_years=governing[6],
                      external_visual_years=governing[7], shell_ut_years=governing[8])
    result.update(governing_course=governing[0], governing_position=governing[1], latest_mm=governing[2],
                  t_min_mm=governing[3], loss_rate_mm_per_yr=governing[4])
    return result


# ---------------------------------------------------------------------------
# Corrosion: ASME B31G original and modified (0.85dL) methods
# ---------------------------------------------------------------------------
# Level 1 is checked against ASME B31G-2023 Appendix A Examples 1-3 and selected Kiefner burst tests
# (fixtures/b31g/README.md). Formulas follow the published methods:
#   z = L^2 / (D t)
#   Original:  S_flow = 1.1 SMYS. z <= 20: M = sqrt(1 + 0.8 z), S_F = S_flow (1 - 2/3 d/t) / (1 - 2/3 (d/t) / M)
#              z > 20: S_F = S_flow (1 - d/t)
#   Modified:  S_flow = SMYS + 69 MPa (10 ksi). z <= 50: M = sqrt(1 + 0.6275 z - 0.003375 z^2); z > 50: M = 0.032 z + 3.3
#              S_F = S_flow (1 - 0.85 d/t) / (1 - 0.85 (d/t) / M)
#   P_F = 2 S_F t / D. Criterion: S_F >= SF x S_O, with S_O = P_o D / (2 t), i.e. P_F / SF >= P_o.
#   Original-method allowable length (Level 0 basis): L = 1.12 B sqrt(D t),
#              B = sqrt(((d/t) / (1.1 d/t - 0.15))^2 - 1), B = 4 for d/t <= 0.175.

B31G_UNITS = {"SI (mm, MPa)": ("mm", "MPa", 69.0), "US customary (in, psi)": ("in", "psi", 10_000.0)}
B31G_METHODS = ("Original B31G", "Modified B31G (0.85dL)")
B31G_STATUS = "Level 1 checked against B31G-2023 Appendix A Examples 1–3. Broader validation is open"
B31G_OUTPUTS = ("method", "d_over_t", "L", "z", "folias_M", "flow_stress", "failure_stress", "failure_pressure",
                "safe_pressure", "operating_hoop_stress", "pressure_ratio", "erf", "criterion")
ILI_COLUMNS = ("defect_id", "axial_start", "axial_end", "circ_start", "circ_end", "depth")
ILI_SAMPLE = "A1,100,160,40,70,2.5\nA2,175,200,50,90,3.8\nA3,600,640,300,330,1.5\nA4,1200,1500,10,60,4.6"
ILI_GROUP_OUTPUTS = ("group", "members", "axial_start", "axial_end", "length", "max_depth", "d_over_t",
                     "level0_allowable_length", "level0_result", "failure_pressure", "safe_pressure", "erf", "level1_result")


PART6_METHOD = "API 579-1/ASME FFS-1 (2021), Part 6, single-surface pitting"
PART6_COUPLE_COLUMNS = ("couple", "spacing", "angle_deg", "diameter_i", "depth_i", "diameter_j", "depth_j")
PART6_COUPLE_RESULTS = (*PART6_COUPLE_COLUMNS, "ligament_i", "ligament_j", "rwt_i", "rwt_j",
                        "diameter_limit_i", "diameter_limit_j", "net_ligament_fraction", "ligament_efficiency",
                        "couple_rsf", "screening")
PART6_PIT_COLUMNS = ("pit", "axial", "circumferential", "diameter", "depth")
PART6_IMAGE_RESULTS = (*PART6_PIT_COLUMNS, "pixel_count", "footprint_area", "status")


def part6_detect_depth_image(pixels, width, height, pitch_axial, pitch_circumferential, depth_scale,
                             depth_offset, threshold, axial_origin=0, circumferential_origin=0, nodata=None):
    """Find connected pits in a calibrated, unwrapped depth raster."""
    if width < 3 or height < 3 or not 9 <= width * height <= 4_000_000:
        raise ValueError("Use an image with at least 3 pixels per axis and at most 4 million pixels.")
    dy = number(pitch_axial, "Axial pixel pitch", positive=True)
    dx = number(pitch_circumferential, "Circumferential pixel pitch", positive=True)
    scale = number(depth_scale, "Depth per image count", positive=True)
    offset = number(depth_offset, "Depth offset")
    threshold = number(threshold, "Minimum pit depth", positive=True)
    y0 = number(axial_origin, "Axial origin")
    x0 = number(circumferential_origin, "Circumferential origin")
    nodata = number(nodata, "No-data image value") if nodata is not None else None
    # 0 sound, 1 above threshold, 2 unavailable, 3 assigned to a pit.
    mask = bytearray(width * height)
    for i, count in enumerate(pixels):
        if i >= len(mask):
            raise ValueError("Raster dimensions do not match the pixel count.")
        depth = float(count) * scale + offset
        if count == nodata or not math.isfinite(depth):
            mask[i] = 2
        elif depth >= threshold:
            mask[i] = 1
        elif depth < 0:
            raise ValueError("Calibrated depths must be nonnegative. Check the calibration and no-data value.")
    if len(pixels) != len(mask):
        raise ValueError("Raster dimensions do not match the pixel count.")
    if 2 in mask and all(value == 2 for value in mask):
        raise ValueError("The depth raster contains no calibrated readings.")

    results = []
    for index, value in enumerate(mask):
        if value != 1:
            continue
        if len(results) == 2000:
            raise ValueError("Detected more than 2,000 regions. Review the threshold or crop the inspection patch.")
        queue = [index]
        mask[index] = 3
        y, x = divmod(index, width)
        top = bottom = y
        left = right = x
        peak = 0.0
        edge = gap = False
        size = 0
        while queue:
            cell = queue.pop()
            y, x = divmod(cell, width)
            peak = max(peak, pixels[cell] * scale + offset)
            top, bottom = min(y, top), max(y, bottom)
            left, right = min(x, left), max(x, right)
            edge |= x in (0, width - 1) or y in (0, height - 1)
            size += 1
            for oy in range(max(0, y-1), min(height, y+2)):
                for ox in range(max(0, x-1), min(width, x+2)):
                    neighbor = oy * width + ox
                    if mask[neighbor] == 2:
                        gap = True
                    elif mask[neighbor] == 1:
                        mask[neighbor] = 3
                        queue.append(neighbor)
        diameter = math.hypot((bottom - top + 1) * dy, (right - left + 1) * dx)
        issues = [label for flag, label in ((edge, "Touches image edge"), (gap, "Adjacent to missing data")) if flag]
        results.append([f"P{len(results) + 1}", y0 + (top + bottom) * dy / 2, x0 + (left + right) * dx / 2,
                        diameter, peak, size, size * dx * dy, " / ".join(issues) or "Complete footprint"])
    return results


def part6_pair_nearest(text):
    """Suggest unique neighboring pairs from an assessor-selected unwrapped inspection patch."""
    records = csv_rows(text)
    if not records or tuple(value.strip().lower() for value in records[0]) != PART6_PIT_COLUMNS:
        raise ValueError("Use this pit header: " + ",".join(PART6_PIT_COLUMNS))
    if not 2 <= len(records) - 1 <= 2000:
        raise ValueError("Enter 2 to 2,000 pits for geometric pairing.")
    pits = []
    identifiers = set()
    centers = set()
    for record in records[1:]:
        if len(record) != 5 or not record[0].strip() or record[0].strip() in identifiers:
            raise ValueError("Every pit needs a complete row and a unique identifier.")
        ident = record[0].strip()
        x, y = (number(value, "Pit coordinate") for value in record[1:3])
        if (x, y) in centers:
            raise ValueError("Two pits have the same center.")
        identifiers.add(ident)
        centers.add((x, y))
        pits.append((ident, x, y, number(record[3], "Pit diameter", positive=True),
                     number(record[4], "Pit depth", minimum=0)))
    pits.sort()
    pairs = set()
    for i, (_, x, y, _, _) in enumerate(pits):
        j = min((j for j in range(len(pits)) if j != i),
                key=lambda j: math.hypot(pits[j][1] - x, pits[j][2] - y))
        pairs.add(tuple(sorted((i, j))))
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(PART6_COUPLE_COLUMNS)
    for i, j in sorted(pairs):
        first, x, y, di, wi = pits[i]
        second, xj, yj, dj, wj = pits[j]
        spacing = number(math.hypot(xj - x, yj - y), "Center spacing", positive=True)
        angle = math.degrees(math.atan2(yj - y, xj - x)) % 180
        writer.writerow([f"{first} ↔ {second}", spacing, angle, di, wi, dj, wj])
    return output.getvalue()


def _part6_pit(depth, width, reference, fca, opposite, tc, floor, diameter_scale, allowable):
    ligament = reference - depth - (fca if opposite else 0)
    ratio = min(1.0, ligament / tc)
    if ligament < floor or ratio < .2:
        return ligament, ratio, None, "Remaining ligament or wall ratio below limit"
    if ratio >= allowable:
        q = 50.0
    else:
        q = 1.123 * math.sqrt(max(0.0, ((1 - ratio) / (1 - ratio / allowable)) ** 2 - 1))
    limit = q * diameter_scale
    return ligament, ratio, limit, "Within limits" if width <= limit else "Pit diameter requires local thin area assessment"


def _pit_couple_efficiency(s1, s2, angle, ligament_fraction):
    radians = math.radians(angle)
    mixed = math.sin(2 * radians) ** 2
    equivalent = math.sqrt((math.cos(radians) ** 4 + mixed) * s1 ** 2
                           - 1.5 * mixed * s1 * s2 + (math.sin(radians) ** 4 + mixed) * s2 ** 2)
    return min(1.0, ligament_fraction * max(s1, s2, abs(s1 - s2)) / equivalent) if equivalent else 1.0


def _part6_chart(text, ratio):
    rows = csv_rows(text)
    if not rows or tuple(v.strip().lower() for v in rows[0]) != ("rwt", "rsf"):
        raise ValueError("Use the chart header rwt,rsf.")
    if not 2 <= len(rows) - 1 <= 100 or any(len(row) != 2 for row in rows[1:]):
        raise ValueError("Enter 2 to 100 pairs from the selected pitting chart.")
    points = [(number(x, "Chart wall ratio", minimum=.2), number(y, "Chart RSF", positive=True)) for x, y in rows[1:]]
    if any(x > 1 or y > 1 for x, y in points) or any(
            a >= b or r > s for (a, r), (b, s) in zip(points, points[1:])):
        raise ValueError("Chart wall ratios must increase and RSF must be nondecreasing. Both must be at most 1.")
    for (left, rsf_left), (right, rsf_right) in zip(points, points[1:]):
        if left <= ratio <= right:
            return rsf_left + (rsf_right - rsf_left) * (ratio - left) / (right - left), points
    raise ValueError("The selected chart points must bracket the calculated wall ratio.")


def part6_widespread(level, units, component, diameter, reference, fca, side, base_mawp, required_pressure, allowable,
                     depth=None, width=None, chart_reference="", chart="", hoop=None, axial=None, couples="",
                     local_length=None, local_width=None, discontinuity=None, el=1, ec=1, vessel_allowable=None, pipe_y=None):
    """Pressure screening for widespread pitting. Level 2 reports the circumferential assessment."""
    if level not in (1, 2) or units not in B31G_UNITS or component not in ("Vessel", "Piping"):
        raise ValueError("Select a supported level, component, and unit system.")
    if side not in ("Same side", "Opposite sides"):
        raise ValueError("Select the relative surfaces for pitting and future general corrosion.")
    localized = any(value is not None for value in (local_length, local_width, discontinuity, vessel_allowable, pipe_y))
    if localized:
        if level != 2 or (component != "Piping" and pipe_y is not None):
            raise ValueError("Use Level 2 pit couples for localization. The Y coefficient applies to straight pipe.")
        local_length = number(local_length, "Physical axial extent", positive=True)
        local_width = number(local_width, "Physical circumferential extent", positive=True)
        discontinuity = number(discontinuity, "Distance to major discontinuity", minimum=0)
    diameter = number(diameter, "Assessment inside diameter", positive=True)
    reference = number(reference, "Reference wall", positive=True)
    fca = number(fca, "Future corrosion allowance", minimum=0)
    tc = number(reference - fca, "Future wall thickness", positive=True)
    mawp = number(base_mawp, "Verified base MAWP", positive=True)
    pressure = number(required_pressure, "Required pressure", positive=True)
    allowable = number(allowable, "Allowable RSF", positive=True)
    if allowable >= 1:
        raise ValueError("Allowable RSF must be below 1.")
    opposite = side == "Opposite sides"
    floor = (1.3 if component == "Piping" else 2.5) if B31G_UNITS[units][0] == "mm" else (
        .05 if component == "Piping" else .1)
    diameter_scale = math.sqrt(number(diameter * tc, "Diameter times future wall thickness", positive=True))
    result = dict(method=PART6_METHOD, level=level, units=units, component=component, inside_diameter=diameter,
                  reference_wall=reference, fca=fca, surfaces=side, future_wall=tc, ligament_floor=floor,
                  base_mawp=mawp, required_pressure=pressure, allowable_rsf=allowable,
                  geometry="Localized" if localized else "Widespread", rsf=None, pressure_limit=None,
                  equivalent_thickness=None)
    rows = []
    if level == 1:
        depth = number(depth, "Maximum measured pit depth", minimum=0)
        width = number(width, "Maximum measured pit diameter", positive=True)
        ligament, ratio, limit, screen = _part6_pit(depth, width, reference, fca, opposite, tc, floor,
                                                    diameter_scale, allowable)
        result.update(maximum_depth=depth, maximum_diameter=width, ligament=ligament, wall_ratio=ratio,
                      diameter_limit=limit, chart_reference=chart_reference.strip(), status=screen)
        if screen != "Within limits":
            return result, rows
        if not chart_reference.strip():
            raise ValueError("Identify the chart selected by the assessor.")
        rsf, points = _part6_chart(chart, ratio)
        for index, (rwt, value) in enumerate(points, 1):
            result[f"chart_{index}_rwt"], result[f"chart_{index}_rsf"] = rwt, value
    else:
        hoop = number(hoop, "Hoop membrane stress", positive=True)
        axial = number(axial, "Longitudinal membrane stress", minimum=0)
        stress_scale = max(hoop, axial)
        s1, s2 = hoop / stress_scale, axial / stress_scale
        data = csv_rows(couples)
        if not data or tuple(v.strip().lower() for v in data[0]) != PART6_COUPLE_COLUMNS:
            raise ValueError("Use this pit-couple header: " + ",".join(PART6_COUPLE_COLUMNS))
        if not 1 <= len(data) - 1 <= 2000:
            raise ValueError("Enter 1 to 2,000 measured pit couples.")
        seen = set()
        for line, record in enumerate(data[1:], 2):
            if len(record) != len(PART6_COUPLE_COLUMNS) or not record[0].strip() or record[0].strip() in seen:
                raise ValueError(f"Row {line}: enter a complete couple with a unique identifier.")
            label = record[0].strip()
            seen.add(label)
            spacing = number(record[1], f"{label} center spacing", positive=True)
            angle = number(record[2], f"{label} angle", minimum=0)
            if angle >= 360:
                raise ValueError(f"{label}: angle must be below 360 degrees.")
            di, wi, dj, wj = (number(v, f"{label} {field}", positive=field.startswith("diameter"), minimum=0)
                              for v, field in zip(record[3:], PART6_COUPLE_COLUMNS[3:]))
            ti, ri, max_i, si = _part6_pit(wi, di, reference, fca, opposite, tc, floor, diameter_scale, allowable)
            tj, rj, max_j, sj = _part6_pit(wj, dj, reference, fca, opposite, tc, floor, diameter_scale, allowable)
            ligament_fraction = 1 - (di / 2 + dj / 2) / spacing
            screen = next((item for item in (si, sj) if item != "Within limits"), "Within limits")
            efficiency = couple_rsf = None
            if ligament_fraction <= 0:
                screen = "Pit footprints touch or overlap"
            if screen == "Within limits":
                efficiency = _pit_couple_efficiency(s1, s2, angle, ligament_fraction)
                couple_rsf = 1 - (1 - (ri + rj) / 2) * (1 - efficiency)
            rows.append([label, spacing, angle, di, wi, dj, wj, ti, tj, ri, rj, max_i, max_j,
                         ligament_fraction, efficiency, couple_rsf, screen])
        result.update(hoop_stress=hoop, longitudinal_stress=axial, couple_count=len(rows))
        if any(row[-2] is None for row in rows):
            result["status"] = "Pressure result withheld. Review pit-couple screening."
            return result, rows
        rsf = mean(row[-2] for row in rows)
    limit = mawp * min(1.0, rsf / allowable)
    status = ("Meets required pressure within supported checks" if pressure <= limit
              else "Calculated pressure limit is below required pressure")
    if level == 2:
        status += ". Circumferential assessment only. Verify longitudinal capacity separately."
    result.update(rsf=rsf, pressure_limit=limit, equivalent_thickness=rsf * tc, status=status)
    if localized and rsf < 1:
        equivalent = part5_local_thin_area(1, units, diameter, reference, fca, 0, local_width, discontinuity,
                                           el, ec, mawp, pressure, allowable, minimum=result["equivalent_thickness"],
                                           length=local_length, vessel_allowable=vessel_allowable, component=component, pipe_y=pipe_y)
        result.update(geometry="Equivalent local thin area", pressure_limit=equivalent["assessment_mawp"],
                      status=equivalent["status"] + ". Equivalent Part 5 local thin area. Verify longitudinal capacity separately.")
        for key in ("length", "width", "discontinuity", "rt", "parameter", "folias", "rsf", "vessel_allowable",
                    "circumferential_required_wall", "assessment_mawp"):
            result[f"equivalent_lta_{key}"] = equivalent.get(key)
    return result, rows


PART5_LOAD_COLUMNS = ("case", "type", "hoop_stress", "longitudinal_a", "longitudinal_b", "shear", "compression_allowable")
PART5_LOAD_RESULTS = (*PART5_LOAD_COLUMNS, "equivalent_a", "equivalent_b", "equivalent_stress_allowable", "status")
PART6_LOAD_COLUMNS = ("case", "type", "hoop_stress", "longitudinal_stress", "shear", "compression_allowable")
PART6_LOAD_RESULTS = (*PART6_LOAD_COLUMNS, "equivalent_stress", "equivalent_stress_allowable", "status")


def _plane_stress(hoop, axial, shear):
    return hoop - axial / 2, math.sqrt(3) * axial / 2, math.sqrt(3) * shear


# API 579-1/ASME FFS-1 (2021), Parts 5 and 6 nomenclature and Equations 5.35 and 6.30.
# Hf is 1.0 for sustained load and 1.5 for sustained plus thermal load.
HF_PRIMARY, HF_PRIMARY_PLUS_SECONDARY = 1.0, 1.5


def _supplemental_stress_checks(text, material_allowable, allowable_rsf, columns, thermal_factor):
    stress_limit = number(material_allowable, "Material allowable stress", positive=True)
    allowable_rsf = number(allowable_rsf, "Allowable RSF", positive=True)
    if allowable_rsf > 1:
        raise ValueError("Allowable RSF must be at most 1.")
    rows = csv_rows(text)
    if not rows or tuple(v.strip().lower() for v in rows[0]) != columns:
        raise ValueError("Use this load case header: " + ",".join(columns))
    if not 1 <= len(rows) - 1 <= 4000:
        raise ValueError("Enter 1 to 4,000 stress rows.")
    results = []
    for line, row in enumerate(rows[1:], 2):
        if len(row) != len(columns) or not row[0].strip() or row[1].strip().lower() not in ("weight", "weight+thermal"):
            raise ValueError(f"Row {line}: supply a case and type weight or weight+thermal.")
        label, kind = row[0].strip(), row[1].strip().lower()
        hoop, *longitudinal, shear = (number(v, name) for v, name in zip(row[2:-1], columns[2:-1]))
        compression = None if not row[-1].strip() else number(row[-1], "Compression allowable", positive=True)
        most_compressive = min(longitudinal)
        if most_compressive < 0 and compression is None:
            raise ValueError(f"Row {line}: supply the independently established compressive limit.")
        equivalent = [math.hypot(*_plane_stress(hoop, axial, shear)) for axial in longitudinal]
        limit = (HF_PRIMARY if kind == "weight" else thermal_factor) * stress_limit / allowable_rsf
        passes_compression = most_compressive >= 0 or abs(most_compressive) <= min(stress_limit, compression)
        passes = max(equivalent) <= limit and passes_compression
        results.append([label, kind, hoop, *longitudinal, shear, compression, *equivalent, limit,
                        "Within entered limits" if passes else "Exceeds a stress limit"])
    return results


def part5_combined_stress_check(text, material_allowable, allowable_rsf):
    """Check supplied Point A and B stresses under §5.4.3.4."""
    return _supplemental_stress_checks(text, material_allowable, allowable_rsf, PART5_LOAD_COLUMNS, HF_PRIMARY_PLUS_SECONDARY)


def part6_longitudinal_check(text, material_allowable, allowable_rsf):
    """Check supplied equivalent-section stresses under §6.4.3.5."""
    return _supplemental_stress_checks(text, material_allowable, allowable_rsf, PART6_LOAD_COLUMNS, HF_PRIMARY_PLUS_SECONDARY)


PART5_SECTION_FIELDS = (
    "net_area", "pressure_area", "ix", "iy", "x_a", "y_a", "x_b", "y_b", "force_arm", "pressure_arm",
    "torsion_area", "ligament", "circumferential_efficiency", "longitudinal_stress_factor", "hoop_per_pressure",
)
PART5_ACTION_COLUMNS = ("case", "type", "axial_force", "moment_x", "moment_y", "torsion", "shear_force",
                        "compression_allowable")
PART5_PRESSURE_ACTION_COLUMNS = (*PART5_ACTION_COLUMNS,
                                 *(f"{field}_per_pressure" for field in PART5_ACTION_COLUMNS[2:-1]))
PART5_PATH_COLUMNS = (*PART5_ACTION_COLUMNS[:2], "pressure", *PART5_ACTION_COLUMNS[2:])
PART5_PRESSURE_RESULTS = ("case", "type", "point", "hoop_stress", "longitudinal_stress", "shear", "equivalent_stress",
                          "equivalent_stress_allowable", "case_pressure_min", "case_pressure_max")
PART6_ACTION_COLUMNS = ("case", "type", "axial_force", "bending_moment", "torsion", "shear_force",
                        "compression_allowable")
PART6_DERIVED_RESULTS = (*PART6_LOAD_COLUMNS, "equivalent_stress", "equivalent_stress_allowable", "status", "fiber")


def _section_load_data(text, columns, pressure_columns=()):
    rows = csv_rows(text)
    header = tuple(field.strip().lower() for field in rows[0]) if rows else ()
    has_slopes = bool(pressure_columns) and header == pressure_columns
    if header != columns and not has_slopes:
        raise ValueError("Use this section loads header: " + ",".join(columns))
    if not 1 <= len(rows) - 1 <= 2000:
        raise ValueError("Enter 1 to 2,000 load cases.")
    seen = set()
    for line, row in enumerate(rows[1:], 2):
        if len(row) != len(header) or not row[0].strip() or row[0].strip() in seen or row[1].strip().lower() not in ("weight", "weight+thermal"):
            raise ValueError(f"Row {line}: supply a unique case and type weight or weight+thermal.")
        case = row[0].strip()
        seen.add(case)
        values = [number(row[index], columns[index]) for index in range(2, len(columns) - 1)]
        compression_cell = row[len(columns) - 1].strip()
        compression = number(compression_cell, "Compression allowable", positive=True) if compression_cell else None
        slopes = [number(value, field) for value, field in zip(row[len(columns):], header[len(columns):])]
        yield case, row[1].strip().lower(), values, compression, slopes


def _section_load_rows(text, columns):
    for case, kind, values, compression, _ in _section_load_data(text, columns):
        yield case, kind, values, compression


def part5_section_load_rows(text):
    return _section_load_data(text, PART5_ACTION_COLUMNS, PART5_PRESSURE_ACTION_COLUMNS)


def _pressure_stress_interval(hoop, axial, slope, shear, limit, shear_slope=0, hoop_initial=0):
    """Pressure fraction interval satisfying the equivalent stress limit for affine stresses."""
    initial = tuple(value / limit for value in _plane_stress(hoop_initial, axial, shear))
    change = tuple(value / limit for value in _plane_stress(hoop, slope, shear_slope))
    change_norm = math.hypot(*change)
    if not change_norm:
        return (-math.inf, math.inf) if math.hypot(*initial) <= 1 else (math.inf, -math.inf)
    unit = tuple(value / change_norm for value in change)
    parallel = math.fsum(a * b for a, b in zip(initial, unit))
    perpendicular = math.hypot(*(a - parallel * b for a, b in zip(initial, unit)))
    if perpendicular > 1:
        return math.inf, -math.inf
    half_range = math.sqrt((1 - perpendicular) * (1 + perpendicular))
    return (-parallel - half_range) / change_norm, (-parallel + half_range) / change_norm


def _part5_arc_range(arcs, arm_x, arm_y, initial, slopes):
    endpoints = [(radius, left, right, math.cos(left), math.sin(left), math.cos(right), math.sin(right))
                 for radius, left, right in arcs]

    def axial_range(fraction):
        membrane, bend_x, bend_y = (a + b * fraction for a, b in zip(initial, slopes))
        center = membrane + arm_y * bend_x + arm_x * bend_y
        peak = math.atan2(bend_y, bend_x)
        valley = peak - math.copysign(math.pi, peak)
        magnitude = math.hypot(bend_x, bend_y)
        low, high = math.inf, -math.inf
        for radius, left, right, cl, sl, cr, sr in endpoints:
            a = radius * (bend_x * cl + bend_y * sl)
            b = radius * (bend_x * cr + bend_y * sr)
            low = min(low, -radius * magnitude if left <= valley <= right else min(a, b))
            high = max(high, radius * magnitude if left <= peak <= right else max(a, b))
        return center + low, center + high

    return axial_range


def _part5_arc_check(case, kind, axial_range, hoop_initial, hoop, tau, tau_slope, limit, compression):
    """Intersect the stress limits over the flaw boundaries."""

    if compression is None and min(axial_range(0)[0], axial_range(1)[0]) < 0:
        raise ValueError(f"{case}: supply an independently established compression allowable for the flaw arc.")

    def equivalent(fraction, axial):
        return math.hypot(*_plane_stress(hoop_initial + hoop * fraction, axial, tau + tau_slope * fraction))

    def excess(fraction):
        low, high = axial_range(fraction)
        value = max(equivalent(fraction, low), equivalent(fraction, high)) / limit - 1
        return max(value, -low / compression - 1) if compression is not None else value

    lo, hi = 0.0, 1.0
    # The max of the pointwise stress margins is convex over the pressure segment.
    ends = (excess(lo), excess(hi))
    if max(ends) > 0:
        left, right = lo, hi
        middle = lo if ends[0] <= ends[1] else hi
        if min(ends) > 0:
            for _ in range(64):
                m1 = (2 * left + right) / 3
                m2 = (left + 2 * right) / 3
                if excess(m1) <= excess(m2):
                    right = m2
                else:
                    left = m1
            middle = min((middle, (left + right) / 2), key=excess)
        if excess(middle) > 0:
            lo, hi = math.inf, -math.inf
        else:
            for end in (0.0, 1.0):
                if excess(end) <= 0:
                    continue
                passing, failing = middle, end
                for _ in range(56):
                    trial = (passing + failing) / 2
                    if excess(trial) <= 0:
                        passing = trial
                    else:
                        failing = trial
                if end == 0:
                    lo = passing
                else:
                    hi = passing

    return [(case, kind, label, lambda fraction, index=index: axial_range(fraction)[index],
             0, tau, tau_slope, limit, lo, hi)
            for index, label in enumerate(("Arc minimum axial", "Arc maximum axial"))]


def _part5_affine_pressure(section, actions, start, end, a, rsfa, flaw_arc, irregular):
    coordinates = {"x_a", "y_a", "x_b", "y_b"}
    fields = set(PART5_SECTION_FIELDS) - coordinates if irregular else set(PART5_SECTION_FIELDS)
    if set(section) != fields:
        raise ValueError("Supply all Part 5 section properties and analysis factors.")
    signed = coordinates | {"force_arm", "pressure_arm"}
    s = {key: number(value, key, positive=key not in signed) for key, value in section.items()}
    if s["circumferential_efficiency"] > 1:
        raise ValueError("Circumferential efficiency must be at most 1.")
    stress_factor = s["longitudinal_stress_factor"] / s["circumferential_efficiency"]
    span = end - start
    def physical_pressure(fraction):
        if fraction == 0:
            return start
        if fraction == 1:
            return end
        return start + fraction * span

    hoop_initial, hoop = start * s["hoop_per_pressure"], span * s["hoop_per_pressure"]
    cases = []
    area = s["net_area"]
    initial_thrust, thrust_slope = start * s["pressure_area"], span * s["pressure_area"]
    torque_area = 2 * s["torsion_area"] * s["ligament"]
    product, arm_x, pressure_arm_x, arcs = irregular or (0, 0, 0, ())
    ix, iy = s["ix"], s["iy"]
    cross_x, cross_y = product / ix, product / iy
    determinant_ratio = number(1 - cross_x * cross_y, "Section inertia tensor determinant ratio", positive=True)

    def bending(force, mx, my, thrust):
        moment_x = (mx + force * s["force_arm"] + thrust * s["pressure_arm"]) / ix
        moment_y = (my + force * arm_x + thrust * pressure_arm_x) / iy
        return (stress_factor * (moment_x - cross_x * moment_y) / determinant_ratio,
                stress_factor * (moment_y - cross_y * moment_x) / determinant_ratio)

    for case, kind, (force, mx, my, torsion, shear), compression, slopes in actions:
        df, dmx, dmy, dt, dv = (span * value for value in (slopes or [0] * 5))
        tau, tau_slope = torsion / torque_area + shear / area, dt / torque_area + dv / area
        limit = (HF_PRIMARY if kind == "weight" else HF_PRIMARY_PLUS_SECONDARY) * a / rsfa
        membrane = stress_factor * (force + initial_thrust) / area
        membrane_slope = stress_factor * (df + thrust_slope) / area
        bend_x, bend_y = bending(force, mx, my, initial_thrust)
        bend_x_slope, bend_y_slope = bending(df, dmx, dmy, thrust_slope)
        for point in (() if irregular else ("a", "b")):
            x, y = s[f"x_{point}"], s[f"y_{point}"]
            axial = membrane + y * bend_x + x * bend_y
            slope = membrane_slope + y * bend_x_slope + x * bend_y_slope
            lo, hi = _pressure_stress_interval(hoop, axial, slope, tau, limit, tau_slope, hoop_initial)
            if min(axial, axial + slope) < 0:
                if compression is None:
                    raise ValueError(f"{case}: supply an independently established compression allowable.")
                compression = min(a, compression)
                if slope > 0:
                    lo = max(lo, (-compression - axial) / slope)
                elif slope < 0:
                    hi = min(hi, (-compression - axial) / slope)
                elif axial < -compression:
                    lo, hi = math.inf, -math.inf
            cases.append((case, kind, point.upper(), axial, slope, tau, tau_slope, limit, lo, hi))
        case_arcs = arcs
        if flaw_arc is not None and (my != 0 or dmy != 0):
            radius, half_angle = flaw_arc
            case_arcs = ((radius, -half_angle, half_angle),)
        if case_arcs:
            axial_range = _part5_arc_range(case_arcs, arm_x, s["force_arm"], (membrane, bend_x, bend_y),
                                           (membrane_slope, bend_x_slope, bend_y_slope))
            arc = _part5_arc_check(case, kind, axial_range, hoop_initial, hoop, tau, tau_slope, limit,
                                   None if compression is None else min(a, compression))
            cases.extend(arc)
    first = max(0.0, max(row[-2] for row in cases))
    last = min(1.0, min(row[-1] for row in cases))
    feasible = first <= last and physical_pressure(last) > 0
    fraction = last if feasible else 1.0
    rows = []
    for case, kind, point, axial, slope, tau, tau_slope, limit, lo, hi in cases:
        longitudinal = axial(fraction) if callable(axial) else axial + slope * fraction
        shear = tau + tau_slope * fraction
        point_feasible = max(0.0, lo) <= min(1.0, hi)
        hoop_stress = hoop_initial + hoop * fraction
        rows.append([case, kind, point, hoop_stress, longitudinal, shear,
                     math.hypot(*_plane_stress(hoop_stress, longitudinal, shear)), limit,
                     physical_pressure(max(0.0, lo)) if point_feasible else None,
                     physical_pressure(min(1.0, hi)) if point_feasible else None])
    return dict(pressure_cap=end, pressure_limit=physical_pressure(last) if feasible else None,
                minimum_pressure=physical_pressure(first) if feasible else None, report_pressure=physical_pressure(fraction)), rows


def _part5_load_paths(records, cap):
    cases = {}
    if not 2 <= len(records) <= 2000:
        raise ValueError("Enter 2 to 2,000 tabulated pressure load rows.")
    for record in records:
        if len(record) != len(PART5_PATH_COLUMNS):
            raise ValueError("Each load-path row needs a pressure and all five load components.")
        case, kind, pressure, *values, compression = (cell.strip() for cell in record)
        kind = kind.lower()
        if not case or kind not in ("weight", "weight+thermal"):
            raise ValueError("Each load-path row needs a case name and a supported type.")
        pressure = number(pressure, "Load-path pressure", minimum=0)
        compression = number(compression, "Compression allowable", positive=True) if compression else None
        values = tuple(number(value, field) for value, field in zip(values, PART5_ACTION_COLUMNS[2:-1]))
        basis, stations = cases.setdefault(case, ((kind, compression), {}))
        if basis != (kind, compression) or pressure in stations:
            raise ValueError(f"{case}: keep the load type and compression allowable constant and use unique pressures.")
        stations[pressure] = values
    result = {}
    for case, ((kind, compression), stations) in cases.items():
        pressures = sorted(stations)
        if pressures[0] != 0 or pressures[-1] != cap:
            raise ValueError(f"{case}: include pressure knots at zero and at the specified pressure cap.")
        result[case] = [(start, end, (case, kind, stations[start], compression,
                                    tuple(number((right - left) / (end - start), "Load-path slope")
                                          for left, right in zip(stations[start], stations[end]))))
                        for start, end in zip(pressures, pressures[1:])]
    return result


def _part5_intersect_ranges(left, right):
    result = []
    i = j = 0
    while i < len(left) and j < len(right):
        lo, hi = max(left[i][0], right[j][0]), min(left[i][1], right[j][1])
        if lo <= hi and hi > 0:
            if result and lo <= result[-1][1]:
                result[-1] = (result[-1][0], hi)
            else:
                result.append((lo, hi))
        if left[i][1] <= right[j][1]:
            i += 1
        else:
            j += 1
    return result


def part5_pressure_from_loads(section, loads, pressure_cap, material_allowable, allowable_rsf, *,
                             flaw_arc=None, irregular=None):
    """Level 2 pressure envelope with fixed, affine or tabulated supplemental actions."""
    a = number(material_allowable, "Material allowable stress", positive=True)
    rsfa = number(allowable_rsf, "Allowable RSF", positive=True)
    cap = number(pressure_cap, "Verified pressure cap", positive=True)
    if rsfa > 1:
        raise ValueError("Allowable RSF must be at most 1.")
    records = csv_rows(loads or "")
    if not records or tuple(cell.strip().lower() for cell in records[0]) != PART5_PATH_COLUMNS:
        return _part5_affine_pressure(section, part5_section_load_rows(loads or ""), 0, cap, a, rsfa, flaw_arc, irregular)

    paths = _part5_load_paths(records[1:], cap)
    intervals = [(0, cap)]
    case_intervals = {}
    for case, segments in paths.items():
        available = []
        for start, end, action in segments:
            result, _ = _part5_affine_pressure(section, (action,), start, end, a, rsfa, flaw_arc, irregular)
            if result["pressure_limit"] is not None:
                available.append((result["minimum_pressure"], result["pressure_limit"]))
        case_intervals[case] = _part5_intersect_ranges([(0, cap)], available)
        intervals = _part5_intersect_ranges(intervals, case_intervals[case])
    lower, upper = intervals[-1] if intervals else (None, None)
    pressure = cap if upper is None else upper
    rows = []
    for case, segments in paths.items():
        start, _, (name, kind, base, compression, slopes) = next(s for s in segments if s[1] >= pressure)
        values = tuple(value + (pressure - start) * slope for value, slope in zip(base, slopes))
        _, report = _part5_affine_pressure(section, [(name, kind, values, compression, ())],
                                           pressure, pressure, a, rsfa, flaw_arc, irregular)
        case_range = next((band for band in case_intervals[case] if band[0] <= pressure <= band[1]), (None, None))
        rows.extend([*row[:-2], *case_range] for row in report)
    return dict(pressure_cap=cap, pressure_limit=upper, minimum_pressure=lower, report_pressure=pressure,
                feasible_pressure_intervals=intervals), rows


def part6_stresses_from_loads(loads, diameter, future_wall, rsf, face, pressure, efficiency, material_allowable, allowable_rsf):
    """Calculate Table 6.2 section properties and both extreme-fiber stress checks for a straight cylinder."""
    diameter = number(diameter, "Future-corroded inside diameter", positive=True)
    tc = number(future_wall, "Future-corroded wall", positive=True)
    rsf = number(rsf, "Pitting RSF", positive=True)
    pressure = number(pressure, "Pressure for the supplemental load check", minimum=0)
    efficiency = number(efficiency, "Circumferential joint efficiency", positive=True)
    if max(rsf, efficiency) > 1 or face not in ("Inside", "Outside"):
        raise ValueError("Choose the pit face and use RSF and joint efficiency at most 1.")
    teq = tc * rsf
    outer = diameter + 2 * tc if face == "Inside" else diameter + 2 * teq
    inner = outer - 2 * teq if face == "Inside" else diameter
    area = math.pi / 2 * teq * (inner + outer)
    inertia = area * (outer ** 2 + inner ** 2) / 16
    enclosed = math.pi / 4 * inner ** 2
    torsion_area = math.pi / 16 * (inner + outer) ** 2
    hoop = pressure / rsf * (diameter / (2 * tc) + .6)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(PART6_LOAD_COLUMNS)
    for case, kind, (force, moment, torsion, shear), compression in _section_load_rows(loads, PART6_ACTION_COLUMNS):
        membrane = (pressure * enclosed + force) / area
        bending = abs(moment) * outer / (2 * inertia)
        tau = torsion / (2 * torsion_area * teq) + shear / area
        for axial in (membrane - bending, membrane + bending):
            writer.writerow((case, kind, hoop, axial / efficiency, tau, compression))
    checked = part6_longitudinal_check(buffer.getvalue(), material_allowable, allowable_rsf)
    for index, row in enumerate(checked):
        row.append(("Lower axial stress", "Higher axial stress")[index % 2])
    return checked


PART6_LAYER_COLUMNS = ("couple", "layer", "thickness", "efficiency")
PART6_LAYER_RESULTS = ("couple", "listed_layer_thickness", "solid_remainder", "rsf")
PART6_TWO_SURFACE_COLUMNS = ("surface", *PART6_COUPLE_COLUMNS)
PART6_MAPPED_PIT_COLUMNS = ("surface", *PART6_PIT_COLUMNS)
PART6_OVERLAP_RESULTS = ("inside_pit", "outside_pit", "center_spacing", "footprint_clearance", "wall_minus_combined_depth")


def part6_detect_overlap(text, tc):
    """Screen circular bounding footprints registered to the same unwrapped reference patch."""
    tc = number(tc, "Future-corroded wall", positive=True)
    records = csv_rows(text)
    if not records or tuple(field.strip().lower() for field in records[0]) != PART6_MAPPED_PIT_COLUMNS:
        raise ValueError("Use this mapped pit header: " + ",".join(PART6_MAPPED_PIT_COLUMNS))
    if not 2 <= len(records) - 1 <= 2000:
        raise ValueError("Enter 2 to 2,000 registered pits.")
    faces = {"inside": {}, "outside": {}}
    for line, row in enumerate(records[1:], 2):
        if len(row) != 6 or row[0].strip().lower() not in faces or not row[1].strip():
            raise ValueError(f"Row {line}: supply a valid surface and a unique pit ID on it.")
        face = row[0].strip().lower()
        if row[1].strip() in faces[face]:
            raise ValueError(f"Row {line}: supply a unique pit ID on each face.")
        x, y = (number(value, "Registered pit coordinate") for value in row[2:4])
        diameter = number(row[4], "Projected bounding diameter", positive=True)
        depth = number(row[5], "Effective pit depth", positive=True)
        if depth >= tc:
            raise ValueError(f"Row {line}: depth reaches the future wall thickness. The mapped pit requires separate review.")
        faces[face][row[1].strip()] = (x, y, diameter / 2, depth)
    if not all(faces.values()):
        raise ValueError("Supply measured pits on both faces.")
    matches = []
    for inside, (x, y, radius, depth) in faces["inside"].items():
        for outside, (other_x, other_y, other_radius, other_depth) in faces["outside"].items():
            spacing = math.hypot(other_x - x, other_y - y)
            clearance = spacing - (radius + other_radius)
            if clearance <= 0:
                matches.append([inside, outside, spacing, clearance, tc - depth - other_depth])
    return matches


PART6_MESH_COLUMNS = ("axial", "angle_deg", "inside_depth", "outside_depth")
PART6_RIKS_COLUMNS = ("arc_length", "load_factor", "radial_displacement")
PART6_MESH_COMPARE_COLUMNS = ("mesh", "pressure_at_band_start", "pressure_at_band_end", "pressure_minimum",
                             "pressure_maximum", "pressure_variation_percent")
PART6_TEST_TRACE_COLUMNS = ("radial_displacement", "pressure")
PART6_TEST_COMPARE_COLUMNS = ("radial_displacement", "measured_pressure", "predicted_pressure", "error_percent")
PART6_LIMIT_COMPARE_COLUMNS = ("radial_displacement", "reference_limit_pressure", "predicted_pressure", "error_percent")


def part6_riks_pressure_trace(text, reference_pressure):
    """Convert Abaqus Riks history to actual bore pressure without interpreting collapse."""
    pressure = number(reference_pressure, "Deck reference bore pressure", positive=True)
    records = csv_rows(text or "")
    if not records or tuple(field.strip().lower() for field in records[0]) != PART6_RIKS_COLUMNS:
        raise ValueError("Use this Riks history header: " + ",".join(PART6_RIKS_COLUMNS))
    if not 2 <= len(records) - 1 <= 10000 or any(len(row) != 3 for row in records[1:]):
        raise ValueError("Supply 2 to 10,000 complete history rows.")
    rows = []
    for arc, factor, displacement in records[1:]:
        arc = number(arc, "Arc length", minimum=0)
        if rows and arc <= rows[-1][0]:
            raise ValueError("Riks history arc length must increase.")
        factor = number(factor, "Load factor")
        displacement = number(displacement, "Radial displacement")
        rows.append([arc, factor, displacement, number(pressure * factor, "Bore pressure")])
    peak = max(row[-1] for row in rows)
    if peak <= 0:
        raise ValueError("The Riks history must contain positive bore pressure.")
    return dict(peak_recorded_pressure=peak, final_pressure=rows[-1][-1],
                final_radial_displacement=rows[-1][2], reference_pressure=pressure), rows


def _part6_riks_restrict_band(rows, lower, upper):
    samples = []
    for left, right in zip(rows, rows[1:]):
        u, p = left[2:]
        v, q = right[2:]
        if not samples:
            if not u <= lower < v:
                continue
            samples.append((lower, p + (q - p) * (lower - u) / (v - u)))
        if v < u or (v == u and q != p):
            raise ValueError("The loading branch reverses inside the displacement band.")
        if v >= upper and v > u:
            samples.append((upper, p + (q - p) * (upper - u) / (v - u)))
            if min(pressure for _, pressure in samples) <= 0:
                raise ValueError("Use a displacement band with positive bore pressure.")
            return samples
        if v > u:
            samples.append((v, q))
    raise ValueError("The loading trace does not span the selected displacement band.")


def _part6_band_pressure(displacement, trace):
    positions, pressure = trace
    i = bisect_left(positions, displacement)
    if positions[i] == displacement:
        return pressure[i]
    fraction = (displacement - positions[i - 1]) / (positions[i] - positions[i - 1])
    return pressure[i - 1] + fraction * (pressure[i] - pressure[i - 1])


def part6_compare_riks_meshes(coarse, fine, reference_pressure, displacement_start, displacement_end, tolerance):
    """Compare two loading traces over the same observed radial displacement band."""
    lo = number(displacement_start, "Displacement band start", minimum=0)
    hi = number(displacement_end, "Displacement band end", positive=True)
    tol = number(tolerance, "Percentage tolerance", positive=True)
    if lo >= hi or tol >= 100:
        raise ValueError("Use an increasing displacement band and a tolerance below 100%.")
    reports, bands = [], []
    for name, trace in (("Mesh A", coarse), ("Mesh B", fine)):
        _, history = part6_riks_pressure_trace(trace, reference_pressure)
        band = _part6_riks_restrict_band(history, lo, hi)
        displacement, pressure = zip(*band)
        bands.append((displacement, pressure))
        minimum, maximum = min(pressure), max(pressure)
        reports.append([name, pressure[0], pressure[-1], minimum, maximum, 100 * (maximum - minimum) / maximum])

    differences = []
    for point in set(bands[0][0]) | set(bands[1][0]):
        p0, p1 = (_part6_band_pressure(point, band) for band in bands)
        differences.append(100 * abs(p1 - p0) / max(p0, p1))
    p0, p1 = (row[2] for row in reports)
    largest = max(differences)
    return dict(reference_pressure=float(reference_pressure), displacement_start=lo, displacement_end=hi, tolerance_percent=tol,
                mesh_difference_percent=100 * abs(p1 - p0) / max(p0, p1), max_mesh_difference_percent=largest,
                within_tolerance=max(largest, *(row[-1] for row in reports)) <= tol), reports


def part6_compare_physical_test(model, measured, reference_pressure, displacement_start, displacement_end, tolerance):
    """Compare simulated and measured pressure at like radial displacement."""
    lo = number(displacement_start, "Displacement band start", minimum=0)
    hi = number(displacement_end, "Displacement band end", positive=True)
    tol = number(tolerance, "Percentage tolerance", positive=True)
    if lo >= hi or tol >= 100:
        raise ValueError("Use an increasing displacement band and a tolerance below 100%.")
    records = csv_rows(measured or "")
    if not records or tuple(cell.strip().lower() for cell in records[0]) != PART6_TEST_TRACE_COLUMNS:
        raise ValueError("Use the measured trace header radial_displacement,pressure.")
    if not 2 <= len(records) - 1 <= 10000 or any(len(row) != 2 for row in records[1:]):
        raise ValueError("Supply 2 to 10,000 complete pressure and displacement readings in time order.")
    pairs = [(number(u, "Measured radial displacement"), number(p, "Measured bore pressure", minimum=0))
             for u, p in records[1:]]
    _, history = part6_riks_pressure_trace(model, reference_pressure)
    experimental = list(zip(*_part6_riks_restrict_band([(0, 0, u, p) for u, p in pairs], lo, hi)))
    calculated = list(zip(*_part6_riks_restrict_band(history, lo, hi)))
    comparison = []
    for displacement in sorted(set(experimental[0]) | set(calculated[0])):
        observed = _part6_band_pressure(displacement, experimental)
        predicted = _part6_band_pressure(displacement, calculated)
        comparison.append([displacement, observed, predicted, 100 * (predicted / observed - 1)])
    difference = max(abs(row[-1]) for row in comparison)
    return dict(reference_pressure=float(reference_pressure), displacement_start=lo, displacement_end=hi,
                tolerance_percent=tol, max_absolute_error_percent=difference, within_tolerance=difference <= tol), comparison


def part6_compare_limit_load(model, established_limit, reference_pressure, displacement_start, displacement_end, tolerance):
    """Compare the entire selected branch with an independently established plastic limit."""
    lo = number(displacement_start, "Displacement band start", minimum=0)
    hi = number(displacement_end, "Displacement band end", positive=True)
    limit = number(established_limit, "Independently established plastic limit pressure", positive=True)
    tol = number(tolerance, "Percentage tolerance", positive=True)
    if lo >= hi or tol >= 100:
        raise ValueError("Use an increasing displacement band and a tolerance below 100%.")
    summary, history = part6_riks_pressure_trace(model, reference_pressure)
    rows = [[displacement, limit, pressure, 100 * (pressure / limit - 1)]
            for displacement, pressure in _part6_riks_restrict_band(history, lo, hi)]
    pressure = [row[2] for row in rows]
    difference = max(abs(row[-1]) for row in rows)
    return dict(reference_pressure=summary["reference_pressure"], displacement_start=lo, displacement_end=hi,
                tolerance_percent=tol, predicted_pressure_min=min(pressure), predicted_pressure_max=max(pressure),
                max_absolute_error_percent=difference, within_tolerance=difference <= tol), rows


def part6_abaqus_pit_mesh(text, diameter, tc, radial_elements):
    """Export a cylindrical brick mesh from a registered, full-circumference two-face depth grid."""
    return _part6_pit_deck(text, diameter, tc, radial_elements)


def part6_abaqus_pit_analysis(text, diameter, tc, radial_elements, modulus, poisson, limit_yield,
                             reference_pressure, radial_stop, axial_subdivisions=1, angular_subdivisions=1,
                             symmetry=False, element_type="C3D8"):
    """Build a pressure-only, closed-end limit-load model for Abaqus/Standard."""
    modulus = number(modulus, "Elastic modulus", positive=True)
    poisson = number(poisson, "Poisson ratio")
    if not -1 < poisson < .5:
        raise ValueError("Poisson ratio must be greater than -1 and less than 0.5.")
    limit_yield = number(limit_yield, "Verified limit-load yield stress", positive=True)
    pressure = number(reference_pressure, "Reference bore pressure", positive=True)
    stop = number(radial_stop, "Finishing radial displacement", positive=True)
    if element_type not in ("C3D8", "C3D8I"):
        raise ValueError("Select either C3D8 or C3D8I brick elements.")
    return _part6_pit_deck(text, diameter, tc, radial_elements, (modulus, poisson, limit_yield, pressure, stop),
                          axial_subdivisions, angular_subdivisions, symmetry, element_type)


def _part6_pit_deck(text, diameter, tc, radial_elements, analysis=None, axial_subdivisions=1, angular_subdivisions=1,
                    symmetry=False, element_type="C3D8"):
    radius = number(diameter, "Future-corroded inside diameter", positive=True) / 2
    tc = number(tc, "Future-corroded wall", positive=True)
    radial_elements = number(radial_elements, "Through-wall subdivisions", minimum=2)
    if not radial_elements.is_integer() or radial_elements > 16:
        raise ValueError("Use 2 to 16 through-wall subdivisions.")
    radial_elements = int(radial_elements)
    records = csv_rows(text)
    if not records or tuple(field.strip().lower() for field in records[0]) != PART6_MESH_COLUMNS:
        raise ValueError("Use this grid header: " + ",".join(PART6_MESH_COLUMNS))
    depths = {}
    for line, row in enumerate(records[1:], 2):
        if len(row) != 4:
            raise ValueError(f"Row {line}: enter a complete depth measurement on both faces.")
        z = number(row[0], "Axial position")
        angle = number(row[1], "Angle in degrees", minimum=0)
        inside = number(row[2], "Inside pit depth", minimum=0)
        outside = number(row[3], "Outside pit depth", minimum=0)
        if angle >= 360 or (z, angle) in depths:
            raise ValueError(f"Row {line}: enter a unique axial and angular station with angle below 360 degrees.")
        if inside + outside >= tc:
            raise ValueError(f"Row {line}: the measured depths reach the full wall. A through-wall defect needs separate geometry.")
        depths[z, angle] = (inside, outside)
    zs = sorted({z for z, _ in depths})
    angles = sorted({angle for _, angle in depths})
    na = len(angles)
    nr = radial_elements + 1
    if len(zs) < 3 or na < 5 or len(depths) != len(zs) * na:
        raise ValueError("Supply a complete grid of at least three axial and five angular stations.")
    gaps = [b - a for a, b in zip(angles, [*angles[1:], angles[0] + 360])]
    if max(gaps) >= 90:
        raise ValueError("Use full-circumference stations with angular gaps below 90 degrees, including across zero.")
    if len(zs) * na * nr > 250_000:
        raise ValueError("Use at most 250,000 nodes per mesh.")
    uniform = len(set(depths.values())) == 1
    end_inside, end_outside = depths[zs[-1], angles[0]]
    if (analysis is None or not uniform) and any(
            depths[z, angle] != (0, 0) for z in (zs[0], zs[-1]) for angle in angles):
        raise ValueError("Extend the grid to sound wall at both axial ends of the mesh.")
    if symmetry:
        center = (zs[0] + zs[-1]) / 2
        if center not in zs or 0 not in angles or 180 not in angles:
            raise ValueError("Symmetry requires measured stations at the axial midpoint, 0°, and 180°.")
        for (z, angle), depth in depths.items():
            reflected = ((2 * center - z, angle), (z, (-angle) % 360))
            if any(depths.get(station) != depth for station in reflected):
                raise ValueError("The full depth grid must mirror exactly around both symmetry planes.")
        zs = [z for z in zs if z >= center]
        angles = [angle for angle in angles if angle <= 180]
        na = len(angles)
    if analysis is not None:
        az = number(axial_subdivisions, "Subdivisions per axial interval", minimum=1)
        ac = number(angular_subdivisions, "Subdivisions per angular interval", minimum=1)
        if not all(value.is_integer() and value <= 8 for value in (az, ac)):
            raise ValueError("Use 1 to 8 subdivisions per inspection interval.")
        az, ac = int(az), int(ac)
        angular_count = (na - 1) * ac + 1 if symmetry else na * ac
        if ((len(zs) - 1) * az + 1) * angular_count * nr > 250_000:
            raise ValueError("Use at most 250,000 nodes per mesh.")
        refined = {}
        for i, z in enumerate(zs):
            next_z = zs[min(i + 1, len(zs) - 1)]
            for j, angle in enumerate(angles):
                next_angle = angles[(j + 1) % na]
                corners = (depths[z, angle], depths[z, next_angle],
                           depths[next_z, angle], depths[next_z, next_angle])
                for axial_step in range(az if i < len(zs) - 1 else 1):
                    u = axial_step / az
                    for angular_step in range(1 if symmetry and j == na - 1 else ac):
                        v = angular_step / ac
                        key = (z + u * (next_z - z), angle + v * gaps[j])
                        refined[key] = tuple((1-u) * ((1-v)*a + v*b) + u * ((1-v)*c + v*d)
                                             for a, b, c, d in zip(*corners))
        depths = refined
        zs = sorted({z for z, _ in depths})
        angles = sorted({angle for _, angle in depths})
        na = len(angles)
    lines = ["*Heading", "WallScope registered two-surface pitting mesh", "** Mesh only. Use consistent length units.",
             "*Part, name=PITTED_CYLINDER", "*Node"]
    for z in zs:
        for angle in angles:
            inside, outside = depths[z, angle]
            c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
            ligament = tc - inside - outside
            for k in range(nr):
                r = radius + inside + ligament * k / radial_elements
                lines.append(f"{len(lines) - 4}, {r * c:.17g}, {r * s:.17g}, {z:.17g}")
    lines.append(f"*Element, type={element_type}, elset=WALL")
    surfaces = {"BORE": ("S6", []), "OUTSIDE": ("S4", []), "END_A": ("S1", []), "END_B": ("S2", [])}
    elements = 0
    for i in range(len(zs) - 1):
        for j in range(na - int(symmetry)):
            left = (i * na + j) * nr + 1
            right = (i * na + (j + 1) % na) * nr + 1
            for k in range(radial_elements):
                bottom = (left + k, left + k + 1, right + k + 1, right + k)
                top = tuple(node + na * nr for node in bottom)
                elements += 1
                lines.append(", ".join(map(str, (elements, *bottom, *top))))
                if k == 0:
                    surfaces["BORE"][1].append(elements)
                if k == radial_elements - 1:
                    surfaces["OUTSIDE"][1].append(elements)
                if i == 0:
                    surfaces["END_A"][1].append(elements)
                if i == len(zs) - 2:
                    surfaces["END_B"][1].append(elements)
    for name, (side, ids) in surfaces.items():
        lines.append(f"*Elset, elset={name}_ELEMENTS")
        for start in range(0, len(ids), 16):
            lines.append(", ".join(map(str, ids[start:start + 16])))
        lines.extend([f"*Surface, name={name}, type=ELEMENT", f"{name}_ELEMENTS, {side}"])
    if analysis is not None:
        lines[2] = "** Pressure-only closed-end cylinder. Consistent units. Annex 2D load basis supplied by analyst."
        lines.extend(["*Solid Section, elset=WALL, material=LIMIT_MATERIAL", ","])
    lines.extend(["*End Part", "*Assembly, name=ASSEMBLY", "*Instance, name=CYLINDER, part=PITTED_CYLINDER",
                  "*End Instance"])
    mesh = dict(nodes=len(zs) * na * nr, elements=elements,
                overlap_stations=sum(a > 0 and b > 0 for a, b in depths.values()),
                min_ligament=min(tc - a - b for a, b in depths.values()))
    if analysis is None:
        lines.append("*End Assembly")
    else:
        modulus, poisson, limit_yield, pressure, stop = analysis
        monitor_z, monitor_angle = max(
            ((z, angle) for z in (zs[:-1] if symmetry else zs[1:-1]) for angle in angles),
            key=lambda station: (sum(depths[station]), -abs(station[0] - (zs[-1] + zs[0]) / 2)))
        monitor_node = (zs.index(monitor_z) * na + angles.index(monitor_angle) + 1) * nr
        anchors = [1 + nr * index for index in (0, na // 3, 2 * na // 3)]
        end_bore = radius + end_inside
        end_wall = tc - end_inside - end_outside
        end_pressure = pressure * end_bore**2 / (end_wall * (2 * end_bore + end_wall))
        axis = "0., 0., 0., 0., 0., 1."
        lines.extend(["*Nset, nset=AXIAL_SUPPORT, instance=CYLINDER, generate", f"1, {na * nr}, 1"])
        if symmetry:
            lines.append("*Nset, nset=TANGENTIAL_ANCHORS, instance=CYLINDER, generate")
            for start in (*range(1, nr + 1), *range((na - 1) * nr + 1, na * nr + 1)):
                lines.append(f"{start}, {start + (len(zs) - 1) * na * nr}, {na * nr}")
            lines.extend(["*Nset, nset=GAUGE_0, instance=CYLINDER", str(((len(zs) - 1) * na + 1) * nr),
                          "*Nset, nset=GAUGE_180, instance=CYLINDER", str(len(zs) * na * nr),
                          "*Equation", "2", "GAUGE_0, 1, 1., GAUGE_180, 1, 1."])
        else:
            lines.extend(["*Nset, nset=TANGENTIAL_ANCHORS, instance=CYLINDER", ", ".join(map(str, anchors))])
        lines.extend([
                      "*Nset, nset=RADIAL_MONITOR, instance=CYLINDER", str(monitor_node),
        ])
        # The monitor may lie on a symmetry plane. Its local tangential axis
        # is collinear with the fixed global y direction there.
        if not symmetry:
            lines.extend(["*Transform, nset=TANGENTIAL_ANCHORS, type=C", axis])
        lines.extend(["*Transform, nset=RADIAL_MONITOR, type=C", axis,
                      "*End Assembly", "*Material, name=LIMIT_MATERIAL", "*Elastic", f"{modulus:.17g}, {poisson:.17g}",
                      "*Plastic", f"{limit_yield:.17g}, 0.", "*Boundary", "AXIAL_SUPPORT, 3, 3",
                      "TANGENTIAL_ANCHORS, 2, 2", "*Step, name=LIMIT_LOAD, nlgeom=NO, inc=250",
                      "*Static, Riks", f"0.02, 1., 1e-8, 0.05, , RADIAL_MONITOR, 1, {stop:.17g}",
                      "*Dsload", f"CYLINDER.BORE, P, {pressure:.17g}", f"CYLINDER.END_B, P, {-end_pressure:.17g}",
                      "*Output, field, frequency=1", "*Node Output", "U, RF", "*Element Output", "S, PEEQ",
                      "*Output, history, frequency=1", "*Node Output, nset=RADIAL_MONITOR", "U1",
                      "*End Step"])
        mesh.update(element_type=element_type, reference_pressure=pressure, end_traction=end_pressure, limit_yield=limit_yield,
                    radial_stop=stop, radial_monitor_z=monitor_z, radial_monitor_angle=monitor_angle, symmetry=bool(symmetry))
    return "\n".join(lines) + "\n", mesh


def part6_layers_from_couples(text, tc, hoop, axial):
    """Derive Eq. 6.32 layer inputs for screened, non-overlapping ID and OD pit couples."""
    tc = number(tc, "Future-corroded wall", positive=True)
    hoop = number(hoop, "Hoop membrane stress", positive=True)
    axial = number(axial, "Longitudinal membrane stress", minimum=0)
    stress_scale = max(hoop, axial)
    records = csv_rows(text)
    if not records or tuple(field.strip().lower() for field in records[0]) != PART6_TWO_SURFACE_COLUMNS:
        raise ValueError("Use this two-surface couple header: " + ",".join(PART6_TWO_SURFACE_COLUMNS))
    if not 2 <= len(records) - 1 <= 95:
        raise ValueError("Enter 2 to 95 screened couples from both faces.")
    faces = {"inside": set(), "outside": set()}
    couples = {}
    for line, row in enumerate(records[1:], 2):
        if len(row) != len(PART6_TWO_SURFACE_COLUMNS) or row[0].strip().lower() not in faces or not row[1].strip():
            raise ValueError(f"Row {line}: supply a surface and a complete measured pit couple.")
        face = row[0].strip().lower()
        label = row[1].strip()
        if label in couples:
            raise ValueError(f"Row {line}: couple IDs must be unique across both faces.")
        spacing = number(row[2], "Center spacing", positive=True)
        angle = number(row[3], "Couple angle", minimum=0)
        di, wi, dj, wj = (number(value, field, positive=field.startswith("diameter"), minimum=0)
                          for value, field in zip(row[4:], PART6_COUPLE_COLUMNS[3:]))
        depth = max(wi, wj)
        ligament_fraction = 1 - (di / 2 + dj / 2) / spacing
        if angle >= 360 or not 0 < depth < tc or ligament_fraction <= 0:
            raise ValueError(f"{label}: check angle, positive remaining wall, and separation of pit footprints.")
        efficiency = _pit_couple_efficiency(hoop / stress_scale, axial / stress_scale, angle, ligament_fraction)
        faces[face].add(depth)
        couples[label] = (face, depth, efficiency)
    if not all(faces.values()):
        raise ValueError("Provide screened couples on both faces.")
    if sum(max(depths) for depths in faces.values()) >= tc:
        raise ValueError("The deepest layers leave no solid band across the section. Use a separate Level 3 assessment.")
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(PART6_LAYER_COLUMNS)
    bands = {face: list(zip([0, *sorted(depths)], sorted(depths))) for face, depths in faces.items()}
    for label, (face, depth, efficiency) in couples.items():
        for index, (lo, hi) in enumerate(bands[face], 1):
            if hi <= depth:
                writer.writerow([label, f"{face}-{index}", hi - lo, efficiency])
    return output.getvalue()


def part6_layered_rsf(text, tc):
    """Evaluate Eq. 6.32 from verified layer assignments and efficiencies for non-overlapping pitting."""
    tc = number(tc, "Future-corroded wall", positive=True)
    data = csv_rows(text)
    if not data or tuple(value.strip().lower() for value in data[0]) != PART6_LAYER_COLUMNS:
        raise ValueError("Use this layered assessment header: " + ",".join(PART6_LAYER_COLUMNS))
    if not 1 <= len(data) - 1 <= 5000:
        raise ValueError("Enter 1 to 5,000 affected layer rows.")
    groups = {}
    for line, row in enumerate(data[1:], 2):
        if len(row) != 4 or not all(value.strip() for value in row):
            raise ValueError(f"Row {line}: supply couple, layer, thickness and efficiency.")
        couple, layer = (value.strip() for value in row[:2])
        layers = groups.setdefault(couple, {})
        efficiency = number(row[3], "Layer efficiency", minimum=0)
        if layer in layers or efficiency > 1:
            raise ValueError(f"Row {line}: use a unique layer per couple and efficiency between 0 and 1.")
        layers[layer] = (number(row[2], "Layer thickness", positive=True), efficiency)
    results = []
    for couple, layers in groups.items():
        affected = math.fsum(thickness for thickness, _ in layers.values())
        if affected > tc and not math.isclose(affected, tc, rel_tol=1e-12):
            raise ValueError(f"{couple}: listed layers exceed the future wall thickness.")
        remainder = max(0.0, tc - affected)
        if not remainder and all(efficiency < 1 for _, efficiency in layers.values()):
            raise ValueError(f"{couple}: include a solid layer or leave a solid wall remainder.")
        reduction = math.fsum(thickness / tc * (1 - efficiency) for thickness, efficiency in layers.values())
        results.append([couple, affected, remainder, 1 - reduction])
    return mean(row[-1] for row in results), results


PART5_METHOD = "API 579-1/ASME FFS-1 (2021), Part 5, cylindrical shell under internal pressure"
PART5_PROFILE_COLUMNS = ("position", "thickness")
PART5_SECTOR_COLUMNS = ("start_deg", "end_deg", "thickness")
PART5_FOLIAS = (1.0010, -.014195, .29090, -.096420, .020890, -.0030540,
                2.9570e-4, -1.8462e-5, 7.1553e-7, -1.5631e-8, 1.4656e-10)


def _part5_strength(length, loss_fraction, size_scale):
    parameter = number(1.285 * length / size_scale, "Flaw length parameter", positive=True)
    folias = 0.0
    for coefficient in reversed(PART5_FOLIAS):
        folias = folias * min(parameter, 20.0) + coefficient
    return parameter, folias, (1.0 - loss_fraction) / (1.0 - loss_fraction / folias)


def _part5_profile_readings(text):
    rows = csv_rows(text or "")
    if not rows or tuple(value.strip().lower() for value in rows[0]) != PART5_PROFILE_COLUMNS:
        raise ValueError("Use the profile header position,thickness.")
    if not 3 <= len(rows) - 1 <= 501 or any(len(row) != 2 for row in rows[1:]):
        raise ValueError("Enter 3 to 501 paired position and thickness readings.")
    readings = [(number(x, "Station position"), number(t, "Thickness", minimum=0)) for x, t in rows[1:]]
    positions, thicknesses = zip(*readings)
    return positions, thicknesses


def _part5_profile(text, reference):
    positions, thicknesses = _part5_profile_readings(text)
    spacing = number(positions[1] - positions[0], "Station spacing", positive=True)
    for left, right in zip(positions, positions[1:]):
        if not math.isclose(right - left, spacing, rel_tol=1e-8):
            raise ValueError("Use increasing, uniformly spaced profile positions.")
    if min(thicknesses[0], thicknesses[-1]) < reference:
        raise ValueError("Bound the thin area with measured stations at or above the reference thickness.")
    return positions, thicknesses, spacing


def part5_section_from_profile(profile, diameter, reference, fca, local_fca, circumferential_efficiency, assessment_rsf,
                               face="Inside"):
    """Table 5.4 rectangle over the full, assessor-selected circumferential flaw span."""
    if face not in ("Inside", "Outside"):
        raise ValueError("Select an inside or outside flaw surface.")
    positions, thicknesses = _part5_profile_readings(profile)
    if any(right <= left for left, right in zip(positions, positions[1:])):
        raise ValueError("Circumferential stations must increase from one flaw boundary to the other.")
    width = number(positions[-1] - positions[0], "Circumferential flaw width", positive=True)
    diameter = number(diameter, "Future-corroded inside diameter", positive=True)
    reference = number(reference, "Measured reference wall", positive=True)
    fca = number(fca, "Future allowance away from the flaw", minimum=0)
    local_fca = number(local_fca, "Future allowance in the flaw", minimum=0)
    tc = number(reference - fca, "Future reference wall", positive=True)
    minimum = min(thicknesses)
    ligament = number(minimum - local_fca, "Future local ligament", positive=True)
    if ligament >= tc:
        raise ValueError("The circumferential profile must show local thinning after the allowances.")
    thickness_ratio = ligament / tc
    if thickness_ratio < .2 and not math.isclose(thickness_ratio, .2, rel_tol=1e-12):
        raise ValueError("The remaining thickness ratio is below the Part 5 screening limit of 0.20.")
    efficiency = number(circumferential_efficiency, "Circumferential joint efficiency", positive=True)
    rsf = number(assessment_rsf, "Assessed remaining strength factor", positive=True)
    if max(rsf, efficiency) > 1:
        raise ValueError("Assessed RSF and circumferential joint efficiency must be at most 1.")

    depth = tc - ligament
    inner = diameter / 2
    outer = inner + tc
    is_inside = face == "Inside"
    flaw_radius = inner + depth if is_inside else inner + ligament
    removed_inner, removed_outer = (inner, flaw_radius) if is_inside else (flaw_radius, outer)
    point_radius = outer if is_inside else flaw_radius
    theta = width / (2 * flaw_radius)
    if theta >= math.pi:
        raise ValueError("The rectangular section requires a local flaw shorter than a full circumference.")
    scale = math.sqrt(number(diameter * tc, "Diameter times reference wall", positive=True))
    parameter = number(1.285 * width / scale, "Circumferential flaw parameter", positive=True)
    if parameter > 9 and not math.isclose(parameter, 9, rel_tol=1e-12):
        raise ValueError("The circumferential flaw parameter exceeds the equation limit of 9.")
    parameter_squared = parameter * parameter
    folias = ((1 + parameter_squared * (.1401 + .002046 * parameter_squared))
              / (1 + parameter_squared * (.09556 + .0005024 * parameter_squared)))

    # Subtract the annular sector removed at the selected face. Factored radial
    # differences retain precision for a thin wall or a shallow flaw.
    sine, cosine = math.sin(theta), math.cos(theta)
    annulus_area = math.pi * tc * (outer + inner)
    lost_area = theta * depth * (removed_outer + removed_inner)
    net_area = number(annulus_area - lost_area, "Net metal area", positive=True)
    pressure_area = number(math.pi * inner * inner + (lost_area if is_inside else 0), "Bore thrust area", positive=True)
    radial_sum = removed_outer * removed_outer + removed_inner * removed_inner
    first_moment = (2 / 3) * sine * depth * (radial_sum + removed_outer * removed_inner)
    force_arm = first_moment / net_area
    pressure_arm = force_arm + (first_moment / pressure_area if is_inside else 0)
    annulus_inertia = annulus_area * (outer * outer + inner * inner) / 4
    radial_fourth = depth * (removed_outer + removed_inner) * radial_sum / 4
    ix = annulus_inertia - radial_fourth * (theta + sine * cosine) - net_area * force_arm * force_arm
    iy = annulus_inertia - radial_fourth * (theta - sine * cosine)
    # Table 5.4 effective torsion area At + Atf.
    mean_radius = (inner + outer) / 2
    torsion_area = number(math.pi * mean_radius * mean_radius + (1 if is_inside else -1) * width * depth / 4,
                          "Effective torsion area", positive=True)
    section = dict(net_area=net_area, pressure_area=pressure_area,
                   ix=number(ix, "Centroidal Ix", positive=True), iy=number(iy, "Centroidal Iy", positive=True),
                   x_a=0.0, y_a=point_radius + force_arm, x_b=point_radius * sine, y_b=point_radius * cosine + force_arm,
                   force_arm=force_arm, pressure_arm=pressure_arm, torsion_area=torsion_area, ligament=ligament,
                   circumferential_efficiency=efficiency, longitudinal_stress_factor=1 + depth / ligament * (1 - 1 / folias),
                   hoop_per_pressure=number((inner / tc + .6) / rsf, "Hoop stress per unit pressure", positive=True))
    details = dict(section_method=f"API 579-1/ASME FFS-1 (2021), Table 5.4, {face.lower()}-surface rectangular LTA",
                   flaw_surface=face, diameter=diameter, reference=reference, fca=fca, local_fca=local_fca, future_wall=tc,
                   assessment_rsf=rsf, profile_start=positions[0], profile_end=positions[-1],
                   station_count=len(positions), profile_width=width, minimum_thickness=minimum,
                   outside_diameter=2 * outer, flaw_diameter=2 * flaw_radius, half_angle_rad=theta,
                   loss_depth=depth, thickness_ratio=thickness_ratio,
                   lost_area=lost_area, width_parameter=parameter, circumferential_folias=folias)
    return section, details


def part5_pressure_from_profile(profile, diameter, reference, fca, local_fca, circumferential_efficiency, assessment_rsf,
                                loads, pressure_cap, material_allowable, allowable_rsf, face="Inside"):
    """Derive a rectangular flaw section and assess its governing stresses."""
    section, details = part5_section_from_profile(profile, diameter, reference, fca, local_fca,
                                                 circumferential_efficiency, assessment_rsf, face)
    radius = section["y_a"] - section["force_arm"]
    result, rows = part5_pressure_from_loads(section, loads, pressure_cap, material_allowable, allowable_rsf,
                                            flaw_arc=(radius, details["half_angle_rad"]))
    return {**result, **details, **section}, rows


def part5_irregular_section(profile, diameter, reference, fca, local_fca, efficiency, assessment_rsf,
                            face, longitudinal_factor, torsion_area):
    """Integrate the net section of a stepped circumferential inspection profile."""
    if face not in ("Inside", "Outside"):
        raise ValueError("Select an inside or outside flaw surface.")
    inner = number(diameter, "Future-corroded inside diameter", positive=True) / 2
    reference = number(reference, "Measured reference wall", positive=True)
    fca = number(fca, "Future allowance away from the flaw", minimum=0)
    local_fca = number(local_fca, "Future allowance in the flaw", minimum=0)
    tc = number(reference - fca, "Future reference wall", positive=True)
    efficiency = number(efficiency, "Circumferential joint efficiency", positive=True)
    rsf = number(assessment_rsf, "Assessed remaining strength factor", positive=True)
    if max(efficiency, rsf) > 1:
        raise ValueError("Assessed RSF and circumferential joint efficiency must be at most 1.")
    factor = number(longitudinal_factor, "Verified longitudinal stress factor", positive=True)
    torsion_area = number(torsion_area, "Verified effective torsion area", positive=True)
    records = csv_rows(profile or "")
    if not records or tuple(cell.strip().lower() for cell in records[0]) != PART5_SECTOR_COLUMNS:
        raise ValueError("Use the irregular profile header start_deg,end_deg,thickness.")
    if not 1 <= len(records) - 1 <= 500 or any(len(row) != 3 for row in records[1:]):
        raise ValueError("Enter 1 to 500 angular sectors with measured wall thickness.")
    sectors = [(number(start, "Start angle"), number(end, "End angle"),
                min(tc, number(thickness, "Measured thickness", positive=True) - local_fca))
               for start, end, thickness in records[1:]]
    first, last = sectors[0][0], sectors[-1][1]
    if not 0 < last - first < 360 or any(start >= end for start, end, _ in sectors) or any(
            left[1] != right[0] for left, right in zip(sectors, sectors[1:])):
        raise ValueError("Use adjacent, increasing sectors spanning less than 360 degrees.")
    ligament = min(thickness for _, _, thickness in sectors)
    if ligament >= tc or ligament / tc < .2 - 1e-12:
        raise ValueError("The profile must show local thinning with at least 20% of the future wall remaining.")
    midpoint = first + (last - first) / 2
    outer = inner + tc
    lost, first_x, first_y, inertia_x, inertia_y, product = ([] for _ in range(6))
    arcs = []
    for start, end, wall in sectors:
        left, right = math.radians(start - midpoint), math.radians(end - midpoint)
        ri, ro = (outer - wall, outer) if face == "Inside" else (inner, inner + wall)
        # Both radial boundaries bound a linear bending stress in each sector.
        arcs.extend(((ri, left, right), (ro, left, right)))
        a, b = (inner, ri) if face == "Inside" else (ro, outer)
        width = right - left
        radial_area = (tc - wall) * (a + b)
        radial_moment = (tc - wall) * (a*a + a*b + b*b) / 3
        radial_inertia = radial_area * (a*a + b*b) / 4
        cosine_integral = (math.sin(2*right) - math.sin(2*left)) / 4
        lost.append(radial_area * width / 2)
        first_x.append(radial_moment * (math.cos(left) - math.cos(right)))
        first_y.append(radial_moment * (math.sin(right) - math.sin(left)))
        inertia_x.append(radial_inertia * (width / 2 + cosine_integral))
        inertia_y.append(radial_inertia * (width / 2 - cosine_integral))
        product.append(radial_inertia * (math.cos(2*left) - math.cos(2*right)) / 4)
    loss_area = math.fsum(lost)
    area_wall = math.pi * tc * (outer + inner)
    net_area = number(area_wall - loss_area, "Net metal area", positive=True)
    enclosed = math.pi * inner * inner + (loss_area if face == "Inside" else 0)
    qx, qy = math.fsum(first_x), math.fsum(first_y)
    arm_x, arm_y = qx / net_area, qy / net_area
    pressure_arm_x = arm_x + (qx / enclosed if face == "Inside" else 0)
    pressure_arm_y = arm_y + (qy / enclosed if face == "Inside" else 0)
    inertia_wall = area_wall * (inner*inner + outer*outer) / 4
    ix = inertia_wall - math.fsum(inertia_x) - net_area * arm_y**2
    iy = inertia_wall - math.fsum(inertia_y) - net_area * arm_x**2
    ixy = -math.fsum(product) - net_area * arm_x * arm_y
    section = dict(net_area=net_area, pressure_area=enclosed, ix=ix, iy=iy, force_arm=arm_y, pressure_arm=pressure_arm_y,
                   torsion_area=torsion_area, ligament=ligament, circumferential_efficiency=efficiency,
                   longitudinal_stress_factor=factor, hoop_per_pressure=(inner / tc + .6) / rsf)
    details = dict(section_method="API 579-1/ASME FFS-1 (2021), §5.4.3.4(c), stepped section",
                   flaw_surface=face, diameter=inner * 2, reference=reference, fca=fca, local_fca=local_fca,
                   future_wall=tc, assessment_rsf=rsf, angular_span=last-first, sector_count=len(sectors),
                   lost_area=loss_area, ixy=ixy, force_arm_x=arm_x, pressure_arm_x=pressure_arm_x)
    return section, details, (ixy, arm_x, pressure_arm_x, tuple(arcs))


def part5_pressure_from_irregular(profile, diameter, reference, fca, local_fca, efficiency, assessment_rsf, face,
                                  longitudinal_factor, torsion_area, loads, cap, material_allowable, allowable_rsf):
    section, details, geometry = part5_irregular_section(profile, diameter, reference, fca, local_fca, efficiency,
                                                       assessment_rsf, face, longitudinal_factor, torsion_area)
    result, rows = part5_pressure_from_loads(section, loads, cap, material_allowable, allowable_rsf, irregular=geometry)
    return {**result, **details, **section}, rows


def _part5_weakest_window(positions, thicknesses, spacing, tc, local_fca, size_scale):
    """Return the minimum-RSF subsection of the CTP.

    Thicknesses are linearly interpolated at half-stations. Every subsection between two half-station
    endpoints is evaluated, including subsections that are not centered on a reading. The minimum over all
    of them is a lower bound on the RSF from any coarser subdivision of the same profile.
    """
    depths = [tc - (t - local_fca) for t in thicknesses]
    half_depths = [depths[0]]
    for left, right in zip(depths, depths[1:]):
        half_depths.extend(((left + right) / 2, right))
    areas = [0.0]
    half_spacing = spacing / 2
    for left, right in zip(half_depths, half_depths[1:]):
        low, high = sorted((left, right))
        if high <= 0:
            area = 0.0
        elif low < 0:
            area = half_spacing * high / 2 * (high / (high - low))
        else:
            area = half_spacing * (low + high) / 2
        areas.append(areas[-1] + area)
    best = None
    last = len(areas) - 1
    if max(depths) <= 0:
        return best
    for left in range(last):
        for right in range(left + 1, last + 1):
            area = areas[right] - areas[left]
            if area <= 0:
                continue
            length = (right - left) * half_spacing
            original_area = length * tc
            parameter, folias, rsf = _part5_strength(length, area / original_area, size_scale)
            if best is None or rsf < best["rsf"]:
                best = dict(rsf=rsf, start=positions[0] + left * half_spacing,
                            end=positions[0] + right * half_spacing, left=left, right=right,
                            length=length, loss_area=area, original_area=original_area,
                            parameter=parameter, folias=folias)
    # Report the thinnest reading inside the governing subsection.
    stations = range((best.pop("left") + 1) // 2, best.pop("right") // 2 + 1)
    best["center"] = positions[min(stations, key=thicknesses.__getitem__)]
    return best


def part5_local_thin_area(level, units, diameter, reference, fca, local_fca, width, discontinuity,
                          longitudinal_efficiency, circumferential_efficiency, base_mawp, required_pressure,
                          allowable_rsf, minimum=None, length=None, profile="", vessel_allowable=None, component="Vessel",
                          pipe_y=None):
    """Assess one smooth local thin area using a supplied future-corroded shell ID and base MAWP."""
    if level not in (1, 2) or units not in B31G_UNITS or component not in ("Vessel", "Piping"):
        raise ValueError("Select Level 1 or 2 and a supported unit system.")
    diameter = number(diameter, "Future-corroded inside diameter", positive=True)
    reference = number(reference, "Reference wall thickness", positive=True)
    fca = number(fca, "Future allowance away from the flaw", minimum=0)
    local_fca = number(local_fca, "Future allowance in the flaw", minimum=0)
    tc = number(reference - fca, "Reference thickness after future allowance", positive=True)
    width = number(width, "Circumferential extent", positive=True)
    discontinuity = number(discontinuity, "Distance to nearest major discontinuity", minimum=0)
    el = number(longitudinal_efficiency, "Longitudinal weld efficiency", positive=True)
    ec = number(circumferential_efficiency, "Circumferential weld efficiency", positive=True)
    mawp = number(base_mawp, "Base MAWP at the future-corroded condition", positive=True)
    pressure = number(required_pressure, "Required pressure", positive=True)
    allowable = number(allowable_rsf, "Allowable RSF", positive=True)
    if max(el, ec, allowable) > 1 or width >= math.pi * diameter:
        raise ValueError("Efficiencies and allowable RSF must be at most 1. A full-wrap flaw is outside this method.")
    readings = ()
    if level == 2:
        positions, thicknesses, spacing = _part5_profile(profile, reference)
        readings = tuple(zip(positions, thicknesses))
        length, minimum = positions[-1] - positions[0], min(thicknesses)
    else:
        minimum = number(minimum, "Minimum measured thickness", minimum=0)
        length = number(length, "Longitudinal extent", positive=True)
    ligament = minimum - local_fca
    rt = number(ligament / tc, "Remaining thickness ratio")
    scale = math.sqrt(number(diameter * tc, "Diameter times reference thickness", positive=True))
    floor = ((1.3 if component == "Piping" else 2.5) if B31G_UNITS[units][0] == "mm" else
             (.05 if component == "Piping" else .1))
    required_distance = 1.8 * scale
    width_limit = 2 * length * el / ec
    result = dict(method=PART5_METHOD, level=level, units=units, component=component, diameter=diameter, reference=reference, fca=fca,
                  local_fca=local_fca, tc=tc, minimum=minimum, ligament=ligament, rt=rt, length=length, width=width,
                  width_limit=width_limit, discontinuity=discontinuity, required_distance=required_distance,
                  minimum_ligament=floor, el=el, ec=ec, base_mawp=mawp, required_pressure=pressure,
                  allowable_rsf=allowable, rsf=None, longitudinal_mawp=None, assessment_mawp=None, window=None,
                  readings=readings)
    issues = []
    if ligament < floor or rt < .2:
        issues.append("Remaining ligament or thickness ratio is below the screening limit")
    if discontinuity < required_distance:
        issues.append("Distance to a major structural discontinuity is below the screening limit")
    if rt >= 1:
        issues.append("The inputs show no effective local thinning")
    if issues:
        return dict(result, status=". ".join(issues))
    if level == 1:
        parameter, folias, rsf = _part5_strength(length, 1 - rt, scale)
        result.update(parameter=parameter, folias=folias, rsf=rsf)
    else:
        window = _part5_weakest_window(positions, thicknesses, spacing, tc, local_fca, scale)
        result.update(window=window, parameter=window["parameter"], folias=window["folias"], rsf=window["rsf"])
    longitudinal_mawp = mawp * min(1.0, result["rsf"] / allowable)
    result["longitudinal_mawp"] = longitudinal_mawp
    final = longitudinal_mawp
    if width > width_limit:
        if vessel_allowable is None:
            return dict(result, status="Circumferential extent requires a separate assessment or a verified allowable stress")
        allowable_stress = number(vessel_allowable, "Allowable stress at the assessment temperature", positive=True)
        se = allowable_stress * ec
        if component == "Piping":
            if pipe_y is None:
                return dict(result, status="The wide-flaw straight-pipe check requires the verified B31.3 Y coefficient")
            y = number(pipe_y, "Verified B31.3 Y coefficient", minimum=0)
            outside = diameter + 2 * tc
            if y > 1 or tc >= outside / 6 or longitudinal_mawp > .385 * se:
                return dict(result, status="Outside the supported thin-wall straight-pipe equation")
            required_wall = longitudinal_mawp * outside / (4 * (se + longitudinal_mawp * y))
            result.update(pipe_outside_diameter=outside, pipe_y=y)
        else:
            if tc >= diameter / 4 or longitudinal_mawp > 1.25 * se:
                return dict(result, status="Circumferential extent is outside the supported thin-vessel equation")
            required_wall = longitudinal_mawp / (2 * se + .4 * longitudinal_mawp) * (diameter / 2)
        result.update(vessel_allowable=allowable_stress, circumferential_required_wall=required_wall)
        final = longitudinal_mawp * min(1.0, ligament / required_wall)
        result["circumferential_mawp"] = final
    status = ("Meets required pressure within supported checks" if pressure <= final
              else "Reduced MAWP is below required pressure")
    return dict(result, assessment_mawp=final, status=status)


def b31g_printed_lookup(text, source, wall, depth, length):
    """Read the assessor-selected Section 3 matrix, with depth rows and nominal wall columns."""
    source = str(source or "").strip()
    if not source:
        raise ValueError("Record the edition and table identifier for this pipe-size range.")
    wall = number(wall, "Nominal wall", positive=True)
    depth = number(depth, "Maximum depth", minimum=0)
    length = number(length, "Longitudinal extent", positive=True)
    result = dict(table_source=source, nominal_wall=wall, measured_depth=depth, measured_length=length,
                  selected_wall=None, selected_depth=None, allowable_length=None)
    ratio = depth / wall
    if ratio > .8:
        return dict(result, status="Depth exceeds 80% of nominal wall. Table lookup is outside scope.")
    if ratio <= .1:
        return dict(result, status="No length limit under the Section 3 shallow-depth rule.")
    rows = csv_rows(text)
    if len(rows) < 2 or len(rows[0]) < 2 or rows[0][0].strip().lower() != "depth":
        raise ValueError("Use depth as the first header followed by the printed nominal wall thicknesses.")
    walls = [number(value, "Table wall", positive=True) for value in rows[0][1:]]
    if any(len(row) != len(rows[0]) for row in rows[1:]):
        raise ValueError("Each table depth row must contain a cell for every wall column.")
    depths = [number(row[0], "Table depth", minimum=0) for row in rows[1:]]
    if any(a >= b for a, b in zip(walls, walls[1:])) or any(a >= b for a, b in zip(depths, depths[1:])):
        raise ValueError("Table walls and depths must each be strictly increasing.")
    eligible_walls = [i for i, value in enumerate(walls) if value <= wall]
    depth_row = next((i for i, value in enumerate(depths) if value >= depth), None)
    if not eligible_walls or depth_row is None:
        raise ValueError("The supplied table has no equal-or-thinner wall or equal-or-deeper depth.")
    column = eligible_walls[-1]
    cell = rows[depth_row + 1][column + 1].strip()
    result.update(selected_wall=walls[column], selected_depth=depths[depth_row])
    if cell.lower() == "no limit":
        return dict(result, status="Printed cell specifies no length limit.")
    if cell in ("", "-", "—", "...", "…"):
        return dict(result, status="Selected cell has no tabulated allowable length.")
    allowable = number(cell, "Printed allowable length", minimum=0)
    status = "Within tabulated length" if length <= allowable else "Exceeds tabulated length"
    return dict(result, allowable_length=allowable, status=status)


def b31g_allowable_length(d_over_t, diameter, wall):
    """Original-method maximum longitudinal extent; inf below 10% depth, None above 80%."""
    if d_over_t <= 0.10:
        return math.inf
    if d_over_t > 0.80 + 1e-12:
        return None
    if d_over_t <= 0.175:
        factor = 4.0
    else:
        factor = min(4.0, math.sqrt((d_over_t / (1.1 * d_over_t - 0.15)) ** 2 - 1))
    return 1.12 * factor * math.sqrt(diameter * wall)


def b31g_failure_stress(method, d_over_t, length, diameter, wall, flow):
    z = length ** 2 / (diameter * wall)
    if method == B31G_METHODS[0]:
        if z <= 20:
            folias = math.sqrt(1 + 0.8 * z)
            stress = flow * (1 - 2 / 3 * d_over_t) / (1 - 2 / 3 * d_over_t / folias)
        else:
            folias = None
            stress = flow * (1 - d_over_t)
    else:
        folias = math.sqrt(1 + 0.6275 * z - 0.003375 * z ** 2) if z <= 50 else 0.032 * z + 3.3
        stress = flow * (1 - 0.85 * d_over_t) / (1 - 0.85 * d_over_t / folias)
    return z, folias, stress


def b31g_inputs(diameter, wall, smys, smts, flow, pressure, safety, units):
    if units not in B31G_UNITS:
        raise ValueError("Select a unit system.")
    diameter = number(diameter, "Outside diameter", positive=True)
    wall = number(wall, "Wall thickness", positive=True)
    if wall >= diameter / 2:
        raise ValueError("Wall thickness must be less than half the outside diameter.")
    smys = number(smys, "SMYS", positive=True)
    smts = None if smts in (None, "") else number(smts, "SMTS", positive=True)
    if smts is not None and smts < smys:
        raise ValueError("SMTS must not be below SMYS.")
    flow = None if flow in (None, "") else number(flow, "User-defined flow stress", positive=True)
    return dict(diameter=diameter, wall=wall, smys=smys, smts=smts, flow=flow, units=units,
                pressure=number(pressure, "Operating pressure", minimum=0),
                safety=number(safety, "Safety factor", minimum=1))


def b31g_flow(method, pipe):
    if pipe["flow"] is not None:
        return pipe["flow"], "User-defined"
    if method == B31G_METHODS[0]:
        value, basis = 1.1 * pipe["smys"], "1.1 SMYS"
    else:
        value, basis = pipe["smys"] + B31G_UNITS[pipe["units"]][2], f"SMYS + {B31G_UNITS[pipe['units']][2]:g} {B31G_UNITS[pipe['units']][1]}"
    if pipe["smts"] is not None and value > pipe["smts"]:
        return pipe["smts"], basis + ", capped at SMTS"
    return value, basis


def b31g_level1(method, depth, length, pipe):
    ratio = depth / pipe["wall"]
    flow, _ = b31g_flow(method, pipe)
    if ratio > 0.8 + 1e-12:
        return [method, ratio, length, None, None, flow, None, None, None, None, None, None,
                "Outside method: depth exceeds 80% of wall"]
    z, folias, stress = b31g_failure_stress(method, ratio, length, pipe["diameter"], pipe["wall"], flow)
    failure = 2 * stress * pipe["wall"] / pipe["diameter"]
    safe = failure / pipe["safety"]
    hoop = pipe["pressure"] * pipe["diameter"] / (2 * pipe["wall"])
    ratio_p = None if pipe["pressure"] == 0 else safe / pipe["pressure"]
    erf = pipe["pressure"] / safe
    verdict = "Meets method criterion" if safe >= pipe["pressure"] else "Does not meet method criterion"
    return [method, ratio, length, z, folias, flow, stress, failure, safe, hoop, ratio_p, erf, verdict]


def b31g_flaw(diameter, wall, depth, length, smys, smts, flow, pressure, safety, units,
              depth_uncertainty=None, length_uncertainty=None):
    """Single-flaw Level 0 basis and Level 1 results for both methods, with optional sizing allowances."""
    pipe = b31g_inputs(diameter, wall, smys, smts, flow, pressure, safety, units)
    depth = number(depth, "Maximum depth", minimum=0)
    length = number(length, "Longitudinal extent", positive=True)
    depth_add = 0.0 if depth_uncertainty in (None, "") else number(depth_uncertainty, "Depth uncertainty", minimum=0)
    length_add = 0.0 if length_uncertainty in (None, "") else number(length_uncertainty, "Length uncertainty", minimum=0)
    depth_eff, length_eff = depth + depth_add * pipe["wall"], length + length_add
    if depth_eff >= pipe["wall"]:
        raise ValueError("Depth including uncertainty must be less than the wall thickness.")
    ratio = depth_eff / pipe["wall"]
    allowable = b31g_allowable_length(ratio, pipe["diameter"], pipe["wall"])
    if allowable is None:
        level0 = "Outside method: depth exceeds 80% of wall"
    elif math.isinf(allowable):
        level0 = "Depth at or below 10% of wall: no length limit in the original method"
    else:
        level0 = "Within allowable length" if length_eff <= allowable else "Exceeds allowable length"
    level1 = [b31g_level1(method, depth_eff, length_eff, pipe) for method in B31G_METHODS]
    return dict(pipe=pipe, depth=depth_eff, length=length_eff, d_over_t=ratio, level0_allowable=allowable,
                level0=level0, level1=level1)


def b31g_grid_profile(text, wall, spacing, first_row, last_row, first_column, last_column):
    """Return the bounding station span and minimum thickness at each selected axial station."""
    wall = number(wall, "Nominal wall", positive=True)
    spacing = number(spacing, "Axial spacing", positive=True)
    grid, _ = grid_analysis(text)
    bounds = [number(value, label, positive=True) for value, label in zip(
        (first_row, last_row, first_column, last_column),
        ("First row", "Last row", "First column", "Last column"))]
    if any(not value.is_integer() for value in bounds):
        raise ValueError("Use whole-number grid indices.")
    r1, r2, c1, c2 = map(int, bounds)
    if not (1 <= r1 <= r2 <= len(grid) and 1 <= c1 < c2 <= len(grid[0])):
        raise ValueError("Select a valid row range and at least two axial columns.")
    length = number((c2 - c1) * spacing, "Bounding station span", positive=True)
    profile = []
    for column in range(c1 - 1, c2):
        cells = [grid[row][column] for row in range(r1 - 1, r2)]
        if any(value is None for value in cells):
            raise ValueError(f"Column {column + 1} has a missing reading in the selected rows.")
        thickness = min(cells)
        profile.append([column + 1, column * spacing, r1 + cells.index(thickness), thickness,
                        max(0.0, wall - thickness)])
    if profile[0][-1] > 0 or profile[-1][-1] > 0:
        raise ValueError("Select bounding axial stations with all readings at or above nominal wall.")
    depth = max(row[-1] for row in profile)
    if depth <= 0:
        raise ValueError("The selected window contains no measured loss relative to nominal wall.")
    return depth, length, profile


def b31g_level0_curve(diameter, wall, points=120):
    curve = []
    for i in range(points + 1):
        ratio = 0.10 + 0.70 * i / points
        value = b31g_allowable_length(max(ratio, 0.1000001), diameter, wall)
        curve.append((value, ratio))
    return curve


def b31g_level1_curve(method, pipe, max_length, points=120):
    """Critical d/t against length where safe pressure equals operating pressure (bisection)."""
    if pipe["pressure"] <= 0:
        return []
    curve = []
    for i in range(1, points + 1):
        length = max_length * i / points
        def margin(ratio):
            return b31g_level1(method, ratio * pipe["wall"], length, pipe)[8] - pipe["pressure"]
        if margin(0.0) < 0:
            continue
        if margin(0.8) >= 0:
            curve.append((length, 0.8))
            continue
        low, high = 0.0, 0.8
        for _ in range(60):
            mid = (low + high) / 2
            low, high = (mid, high) if margin(mid) >= 0 else (low, mid)
        curve.append((length, low))
    return curve


def ili_batch(text, diameter, wall, smys, smts, flow, pressure, safety, units, method, interaction,
              depth_uncertainty=None, length_uncertainty=None):
    """Group ILI anomalies whose axial and circumferential gaps are both within X*t, then assess each group.

    Coordinates share the length unit of D. Circumferential positions are arc lengths from 0 to pi*D;
    an anomaly may not cross the 0 position. Gaps are measured across the 0 position as well.
    """
    pipe = b31g_inputs(diameter, wall, smys, smts, flow, pressure, safety, units)
    if method not in B31G_METHODS:
        raise ValueError("Select a Level 1 method.")
    limit = number(interaction, "Interaction multiplier", minimum=0) * pipe["wall"]
    depth_add = 0.0 if depth_uncertainty in (None, "") else number(depth_uncertainty, "Depth uncertainty", minimum=0)
    length_add = 0.0 if length_uncertainty in (None, "") else number(length_uncertainty, "Length uncertainty", minimum=0)
    rows = csv_rows(text)
    if not rows or tuple(field.strip().lower() for field in rows[0]) != ILI_COLUMNS:
        raise ValueError("Use this header: " + ",".join(ILI_COLUMNS))
    if not 1 <= len(rows) - 1 <= 20_000:
        raise ValueError("Enter between 1 and 20,000 anomalies.")
    circumference = math.pi * pipe["diameter"]
    defects, seen = [], set()
    for index, record in enumerate(rows[1:], 2):
        try:
            if len(record) != len(ILI_COLUMNS) or not record[0].strip():
                raise ValueError("Row is incomplete.")
            label = record[0].strip()
            if label in seen:
                raise ValueError(f"Duplicate defect_id {label}.")
            seen.add(label)
            a1, a2, c1, c2, depth = (number(v, f, minimum=0) for f, v in zip(ILI_COLUMNS[1:], record[1:]))
            if a2 < a1 or c2 < c1:
                raise ValueError("End positions must not precede start positions.")
            if c2 > circumference:
                raise ValueError(f"Circumferential end exceeds the circumference ({circumference:.6g}).")
            if depth >= pipe["wall"]:
                raise ValueError("Depth must be less than the wall thickness.")
            defects.append((label, a1, a2, c1, c2, depth))
        except ValueError as error:
            raise ValueError(f"Row {index}: {error}") from None
    parent = list(range(len(defects)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    order = sorted(range(len(defects)), key=lambda i: defects[i][1])
    for position, i in enumerate(order):
        _, a1, a2, c1, c2, _ = defects[i]
        for j in order[position + 1:]:
            _, b1, b2, d1, d2, _ = defects[j]
            if b1 - a2 > limit:
                break
            direct = max(0.0, max(c1, d1) - min(c2, d2))
            around = max(0.0, min(c1, d1) + circumference - max(c2, d2))
            if min(direct, around) <= limit:
                parent[root(j)] = root(i)
    groups = {}
    for i in range(len(defects)):
        groups.setdefault(root(i), []).append(i)
    results, membership = [], {}
    for number_, members in enumerate(sorted(groups.values(), key=lambda m: min(defects[i][1] for i in m)), 1):
        start = min(defects[i][1] for i in members)
        end = max(defects[i][2] for i in members)
        depth = min(max(defects[i][5] for i in members) + depth_add * pipe["wall"], pipe["wall"] * 0.999999)
        length = max(end - start, 0.0) + length_add
        ratio = depth / pipe["wall"]
        allowable = b31g_allowable_length(ratio, pipe["diameter"], pipe["wall"])
        if allowable is None:
            level0 = "Outside method (>80% wall)"
        elif math.isinf(allowable):
            level0 = "No length limit (<=10% wall)"
        else:
            level0 = "Within" if length <= allowable else "Exceeds"
        if length <= 0:
            level1 = [None] * 12 + ["Zero-length group: enter a measured length"]
        else:
            level1 = b31g_level1(method, depth, length, pipe)
        names = ";".join(defects[i][0] for i in sorted(members, key=lambda k: defects[k][1]))
        for i in members:
            membership[defects[i][0]] = f"G{number_}"
        results.append([f"G{number_}", names, start, end, length, depth, ratio,
                        None if allowable is None or math.isinf(allowable) else allowable, level0,
                        level1[7], level1[8], level1[11], level1[12]])
    return defects, membership, results, pipe

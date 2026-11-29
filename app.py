"""WallScope's local Gradio interface."""

import csv
import math
import os
import tempfile
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"

import gradio as gr
from matplotlib import colormaps
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from engine import (B31G_METHODS, B31G_OUTPUTS, B31G_STATUS, B31G_UNITS, DIRECTIONS, ILI_COLUMNS, ILI_GROUP_OUTPUTS,
                    ILI_SAMPLE, TANK_COURSE_OUTPUTS, TANK_DESIGN_SAMPLE, TANK_DESIGN_SHEET, TANK_LOCATION_OUTPUTS,
                    TANK_EDITION_BASIS, TANK_METHOD, TANK_TEMPLATE_SHEET, WORKFLOWS, abaqus_shell_deck, b31g_flaw, b31g_level0_curve, b31g_level1_curve, grid_analysis, ili_batch,
                    number, review, tank_assessment, tank_design, tank_design_from_workbook, tank_governing_summary, tank_survey_equipment_id,
                    tank_workbook)


CSS = """
.scope-header {background: #142923; border-radius: 15px; padding: 18px 24px; color: #e5f1e8;}
.scope-header h1 {font-size: 32px; margin: 0 0 2px;}
.scope-header p {margin: 0; color: #bcd9cb;}
.gradio-container {max-width: 1520px !important; margin: 0 auto;}
"""
TEMP = tempfile.TemporaryDirectory(prefix="wallscope-", ignore_cleanup_errors=True)
PALETTE = "#186553"
SUMMARY = ["Course", "Min (mm)", "Position", "Mean (mm)", "Nominal (mm)", "Loss vs nominal (%)",
           "Workbook min (mm)", "Difference (mm)"]
HISTORY = ["Course", "Position", "Earlier year", "Latest year", "Earlier raw (mm)", "Latest (mm)",
           "Nominal (mm)", "Mean change rate (mm/yr, loss positive)", "Pair status"]
ZERO_OPTIONS = ["Leave zero interpretation unresolved", "Treat earlier zeros as missing", "Use earlier zeros as numeric readings"]
DESIGN_SOURCES = ["From workbook", "Entered below"]
DESIGN_HEADERS = ["Course", "Fill", "Head (m)", "S (MPa)", "E", "CA (mm)", "t calc (mm)", "t_min (mm)",
                  "2.5 mm minimum governs", "Workbook t_min (mm)", "Formula difference (mm)"]
LOCATION_HEADERS = ["Course", "Position", "Latest (mm)", "t_min (mm)", "Loss rate (mm/yr)", "RCA (mm)",
                    "Years to t_min", "Visual interval scenario (yr)", "UT interval scenario (yr)", "Basis"]
B31G_HEADERS = ["Method", "d/t", "L", "z", "Folias M", "Flow stress", "Failure stress", "Failure pressure",
                "Safe pressure", "Operating hoop stress", "Safe / operating", "ERF", "Criterion"]
GROUP_HEADERS = ["Group", "Members", "Axial start", "Axial end", "Length", "Max depth", "d/t", "Level 0 allowable L",
                 "Level 0", "Failure pressure", "Safe pressure", "ERF", "Level 1"]


def shown(rows, digits=6):
    """Round floats for on-screen tables; CSV exports keep full precision."""
    return [[round(v, digits) if isinstance(v, float) and math.isfinite(v) else v for v in row] for row in rows]


def input_text(file_path, pasted):
    if not file_path:
        return pasted or ""
    path = Path(file_path)
    if path.stat().st_size > 5_000_000:
        raise ValueError("CSV or TSV files must be at most 5 MB.")
    return path.read_text(encoding="utf-8-sig")


def csv_file(name, headers, rows):
    target = Path(tempfile.mkdtemp(dir=TEMP.name)) / f"{name}.csv"
    with target.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        for row in rows:
            writer.writerow("'" + cell if isinstance(cell, str) and
                            cell.lstrip().startswith(("=", "+", "-", "@")) else cell for cell in row)
    return str(target)


def heatmap(matrix, label, xlabels=None, ylabels=None, *, high_is_loss=False):
    fig = Figure(figsize=(8.5, 3.2), layout="constrained")
    ax = fig.subplots()
    palette = colormaps["RdYlGn_r" if high_is_loss else "RdYlGn"].with_extremes(bad="#d4dbd5")
    image = ax.imshow([[math.nan if v is None else v for v in row] for row in matrix],
                      interpolation="nearest", cmap=palette, aspect="auto", origin="upper")
    fig.colorbar(image, ax=ax, label=label)
    if xlabels:
        ax.set_xticks(range(len(xlabels)), xlabels, rotation=22, ha="right")
    else:
        ax.set_xlabel("Axial reading index (zero-based)")
    if ylabels:
        ax.set_yticks(range(len(ylabels)), ylabels)
    else:
        ax.set_ylabel("Circumferential reading index (zero-based)")
    return fig


def grid_run(path, pasted, unit, nominal, axial, circum, profile_direction, index, map_mode):
    try:
        grid, stats = grid_analysis(input_text(path, pasted), nominal)
        dx = number(axial, "Axial spacing", positive=True)
        dy = number(circum, "Circumferential spacing", positive=True)
        row_count, col_count = len(grid), len(grid[0])
        pos = number(index, "Profile index", positive=True)
        along = profile_direction == "Axial"
        bound = row_count if along else col_count
        if not pos.is_integer() or pos > bound:
            raise ValueError(f"Profile index must be a whole number between 1 and {bound}.")
        if not all(math.isfinite(value) for value in (dx * col_count, dy * row_count)):
            raise ValueError("Grid spacing is outside the supported range.")
        i = int(pos) - 1
        line = grid[i] if along else [row[i] for row in grid]
        figure = Figure(figsize=(8.5, 2.8), layout="constrained")
        axis = figure.subplots()
        axis.plot([n * (dx if along else dy) for n in range(len(line))],
                  [math.nan if v is None else v for v in line],
                  marker="." if len(line) <= 100 else None, color=PALETTE)
        axis.set(xlabel=f"{profile_direction} distance ({unit})", ylabel=f"Thickness ({unit})")
        loss = None if nominal is None else lambda value: 100 * (1 - value / nominal)
        if map_mode == "Loss vs nominal" and loss is None:
            raise ValueError("Enter a nominal thickness to view the loss map.")
        if loss is not None and not math.isfinite(loss(stats["maximum"])):
            raise ValueError("Computed thickness loss is outside the supported range.")
        map_values = grid
        map_label = f"Thickness ({unit})"
        show_loss = map_mode == "Loss vs nominal"
        if show_loss:
            map_values = [[None if value is None else loss(value) for value in row] for row in grid]
            map_label = "Loss vs nominal (%)"
        map_figure = heatmap(map_values, map_label, high_is_loss=show_loss)
        rows = ([r+1, c+1, c*dx, r*dy, value, nominal, None if value is None or loss is None else loss(value)]
                for r, row in enumerate(grid) for c, value in enumerate(row))
        export = csv_file("thickness-grid", ["row", "column", f"axial_{unit}", f"circumferential_{unit}",
            f"thickness_{unit}", f"nominal_{unit}", "loss_percent"], rows)
        report = (f'**Minimum {stats["minimum"]:.6g} {unit}** · Row {stats["row"]}, column {stats["column"]}  \n'
                  f'Mean {stats["mean"]:.6g} {unit} · Maximum {stats["maximum"]:.6g} {unit}  \n'
                  f'{stats["measured"]:,} of {stats["cells"]:,} cells measured')
        if stats["loss_percent"] is not None:
            report += f' · Max loss vs nominal {stats["loss_percent"]:.4g}%'
        return report, map_figure, figure, export
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def tank_run(path, zeros, design_source, equipment_id, diameter, gravity, level, courses, survey_override,
             basis_confirmed=False, confirmation=""):
    try:
        history, matrix, summary = tank_workbook(path, zeros)
        if design_source in (DESIGN_SOURCES[0], f"From workbook ({TANK_DESIGN_SHEET} sheet)"):
            design = tank_design_from_workbook(path, level)
            if design is None:
                raise ValueError("No supported design sheet was found. Choose 'Entered below' to supply a design record.")
        else:
            design = tank_design(equipment_id, diameter, gravity, level, courses)
        survey_id = tank_survey_equipment_id(path)
        id_source = "workbook"
        if not survey_id and (survey_override or "").strip():
            survey_id, id_source = " ".join(survey_override.split()), "entered"
        course_rows, locations, gate = tank_assessment(history, design, survey_id, confirmation)
        paired = sum(row[-1] == "Paired" for row in history)
        pending = sum(row[-1] == "Earlier zero requires review" for row in history)
        status = f"**{history[0][2]} → {history[0][3]}** · {paired} paired locations"
        if pending:
            status += f" · {pending} earlier zeros require review"
        design_basis = design.get("source", TANK_DESIGN_SHEET if design_source.startswith("From workbook") else "Entered design")
        level_basis = "Assumed: sum of course heights" if design["liquid_level_assumed"] else (
            "Entered level" if design_basis in ("Entered design", TANK_TEMPLATE_SHEET) else "Design record")
        status += (f"  \n**{gate}** Survey ID from {id_source}: '{survey_id or '-'}'."
                   f"  \nMaximum liquid level {design['liquid_level_mm']:,.0f} mm ({level_basis.lower()}). "
                   f"Method: {TANK_METHOD}. Edition basis: {TANK_EDITION_BASIS}.")
        for warning in design.get("warnings", ()):
            status += f"  \n⚠ {warning}"
        reference = design.get("reference_t_min", {})
        differences = [(reference.get(row[0]), None if row[0] not in reference else row[11] - reference[row[0]])
                       for row in course_rows]
        warnings = " | ".join(design.get("warnings", ()))
        design_export = [[design["equipment_id"], TANK_METHOD, TANK_EDITION_BASIS, design["diameter_m"],
                          design["specific_gravity"], design["liquid_level_mm"], level_basis, *row, design_basis, saved,
                          workbook, difference, warnings]
                         for row, saved, (workbook, difference)
                         in zip(course_rows, design.get("saved_limits", (None,) * len(course_rows)), differences, strict=True)]
        design_file = csv_file("tank-design-thickness", ["equipment_id", "method", "edition_basis", "diameter_m",
                               "specific_gravity", "max_liquid_level_mm", "liquid_level_basis", *TANK_COURSE_OUTPUTS,
                               "design_source", "saved_workbook_with_allowance_mm", "workbook_t_min_mm",
                               "formula_difference_mm", "design_warnings"], design_export)
        location_file = None
        if locations is not None:
            location_file = csv_file("tank-location-assessment",
                                     ["equipment_id", "survey_equipment_id", "equipment_gate", "method", "edition_basis",
                                      "earlier_year", "latest_year", *TANK_LOCATION_OUTPUTS],
                                     [[design["equipment_id"], survey_id, gate, TANK_METHOD, TANK_EDITION_BASIS,
                                       history[0][2], history[0][3], *row] for row in locations])
        design_view = [[r[0], r[4], r[3], r[7], r[9], r[10], r[11], r[12], "Yes" if r[13] else "No", *d]
                       for r, d in zip(course_rows, differences)]
        governing = tank_governing_summary(history, locations, gate, basis_confirmed)
        governing.update(method=TANK_METHOD, edition_basis=TANK_EDITION_BASIS, design_warnings=warnings or None,
                         survey_equipment_id=survey_id, design_equipment_id=design["equipment_id"],
                         design_source=design_basis, max_liquid_level_mm=design["liquid_level_mm"],
                         liquid_level_basis=level_basis, earlier_zero_policy=zeros,
                         interval_basis="Years between inspections of the same type. Survey year dates the thickness readings.",
                         scope="Whole-course product loading. Hydrotest, settlement, wind, seismic and local thinning require separate review.")
        governing_rows = list(governing.items())
        return (status, heatmap(matrix, "Latest thickness (mm)", DIRECTIONS, ["Course 1", "Course 2", "Course 3"]),
                shown(summary), shown(history), shown(design_view), None if locations is None else shown(locations),
                csv_file("tank-course-summary", SUMMARY, summary), csv_file("tank-survey-history", HISTORY, history),
                design_file, location_file, shown(governing_rows),
                csv_file("tank-governing-assessment", ["field", "value"], governing_rows))
    except (ValueError, OSError, BadZipFile, ParseError, KeyError, IndexError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def b31g_figure(result, max_length=None):
    pipe = result["pipe"]
    unit = B31G_UNITS[pipe["units"]][0]
    level0 = [(length, ratio) for length, ratio in b31g_level0_curve(pipe["diameter"], pipe["wall"]) if math.isfinite(length)]
    longest = max_length or max(result["length"] * 2.5, max(length for length, _ in level0) * 1.2)
    figure = Figure(figsize=(8.5, 3.4), layout="constrained")
    axis = figure.subplots()
    axis.plot([l for l, _ in level0 if l <= longest], [r for l, r in level0 if l <= longest], color="#8a8f8b",
              linestyle="--", label="Original-method allowable length (Level 0 basis)")
    for method, color in zip(B31G_METHODS, (PALETTE, "#b0573b")):
        curve = b31g_level1_curve(method, pipe, longest)
        if curve:
            axis.plot([l for l, _ in curve], [r for _, r in curve], color=color, label=f"{method}: safe pressure = P_o")
    return figure, axis, unit


def b31g_run(units, diameter, wall, depth, length, smys, smts, flow, pressure, safety, depth_unc, length_unc):
    try:
        result = b31g_flaw(diameter, wall, depth, length, smys, smts, flow, pressure, safety, units, depth_unc, length_unc)
        figure, axis, unit = b31g_figure(result)
        axis.scatter([result["length"]], [result["d_over_t"]], color="#142923", zorder=5, label="Assessed flaw")
        axis.set(xlabel=f"Longitudinal extent L ({unit})", ylabel="Depth / wall (d/t)", ylim=(0, 0.85))
        axis.legend(fontsize=8, loc="upper right")
        allowable = result["level0_allowable"]
        allowable_text = "not applicable" if allowable is None else ("no limit" if math.isinf(allowable)
                                                                     else f"{allowable:.4g} {unit}")
        lines = [f"**Assessed flaw** d/t {result['d_over_t']:.4g} · L {result['length']:.4g} {unit}",
                 f"**Level 0 basis:** allowable L {allowable_text} · {result['level0']}"]
        pressure_unit = B31G_UNITS[units][1]
        for row in result["level1"]:
            if row[7] is None:
                lines.append(f"**{row[0]}:** {row[12]}")
            else:
                lines.append(f"**{row[0]}:** P_F {row[7]:.5g} {pressure_unit} · safe {row[8]:.5g} {pressure_unit} · "
                             f"ERF {row[11]:.4g} · {row[12]}")
        lines.append(f"*{B31G_STATUS}.*")
        export = csv_file("b31g-single-flaw", ["units", "level0_allowable_length", "level0_result", *B31G_OUTPUTS],
                          [[units, None if allowable is None or math.isinf(allowable) else allowable, result["level0"], *row]
                           for row in result["level1"]])
        return "  \n".join(lines), shown(result["level1"]), figure, export
    except (ValueError, ZeroDivisionError) as error:
        raise gr.Error(str(error)) from None


def b31g_grid_run(path, pasted, spacing, r1, r2, c1, c2, units, diameter, wall, smys, smts, flow,
                  pressure, safety, depth_unc, length_unc):
    from engine import b31g_grid_profile

    try:
        depth, length, profile = b31g_grid_profile(input_text(path, pasted), wall, spacing, r1, r2, c1, c2)
        status, table, figure, export = b31g_run(units, diameter, wall, depth, length, smys, smts, flow,
                                                 pressure, safety, depth_unc, length_unc)
        trace = csv_file("b31g-grid-profile",
                         ["units", "first_row", "last_row", "first_column", "last_column", "axial_spacing",
                          "nominal_wall", "measured_max_depth", "bounding_length", "column", "axial_position",
                          "minimum_thickness_row", "minimum_thickness", "depth"],
                         [[units, int(r1), int(r2), int(c1), int(c2), spacing, wall, depth, length, *row] for row in profile])
        return status, table, figure, export, trace
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def b31g_table_run(path, pasted, source, units, wall, depth, length):
    from engine import b31g_printed_lookup

    try:
        result = b31g_printed_lookup(input_text(path, pasted), source, wall, depth, length)
        result["units"] = units
        rows = list(result.items())
        return result["status"], shown(rows), csv_file("b31g-printed-level0", ["field", "value"], rows)
    except (OSError, ValueError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def ili_run(path, pasted, units, diameter, wall, smys, smts, flow, pressure, safety, method, interaction,
            depth_unc, length_unc):
    try:
        defects, membership, groups, pipe = ili_batch(input_text(path, pasted), diameter, wall, smys, smts, flow,
                                                      pressure, safety, units, method, interaction, depth_unc, length_unc)
        unit = B31G_UNITS[units][0]
        layout = Figure(figsize=(8.5, 3.2), layout="constrained")
        axis = layout.subplots()
        colours = colormaps["tab10"]
        index = {group[0]: i for i, group in enumerate(groups)}
        for label, a1, a2, c1, c2, _ in defects:
            axis.add_patch(Rectangle((a1, c1), max(a2 - a1, 1e-9), max(c2 - c1, 1e-9), alpha=.6,
                                     color=colours(index[membership[label]] % 10)))
        axis.set(xlim=(min(d[1] for d in defects) - 1, max(d[2] for d in defects) + 1),
                 ylim=(0, math.pi * pipe["diameter"]), xlabel=f"Axial position ({unit})",
                 ylabel=f"Circumferential position ({unit})", title="Anomalies coloured by interaction group")
        ffp, axis2, _ = b31g_figure(dict(pipe=pipe, length=max((g[4] for g in groups), default=1) or 1))
        axis2.scatter([g[4] for g in groups], [g[6] for g in groups], color="#142923", s=14, zorder=5, label="Groups")
        axis2.set(xlabel=f"Group length L ({unit})", ylabel="Depth / wall (d/t)", ylim=(0, 1))
        axis2.legend(fontsize=8, loc="upper right")
        failing = sum(g[12] == "Does not meet method criterion" for g in groups)
        status = (f"**{len(defects):,} anomalies → {len(groups):,} groups** at {interaction:g}t interaction · "
                  f"{failing} groups do not meet the {method} criterion  \n*{B31G_STATUS}.*")
        return (status, shown(groups[:250]), layout, ffp, csv_file("b31g-ili-groups", ILI_GROUP_OUTPUTS, groups),
                csv_file("b31g-ili-anomalies", [*ILI_COLUMNS, "group"], [[*d, membership[d[0]]] for d in defects]))
    except (ValueError, OSError, csv.Error, ZeroDivisionError) as error:
        raise gr.Error(str(error)) from None


def part5_run(confirmed, level, *parameters):
    from engine import part5_local_thin_area

    if not confirmed:
        raise gr.Error("Confirm the component and load case meet the stated scope.")
    try:
        result = part5_local_thin_area(int(level[-1]), *parameters)
        window = result.pop("window")
        readings = result.pop("readings")
        metrics = [[key, value] for key, value in result.items()]
        if window:
            metrics.extend([["governing_" + key, value] for key, value in window.items()])
        for index, (position, thickness) in enumerate(readings, 1):
            metrics.extend([[f"station_{index}_position", position], [f"station_{index}_thickness", thickness]])
        return result["status"], shown(metrics), csv_file("api579-part5", ["field", "value"], metrics)
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def build_part5_tab():
    from engine import PART5_ACTION_COLUMNS, PART5_LOAD_COLUMNS, PART5_LOAD_RESULTS, PART5_PRESSURE_RESULTS, PART5_SECTION_FIELDS

    with gr.Tab("Local metal loss · API 579", id="api579-part5"):
        gr.Markdown("### Part 5 · Cylindrical shells\n\n"
                    "Assess one smooth local thin area under internal pressure. Use a verified base MAWP and "
                    "inside diameter for the future-corroded shell. For a wider flaw in a thin ASME VIII-1 vessel, "
                    "enter the allowable stress to check the longitudinal thickness requirement.")
        confirmed = gr.Checkbox(label="I verified Part 5 applicability and accounted for applicable loads in the input basis.")
        with gr.Row():
            with gr.Column():
                with gr.Row():
                    level = gr.Radio(["Level 1", "Level 2"], value="Level 1", label="Assessment level")
                    units = gr.Dropdown(list(B31G_UNITS), value="SI (mm, MPa)", label="Units")
                with gr.Row():
                    diameter = gr.Number(value=None, label="Future-corroded inside diameter")
                    reference = gr.Number(value=None, label="Reference thickness away from flaw (before future allowance)")
                with gr.Row():
                    fca = gr.Number(value=0, label="Future allowance away from flaw")
                    local_fca = gr.Number(value=0, label="Future allowance in flaw")
                with gr.Row():
                    width = gr.Number(value=None, label="Circumferential flaw extent")
                    discontinuity = gr.Number(value=None, label="Distance to nearest major discontinuity")
                with gr.Row():
                    el = gr.Number(value=None, label="Longitudinal joint efficiency")
                    ec = gr.Number(value=None, label="Circumferential joint efficiency")
                with gr.Row():
                    mawp = gr.Number(value=None, label="Base MAWP in future-corroded condition")
                    pressure = gr.Number(value=None, label="Required pressure")
                    allowable = gr.Number(value=.9, label="Allowable RSF")
                with gr.Row():
                    minimum = gr.Number(value=None, label="Minimum measured thickness (Level 1)")
                    length = gr.Number(value=None, label="Longitudinal flaw extent (Level 1)")
                profile = gr.Textbox(lines=5, label="Longitudinal critical thickness profile (Level 2)",
                                     placeholder="position,thickness\n0,12\n10,8\n20,12",
                                     info="Use uniformly spaced stations that bound the thin area.")
                with gr.Accordion("Wide-flaw check · Thin ASME VIII-1 vessel", open=False):
                    vessel_allowable = gr.Number(label="Verified allowable stress at assessment temperature")
                run = gr.Button("Calculate Part 5", variant="primary")
            with gr.Column():
                status = gr.Textbox(label="Assessment status", interactive=False)
                results = gr.Dataframe(headers=["Field", "Value"], label="Calculation details", interactive=False)
                report = gr.File(label="Download assessment CSV", interactive=False)
        run.click(part5_run, [confirmed, level, units, diameter, reference, fca, local_fca, width,
                              discontinuity, el, ec, mawp, pressure, allowable, minimum, length, profile,
                              vessel_allowable],
                  [status, results, report])
        with gr.Accordion("Level 2 combined stress checks", open=False):
            load_ok = gr.Checkbox(label="I verified the Point A and B stresses at the controlling pressure and included the applicable load combinations.")
            loads = gr.Textbox(lines=4, label="Calculated load case stresses CSV or TSV",
                               placeholder=",".join(PART5_LOAD_COLUMNS))
            allowable_stress = gr.Number(label="Material allowable stress")
            check_loads = gr.Button("Check combined stress cases")
            load_results = gr.Dataframe(headers=list(PART5_LOAD_RESULTS), interactive=False)
            load_file = gr.File(label="Download combined stress checks CSV", interactive=False)
            check_loads.click(part5_load_run, [load_ok, loads, allowable_stress, allowable], [load_results, load_file])
        with gr.Accordion("Level 2 pressure limit from section loads", open=False):
            actions_ok = gr.Checkbox(label="I verified the flaw section, pressure cap, and fixed section actions for all applicable load combinations.")
            section_inputs = gr.Textbox(lines=8, label="Verified section properties CSV or TSV",
                                        placeholder="field,value\n" + "\n".join(f"{field}," for field in PART5_SECTION_FIELDS))
            actions = gr.Textbox(lines=4, label="Section loads CSV or TSV", placeholder=",".join(PART5_ACTION_COLUMNS))
            cap = gr.Number(label="Pressure cap from the applicable Part 5 pressure check")
            material = gr.Number(label="Material allowable stress")
            solve_loads = gr.Button("Solve pressure range")
            pressure_status = gr.Textbox(label="Pressure result", interactive=False)
            pressure_results = gr.Dataframe(headers=list(PART5_PRESSURE_RESULTS), interactive=False)
            pressure_file = gr.File(label="Download load pressure results CSV", interactive=False)
            solve_loads.click(part5_pressure_run, [actions_ok, section_inputs, actions, cap, material, allowable],
                              [pressure_status, pressure_results, pressure_file])


def part5_load_run(confirmed, text, material_allowable, allowable):
    from engine import PART5_LOAD_RESULTS, part5_combined_stress_check

    if not confirmed:
        raise gr.Error("Confirm the Point A and B stresses at the controlling pressure and the load combinations.")
    try:
        rows = part5_combined_stress_check(text, material_allowable, allowable)
        return shown(rows), csv_file("api579-part5-combined-stress", PART5_LOAD_RESULTS, rows)
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def part5_pressure_run(confirmed, properties, loads, cap, material, allowable):
    from engine import PART5_PRESSURE_RESULTS, csv_rows, part5_pressure_from_loads

    if not confirmed:
        raise gr.Error("Verify the section properties, pressure cap, and load combinations first.")
    try:
        fields = csv_rows(properties)
        if (not fields or tuple(cell.strip().lower() for cell in fields[0]) != ("field", "value")
                or any(len(row) != 2 for row in fields[1:])):
            raise ValueError("Use the section header field,value with one property per row.")
        values = {name.strip().lower(): value for name, value in fields[1:]}
        if len(values) != len(fields) - 1:
            raise ValueError("Supply each section property once.")
        result, rows = part5_pressure_from_loads(values, loads, cap, material, allowable)
        limit = result["pressure_limit"]
        status = (f"Feasible pressure range {result['minimum_pressure']:.8g} to {limit:.8g}."
                  if limit is not None else "No positive pressure satisfies all entered load cases. Rows are evaluated at the entered pressure cap.")
        report = csv_file("api579-part5-section-loads", [*PART5_PRESSURE_RESULTS, *result],
                          [[*row, *result.values()] for row in rows])
        return status, shown(rows), report
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def part6_run(confirmed, level, *parameters):
    from engine import PART6_COUPLE_RESULTS, part6_widespread

    if not confirmed:
        raise gr.Error("Confirm the pitting pattern, applicability, and inspection basis.")
    try:
        result, couples = part6_widespread(int(level[-1]), *parameters)
        details = list(result.items())
        couple_file = csv_file("api579-part6-couples", PART6_COUPLE_RESULTS, couples) if couples else None
        return (result["status"], shown(details), shown(couples),
                csv_file("api579-part6-summary", ["field", "value"], details), couple_file)
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def part6_pair_run(pits):
    from engine import part6_pair_nearest

    try:
        return part6_pair_nearest(pits)
    except (ValueError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def part6_load_run(confirmed, text, material_allowable, allowable):
    from engine import PART6_LOAD_RESULTS, part6_longitudinal_check

    if not confirmed:
        raise gr.Error("Verify the stress inputs and applicable load combinations first.")
    try:
        rows = part6_longitudinal_check(text, material_allowable, allowable)
        return shown(rows), csv_file("api579-part6-longitudinal", PART6_LOAD_RESULTS, rows)
    except (ValueError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def part6_derived_load_run(confirmed, text, diameter, reference, fca, rsf, face, check_pressure, efficiency, material, allowable):
    from engine import PART6_DERIVED_RESULTS, part6_stresses_from_loads

    if not confirmed:
        raise gr.Error("Verify the widespread pitting basis and controlling pressure for the load cases first.")
    try:
        tc = number(reference, "Reference wall", positive=True) - number(fca, "Future corrosion allowance", minimum=0)
        rows = part6_stresses_from_loads(text, diameter, tc, rsf, face, check_pressure, efficiency, material, allowable)
        report = csv_file("api579-part6-section-loads", [*PART6_DERIVED_RESULTS, "pressure", "future_wall", "pit_rsf", "surface"],
                          [[*row, check_pressure, tc, rsf, face] for row in rows])
        return shown(rows), report
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def part6_derive_layers_run(confirmed, couples, mapped, tc, hoop, axial):
    from engine import PART6_OVERLAP_RESULTS, part6_detect_overlap, part6_layers_from_couples

    try:
        overlaps = part6_detect_overlap(mapped, tc) if (mapped or "").strip() else []
        if overlaps:
            report = csv_file("api579-part6-opposing-pit-overlap", PART6_OVERLAP_RESULTS, overlaps)
            return "", f"{len(overlaps)} opposing footprint intersection(s). Use a separate Level 3 assessment.", report
        if not confirmed:
            raise ValueError("Verify that the couples have been screened and that the mapped inspection excludes overlap.")
        derived = part6_layers_from_couples(couples, tc, hoop, axial)
        return derived, "Derived layers are ready to review and calculate.", None
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def part6_pit_mesh_run(path, pasted, diameter, tc, through_wall):
    from engine import part6_abaqus_pit_mesh

    try:
        deck, mesh = part6_abaqus_pit_mesh(input_text(path, pasted), diameter, tc, through_wall)
        target = Path(tempfile.mkdtemp(dir=TEMP.name)) / "wallscope-two-surface-pits.inp"
        target.write_text(deck, encoding="ascii")
        return (f"{mesh['nodes']:,} nodes, {mesh['elements']:,} brick elements, "
                f"{mesh['overlap_stations']:,} stations with loss on both faces. "
                f"Minimum measured ligament {mesh['min_ligament']:.6g} in the entered length units.", str(target))
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def part6_layers_run(confirmed, text, tc, base_mawp, required_pressure, allowable):
    from engine import PART6_LAYER_RESULTS, part6_layered_rsf

    if not confirmed:
        raise gr.Error("Verify the layer assignments, screening and absence of overlap first.")
    try:
        rsf, rows = part6_layered_rsf(text, tc)
        base_mawp = number(base_mawp, "Verified base MAWP", positive=True)
        required_pressure = number(required_pressure, "Required pressure", positive=True)
        allowable = number(allowable, "Allowable RSF", positive=True)
        if allowable > 1:
            raise ValueError("Allowable RSF must be at most 1.")
        limit = base_mawp * min(1, rsf / allowable)
        outcome = "Meets required pressure" if limit >= required_pressure else "Below required pressure"
        report = csv_file("api579-part6-layered-rsf",
                          [*PART6_LAYER_RESULTS, "future_wall", "mean_rsf", "base_mawp", "allowable_rsf",
                           "required_pressure", "circumferential_pressure_limit", "status"],
                          [[*row, tc, rsf, base_mawp, allowable, required_pressure, limit, outcome] for row in rows])
        return f"{outcome} in circumferential check. Mean layered RSF {rsf:.6g}. Pressure limit {limit:.6g}.", shown(rows), report
    except (ValueError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def build_part6_tab():
    from engine import (PART6_ACTION_COLUMNS, PART6_COUPLE_COLUMNS, PART6_COUPLE_RESULTS, PART6_DERIVED_RESULTS,
                        PART6_LAYER_COLUMNS, PART6_LAYER_RESULTS, PART6_LOAD_COLUMNS, PART6_LOAD_RESULTS,
                        PART6_MAPPED_PIT_COLUMNS, PART6_MESH_COLUMNS, PART6_PIT_COLUMNS, PART6_TWO_SURFACE_COLUMNS)

    with gr.Tab("Pitting · API 579", id="api579-part6"):
        gr.Markdown("Widespread pitting and equivalent local thin areas on internally pressurized cylindrical vessels or piping. "
                    "Enter the verified base MAWP and future-corroded inside diameter. Level 2 reports the "
                    "circumferential pressure check. Verify longitudinal capacity separately.")
        confirmed = gr.Checkbox(label="I verified Part 6 applicability and the inspection basis for this assessment.")
        with gr.Row():
            with gr.Column():
                with gr.Row():
                    level = gr.Radio(["Level 1", "Level 2"], value="Level 1", label="Assessment level")
                    units = gr.Dropdown(list(B31G_UNITS), value="SI (mm, MPa)", label="Units")
                    component = gr.Radio(["Vessel", "Piping"], value="Vessel", label="Component")
                with gr.Row():
                    diameter = gr.Number(label="Future-corroded inside diameter")
                    reference = gr.Number(label="Reference wall before future allowance")
                    fca = gr.Number(value=0, label="Future corrosion allowance")
                side = gr.Radio(["Same side", "Opposite sides"], value="Same side", label="Pitting and future general corrosion")
                with gr.Row():
                    mawp = gr.Number(label="Verified base MAWP")
                    pressure = gr.Number(label="Required pressure")
                    allowable = gr.Number(value=.9, label="Allowable RSF")
                with gr.Accordion("Level 1 · Pit measurements and chart", open=True):
                    with gr.Row():
                        depth = gr.Number(label="Maximum pit depth")
                        width = gr.Number(label="Maximum pit diameter")
                    chart_reference = gr.Textbox(label="Selected chart reference")
                    chart = gr.Textbox(lines=4, label="Bracketing chart points CSV or TSV", placeholder="rwt,rsf")
                with gr.Accordion("Level 2 · Measured pit couples", open=False):
                    with gr.Row():
                        hoop = gr.Number(label="Hoop membrane stress")
                        axial = gr.Number(label="Longitudinal membrane stress")
                    couples = gr.Textbox(lines=5, label="Pit couples CSV or TSV",
                                         value=",".join(PART6_COUPLE_COLUMNS) + "\n",
                                         info="Spacing is center-to-center. Angles are measured from the longitudinal stress direction.")
                    with gr.Accordion("Suggest pairs from measured coordinates", open=False):
                        pits = gr.Textbox(lines=4, label="Representative pit coordinates on an unwrapped patch",
                                          placeholder=",".join(PART6_PIT_COLUMNS))
                        pair = gr.Button("Suggest nearest-center pairs")
                        gr.Markdown("Review the suggested pairs and their representativeness before calculating the assessment.")
                    pair.click(part6_pair_run, pits, couples)
                    with gr.Accordion("Localized pitting · Equivalent thin area", open=False):
                        local_length = gr.Number(label="Physical axial extent")
                        local_width = gr.Number(label="Physical circumferential extent")
                        distance = gr.Number(label="Distance to major discontinuity")
                        el = gr.Number(value=1, label="Longitudinal joint efficiency")
                        ec = gr.Number(value=1, label="Circumferential joint efficiency")
                        local_allowable = gr.Number(label="Verified allowable stress for eligible wide flaws")
                        local_pipe_y = gr.Number(label="Verified B31.3 Y coefficient for eligible wide flaws in straight pipe")
                run = gr.Button("Calculate Part 6", variant="primary")
            with gr.Column():
                status = gr.Textbox(label="Assessment status", interactive=False)
                results = gr.Dataframe(headers=["Field", "Value"], label="Calculation details", interactive=False)
                pair_results = gr.Dataframe(headers=list(PART6_COUPLE_RESULTS), label="Level 2 pit couples", interactive=False)
                report = gr.File(label="Download summary CSV", interactive=False)
                pair_file = gr.File(label="Download pit couples CSV", interactive=False)
        run.click(part6_run, [confirmed, level, units, component, diameter, reference, fca, side, mawp, pressure,
                              allowable, depth, width, chart_reference, chart, hoop, axial, couples,
                              local_length, local_width, distance, el, ec, local_allowable, local_pipe_y],
                  [status, results, pair_results, report, pair_file])
        with gr.Accordion("Level 2 longitudinal stress checks", open=False):
            load_ok = gr.Checkbox(label="I verified the equivalent-section stresses at the controlling pressure and included the applicable load combinations.")
            loads = gr.Textbox(lines=4, label="Calculated load case stresses CSV or TSV",
                               placeholder=",".join(PART6_LOAD_COLUMNS))
            allowable_stress = gr.Number(label="Material allowable stress")
            check_loads = gr.Button("Check longitudinal stress cases")
            load_results = gr.Dataframe(headers=list(PART6_LOAD_RESULTS), interactive=False)
            load_file = gr.File(label="Download longitudinal checks CSV", interactive=False)
            check_loads.click(part6_load_run, [load_ok, loads, allowable_stress, allowable], [load_results, load_file])
        with gr.Accordion("Level 2 longitudinal stress from section loads", open=False):
            derived_ok = gr.Checkbox(label="I verified the widespread pitting basis, controlling pressure, and applicable section loads.")
            actions = gr.Textbox(lines=4, label="Section loads CSV or TSV", placeholder=",".join(PART6_ACTION_COLUMNS))
            with gr.Row():
                pit_rsf = gr.Number(label="RSF from the circumferential pitting check")
                face = gr.Dropdown(["Inside", "Outside"], label="Pitted surface")
                check_pressure = gr.Number(label="Lesser of design pressure and reduced MAWP")
                joint = gr.Number(value=1, label="Circumferential joint efficiency")
                derived_allowable_stress = gr.Number(label="Material allowable stress")
            derived_loads = gr.Button("Calculate longitudinal stresses")
            derived_results = gr.Dataframe(headers=list(PART6_DERIVED_RESULTS), interactive=False)
            derived_file = gr.File(label="Download calculated longitudinal stresses CSV", interactive=False)
            derived_loads.click(part6_derived_load_run,
                                [derived_ok, actions, diameter, reference, fca, pit_rsf, face, check_pressure,
                                 joint, derived_allowable_stress, allowable], [derived_results, derived_file])
        with gr.Accordion("Level 3 two-surface pitting · Layered RSF", open=False):
            layer_ok = gr.Checkbox(label="I verified that pits on opposite surfaces do not overlap and checked the assigned layers and ligament efficiencies.")
            layer_tc = gr.Number(label="Future-corroded wall thickness")
            layer_data = gr.Textbox(lines=4, label="Verified affected layers CSV or TSV",
                                    placeholder=",".join(PART6_LAYER_COLUMNS))
            with gr.Accordion("Derive layers and screen for overlap", open=False):
                derive_ok = gr.Checkbox(label="I verified the pit-couple screening and checked that opposite-face pits do not overlap.")
                surface_couples = gr.Textbox(lines=4, label="Screened couples by surface CSV or TSV",
                                             placeholder=",".join(PART6_TWO_SURFACE_COLUMNS))
                mapped = gr.Textbox(lines=4, label="Registered pit footprints for overlap screening CSV or TSV",
                                    placeholder=",".join(PART6_MAPPED_PIT_COLUMNS),
                                    info="Optional. Use one common unwrapped reference patch and bounding projected diameters.")
                with gr.Row():
                    layer_hoop = gr.Number(label="Hoop membrane stress for layering")
                    layer_axial = gr.Number(label="Longitudinal membrane stress for layering")
                derive_layers = gr.Button("Screen footprints and derive layers")
                derivation_status = gr.Textbox(label="Layer derivation status", interactive=False)
                overlap_file = gr.File(label="Download opposing pit intersections CSV", interactive=False)
                derive_layers.click(part6_derive_layers_run,
                                    [derive_ok, surface_couples, mapped, layer_tc, layer_hoop, layer_axial],
                                    [layer_data, derivation_status, overlap_file])
            evaluate_layers = gr.Button("Calculate layered RSF")
            layer_status = gr.Textbox(label="Layered result", interactive=False)
            layer_results = gr.Dataframe(headers=list(PART6_LAYER_RESULTS), interactive=False)
            layer_file = gr.File(label="Download layered results CSV", interactive=False)
            evaluate_layers.click(part6_layers_run, [layer_ok, layer_data, layer_tc, mawp, pressure, allowable],
                                  [layer_status, layer_results, layer_file])
        with gr.Accordion("Level 3 Abaqus mesh from two-surface depth measurements", open=False):
            gr.Markdown("Use a full-circumference grid referenced to both future-corroded surfaces. The mesh can include opposing pits. "
                        "Assign material, boundaries, loads and a solution step in Abaqus before assessment.")
            mesh_csv = gr.File(label="Registered depth grid", file_types=[".csv", ".tsv"], type="filepath")
            mesh_text = gr.Textbox(lines=4, label="Or paste the registered depth grid", placeholder=",".join(PART6_MESH_COLUMNS))
            with gr.Row():
                mesh_tc = gr.Number(label="Future-corroded wall thickness")
                through_wall = gr.Number(label="Through-wall subdivisions", value=3, precision=0)
            mesh_run = gr.Button("Export Abaqus solid mesh")
            mesh_status = gr.Textbox(label="Mesh summary", interactive=False)
            mesh_file = gr.File(label="Download Abaqus mesh", interactive=False)
            mesh_run.click(part6_pit_mesh_run, [mesh_csv, mesh_text, diameter, mesh_tc, through_wall], [mesh_status, mesh_file])


def abaqus_shell_run(path, pasted, height, thickness, modulus, poisson, pressure, axial, sector):
    try:
        deck, nodes, elements = abaqus_shell_deck(input_text(path, pasted), height, thickness,
                                                  modulus, poisson, pressure, axial, sector)
        target = Path(tempfile.mkdtemp(dir=TEMP.name)) / "wallscope-shell.inp"
        target.write_text(deck, encoding="ascii")
        return f"**{nodes:,} nodes · {elements:,} S4R shell elements**", str(target)
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def workflow_handler(key):
    spec = WORKFLOWS[key]

    def run(path, pasted):
        try:
            rows, status = review(key, input_text(path, pasted))
            figure = Figure(figsize=(8.5, 3.1), layout="constrained")
            axis = figure.subplots()
            if key == "fracture":
                axis.scatter([row[6] for row in rows], [row[5] for row in rows], color=PALETTE)
                axis.set(xlabel="Reference stress / yield strength", ylabel="Applied K / material toughness")
            elif key in {"pitting", "hic"}:
                axis.scatter([row[1] for row in rows], [row[2] for row in rows], color=PALETTE)
                axis.set(xlabel="X (mm)", ylabel="Y (mm)")
            else:
                x = [row[0] for row in rows] if key == "roundness" else range(1, len(rows) + 1)
                axis.scatter(x, [row[spec.chart_column] for row in rows], color=PALETTE, s=15)
                axis.set(xlabel="Angle (degrees)" if key == "roundness" else "Record",
                         ylabel=spec.outputs[spec.chart_column].replace("_", " "))
            return status, rows[:250], figure, csv_file(key, spec.outputs, rows)
        except (ValueError, OSError, csv.Error) as error:
            raise gr.Error(str(error)) from None
    return run


def build():
    with gr.Blocks(title="WallScope | Local integrity workbench", theme=gr.themes.Soft(primary_hue="teal"),
                   css=CSS, analytics_enabled=False, delete_cache=(3600, 3600)) as app:
        gr.HTML('<div class="scope-header"><h1>WallScope</h1><p>Local inspection and engineering workbench</p></div>')
        with gr.Tabs():
            with gr.Tab("Thickness & corrosion", id="grid"):
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### Thickness grid")
                        file = gr.File(label="Open CSV or TSV", file_types=[".csv", ".tsv"], type="filepath")
                        grid = gr.Textbox(label="Headerless grid", lines=6, value="12,11.8,11.7,12\n11.9,10,8.5,11.5\n12,,9.7,11.8")
                        with gr.Accordion("Units and profile", open=True):
                            unit = gr.Dropdown(["mm", "in"], value="mm", label="Input units")
                            nominal = gr.Number(value=12, label="Nominal thickness (optional)")
                            with gr.Row():
                                dx = gr.Number(value=25, label="Axial spacing")
                                dy = gr.Number(value=25, label="Circumferential spacing")
                            mode = gr.Radio(["Thickness", "Loss vs nominal"], value="Thickness", label="Map")
                            direction = gr.Radio(["Axial", "Circumferential"], value="Axial", label="Profile direction")
                            index = gr.Number(value=2, precision=0, label="Profile row or column (1-based)")
                        run = gr.Button("Analyze grid", variant="primary")
                    with gr.Column(scale=2):
                        status = gr.Markdown()
                        grid_map = gr.Plot(label="Thickness map")
                        line_plot = gr.Plot(label="Line profile")
                        out = gr.File(label="Download full analysis CSV", interactive=False)
                run.click(grid_run, [file, grid, unit, nominal, dx, dy, direction, index, mode], [status, grid_map, line_plot, out])
            with gr.Tab("Tank shell", id="tank"):
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### Compare tank shell inspections\n\nImport the **Template API 650 - 653 Tank Shell Evaluation** workbook. The importer reads the two compass surveys from the Remaining Life sheet. Shareable examples are in `fixtures/`.")
                        book = gr.File(label="Tank shell workbook", file_types=[".xlsx"], type="filepath")
                        zero = gr.Radio(ZERO_OPTIONS, value=ZERO_OPTIONS[0], label="How should earlier zero readings be handled?")
                        with gr.Accordion("Design record (API 653 whole-course t_min, product load)", open=True):
                            source = gr.Radio(DESIGN_SOURCES, value=DESIGN_SOURCES[0], label="Design source")
                            equipment = gr.Textbox(label="Design equipment ID")
                            with gr.Row():
                                diameter = gr.Number(value=20, label="Nominal diameter D (m)")
                                gravity = gr.Number(value=1.0, label="Specific gravity G")
                            level = gr.Number(value=None, label="Maximum liquid level (mm, blank = top of shell)")
                            courses = gr.Textbox(label="Courses, bottom first", lines=4, value=TANK_DESIGN_SAMPLE)
                            survey_override = gr.Textbox(label="Survey equipment ID (used only if the workbook has none)")
                            confirmation = gr.Textbox(label="Same-equipment confirmation (evidence reference)", lines=2,
                                                      placeholder="Only if asset records show the design and survey are the same equipment, e.g. register entry, drawing or work order")
                            basis_confirmed = gr.Checkbox(label="Design, fill level, survey coverage and paired corrosion rates verified for all courses")
                        run = gr.Button("Compare surveys", variant="primary")
                        summary_file = gr.File(label="Download course summary", interactive=False)
                        history_file = gr.File(label="Download inspection history", interactive=False)
                        design_file = gr.File(label="Download design thickness", interactive=False)
                        location_file = gr.File(label="Download location assessment", interactive=False)
                        governing_file = gr.File(label="Download governing assessment", interactive=False)
                    with gr.Column(scale=2):
                        status = gr.Markdown()
                        plot = gr.Plot(label="Latest inspection")
                        with gr.Tabs():
                            with gr.Tab("Course summary"):
                                summary = gr.Dataframe(headers=SUMMARY, interactive=False)
                            with gr.Tab("Location history"):
                                history = gr.Dataframe(headers=HISTORY, interactive=False)
                            with gr.Tab("Design thickness"):
                                design_table = gr.Dataframe(headers=DESIGN_HEADERS, interactive=False)
                            with gr.Tab("Remaining life and intervals"):
                                location_table = gr.Dataframe(headers=LOCATION_HEADERS, interactive=False)
                            with gr.Tab("Governing assessment"):
                                governing_table = gr.Dataframe(headers=["Field", "Value"], interactive=False)
                run.click(tank_run, [book, zero, source, equipment, diameter, gravity, level, courses, survey_override,
                                     basis_confirmed, confirmation],
                          [status, plot, summary, history, design_table, location_table,
                           summary_file, history_file, design_file, location_file, governing_table, governing_file])
            with gr.Tab("Corrosion · ASME B31G", id="b31g"):
                with gr.Tabs():
                    with gr.Tab("Single flaw"):
                        with gr.Row():
                            with gr.Column(scale=1):
                                gr.Markdown("### Original and modified B31G\n\nLevel 0 basis and Level 1 failure pressure for one metal-loss area. " + B31G_STATUS + ".")
                                units = gr.Dropdown(list(B31G_UNITS), value="US customary (in, psi)", label="Units")
                                with gr.Row():
                                    od = gr.Number(value=24, label="Outside diameter D")
                                    wall = gr.Number(value=0.375, label="Nominal wall t")
                                with gr.Row():
                                    depth = gr.Number(value=0.15, label="Maximum depth d")
                                    length = gr.Number(value=12, label="Longitudinal extent L")
                                with gr.Row():
                                    smys = gr.Number(value=52000, label="SMYS")
                                    smts = gr.Number(value=None, label="SMTS (optional cap)")
                                flow = gr.Number(value=None, label="User-defined flow stress (optional)")
                                with gr.Row():
                                    pressure = gr.Number(value=976, label="Operating pressure P_o")
                                    safety = gr.Number(value=1.39, label="Safety factor SF")
                                with gr.Accordion("Sizing uncertainty (optional)", open=False):
                                    depth_unc = gr.Number(value=None, label="Depth allowance (fraction of t)")
                                    length_unc = gr.Number(value=None, label="Length allowance (absolute)")
                                run = gr.Button("Evaluate flaw", variant="primary")
                                export = gr.File(label="Download results CSV", interactive=False)
                                with gr.Accordion("Evaluate from a thickness grid", open=False):
                                    gr.Markdown("Select one flaw window with measured, nominal-or-thicker stations at both ends. "
                                                "Rows run around the pipe and columns run along it. The assessment uses the "
                                                "deepest reading and the full span between the selected ends.")
                                    grid_file = gr.File(label="Thickness grid CSV or TSV", file_types=[".csv", ".tsv"], type="filepath")
                                    grid_text = gr.Textbox(label="Headerless thickness grid", value="0.375,0.24,0.26,0.375\n0.375,0.25,0.225,0.375", lines=3)
                                    spacing = gr.Number(value=4, label="Axial station spacing (selected length unit)")
                                    with gr.Row():
                                        r1 = gr.Number(value=1, label="First row (1-based)")
                                        r2 = gr.Number(value=2, label="Last row")
                                    with gr.Row():
                                        c1 = gr.Number(value=1, label="First column (1-based)")
                                        c2 = gr.Number(value=4, label="Last column")
                                    grid_button = gr.Button("Evaluate selected grid window")
                                    trace = gr.File(label="Download grid measurement trace", interactive=False)
                            with gr.Column(scale=2):
                                status = gr.Markdown()
                                plot = gr.Plot(label="Acceptance curves")
                                table = gr.Dataframe(headers=B31G_HEADERS, interactive=False)
                        run.click(b31g_run, [units, od, wall, depth, length, smys, smts, flow, pressure, safety, depth_unc, length_unc],
                                  [status, table, plot, export])
                        grid_button.click(b31g_grid_run, [grid_file, grid_text, spacing, r1, r2, c1, c2, units, od, wall,
                                                        smys, smts, flow, pressure, safety, depth_unc, length_unc],
                                          [status, table, plot, export, trace])
                        run.click(lambda: None, outputs=trace, api_name=False)
                    with gr.Tab("Printed Level 0 tables"):
                        gr.Markdown("Select the published table for the pipe-size range and units. Supply its depth rows "
                                    "and nominal wall columns. WallScope records the selected cell and source.")
                        table_file = gr.File(label="Upload table CSV or TSV", file_types=[".csv", ".tsv"], type="filepath")
                        table_text = gr.Textbox(lines=4, label="Or paste the matching published table", placeholder="depth,<wall 1>,<wall 2>")
                        source = gr.Textbox(label="Edition and table identifier")
                        with gr.Row():
                            table_units = gr.Dropdown(list(B31G_UNITS), value="US customary (in, psi)", label="Units")
                            table_wall = gr.Number(label="Nominal wall")
                            table_depth = gr.Number(label="Maximum measured depth")
                            table_length = gr.Number(label="Measured longitudinal extent")
                        lookup = gr.Button("Look up allowable length")
                        table_status = gr.Textbox(label="Lookup status", interactive=False)
                        selected = gr.Dataframe(headers=["Field", "Value"], interactive=False)
                        table_report = gr.File(label="Download lookup CSV", interactive=False)
                        lookup.click(b31g_table_run, [table_file, table_text, source, table_units, table_wall,
                                                     table_depth, table_length], [table_status, selected, table_report])
                    with gr.Tab("ILI batch with interaction"):
                        with gr.Row():
                            with gr.Column(scale=1):
                                gr.Markdown("### Group and assess ILI anomalies\n\nAnomalies interact when both their axial and circumferential gaps are within X·t. Coordinates use the unit of D; circumferential positions are arc lengths from 0 to πD.")
                                ili_file = gr.File(label="Open CSV or TSV", file_types=[".csv", ".tsv"], type="filepath")
                                ili_text = gr.Textbox(label="Anomaly table", lines=7, value=",".join(ILI_COLUMNS) + "\n" + ILI_SAMPLE)
                                ili_units = gr.Dropdown(list(B31G_UNITS), value="SI (mm, MPa)", label="Units")
                                ili_method = gr.Radio(list(B31G_METHODS), value=B31G_METHODS[1], label="Level 1 method")
                                with gr.Row():
                                    ili_od = gr.Number(value=610, label="Outside diameter D")
                                    ili_wall = gr.Number(value=9.5, label="Nominal wall t")
                                with gr.Row():
                                    ili_smys = gr.Number(value=360, label="SMYS")
                                    ili_smts = gr.Number(value=None, label="SMTS (optional cap)")
                                ili_flow = gr.Number(value=None, label="User-defined flow stress (optional)")
                                with gr.Row():
                                    ili_p = gr.Number(value=7, label="Operating pressure P_o")
                                    ili_sf = gr.Number(value=1.39, label="Safety factor SF")
                                ili_x = gr.Number(value=3, label="Interaction multiplier X (gap ≤ X·t)")
                                with gr.Accordion("Sizing uncertainty (optional)", open=False):
                                    ili_du = gr.Number(value=None, label="Depth allowance (fraction of t)")
                                    ili_lu = gr.Number(value=None, label="Length allowance (absolute)")
                                run = gr.Button("Process batch", variant="primary")
                                group_file = gr.File(label="Download group results", interactive=False)
                                anomaly_file = gr.File(label="Download anomaly grouping", interactive=False)
                            with gr.Column(scale=2):
                                status = gr.Markdown()
                                layout = gr.Plot(label="Layout")
                                ffp = gr.Plot(label="Groups against acceptance curves")
                                groups = gr.Dataframe(headers=GROUP_HEADERS, interactive=False, label="Groups (first 250)")
                        run.click(ili_run, [ili_file, ili_text, ili_units, ili_od, ili_wall, ili_smys, ili_smts, ili_flow,
                                            ili_p, ili_sf, ili_method, ili_x, ili_du, ili_lu],
                                  [status, groups, layout, ffp, group_file, anomaly_file])
            build_part5_tab()
            build_part6_tab()
            for key, spec in WORKFLOWS.items():
                with gr.Tab(spec.tab, id=key):
                    with gr.Row():
                        with gr.Column(scale=1):
                            gr.Markdown(f"### {spec.title}\n\n{spec.description}")
                            file = gr.File(label="Open CSV or TSV", file_types=[".csv", ".tsv"], type="filepath")
                            data = gr.Textbox(label="Input table", lines=7, value=",".join(spec.columns) + "\n" + spec.sample)
                            run = gr.Button("Calculate", variant="primary")
                            export = gr.File(label="Download full results CSV", interactive=False)
                            if key == "roundness":
                                with gr.Accordion("Abaqus shell model", open=False):
                                    gr.Markdown("Generate an Abaqus/Standard model using the entered radii as the shell midsurface. "
                                                "The same section repeats along the height. The model has a clamped base, "
                                                "open top, and uniform internal pressure.")
                                    with gr.Row():
                                        height = gr.Number(value=1000, label="Model height (mm)")
                                        thickness = gr.Number(value=10, label="Wall thickness (mm)")
                                    with gr.Row():
                                        modulus = gr.Number(value=200000, label="Elastic modulus (MPa)")
                                        poisson = gr.Number(value=.3, label="Poisson ratio")
                                    pressure = gr.Number(value=.1, label="Internal pressure (MPa)")
                                    with gr.Row():
                                        axial = gr.Number(value=20, label="Axial elements")
                                        sector = gr.Number(value=10, label="Maximum sector angle (degrees)")
                                    build_deck = gr.Button("Generate Abaqus input deck")
                                    deck_status = gr.Markdown()
                                    deck_file = gr.File(label="Download Abaqus input deck", interactive=False)
                                build_deck.click(abaqus_shell_run, [file, data, height, thickness, modulus, poisson,
                                                                  pressure, axial, sector], [deck_status, deck_file])
                        with gr.Column(scale=2):
                            status = gr.Markdown()
                            plot = gr.Plot(label="Results plot")
                            table = gr.Dataframe(headers=list(spec.outputs), interactive=False, label="Results (first 250 rows)")
                    run.click(workflow_handler(key), [file, data], [status, table, plot, export])
            with gr.Tab("Assessment coverage", id="scope"):
                gr.Markdown((Path(__file__).parent / "COVERAGE.md").read_text(encoding="utf-8"))
        gr.Markdown("Use the outputs for inspection review. Engineering acceptance and continued-service decisions require a validated assessment.")
    return app


if __name__ == "__main__":
    build().launch(server_name="127.0.0.1", server_port=7860, share=False, inbrowser=True, show_error=False,
                   max_file_size="10mb")

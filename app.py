"""WallScope's local Gradio interface."""

import csv
import json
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

import dependent as assessment
import dependent_extensions as extensions
from engine import (B31G_METHODS, B31G_OUTPUTS, B31G_STATUS, B31G_UNITS, DIRECTIONS, ILI_COLUMNS, ILI_GROUP_OUTPUTS,
                    ILI_SAMPLE, TANK_COURSE_OUTPUTS, TANK_DESIGN_SAMPLE, TANK_DESIGN_SHEET, TANK_LOCATION_OUTPUTS,
                    TANK_EDITION_BASIS, TANK_METHOD, TANK_TEMPLATE_SHEET, WORKFLOWS, abaqus_shell_deck, b31g_flaw, b31g_level0_curve, b31g_level1_curve, grid_analysis, ili_batch,
                    number, review, tank_assessment, tank_design, tank_design_from_workbook, tank_governing_summary, tank_survey_equipment_id,
                    tank_workbook)
from independent import (BULGE_COLUMNS, CREEP_LOADS, CREEP_OUTPUT, CREEP_SCREEN_CURVE, CREEP_SCREEN_OUTPUT, FIRE_CURVE, FIRE_OUTPUT, MAT_CURVE,
                         MAT_LOADS, MAT_OUTPUT, NOZZLE_COLUMNS, REINFORCEMENT, REINFORCEMENT_OUTPUT,
                         ROUNDNESS_OUTPUT, abaqus_creep_subroutine, brittle_envelope, bulged_nozzle_deck,
                         creep_excursion, creep_rupture, fire_pressure, fire_reinforcement, master_curve_toughness,
                         roundness_strength, weld_residual_membrane)
from workbench import GRID_EXAMPLE, PART6_VALIDATION, build_catalogue, navigate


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
PART5_SECTION_CONFIRMATIONS = {
    "Manual": "I verified the flaw section, pressure cap, and fixed section actions for all applicable load combinations.",
    "Inspection profile": "I verified Part 5 applicability, the flaw boundaries and uniform surrounding wall, "
                          "the pressure cap, and the supplemental actions in the flaw axes.",
    "Irregular profile": "I verified the sector geometry, supplemental actions, and independent stress and torsion factors.",
}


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
    from engine import (PART5_ACTION_COLUMNS, PART5_LOAD_COLUMNS, PART5_LOAD_RESULTS, PART5_PATH_COLUMNS, PART5_PRESSURE_ACTION_COLUMNS,
                        PART5_PRESSURE_RESULTS, PART5_SECTION_FIELDS)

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
            section_source = gr.Radio(list(PART5_SECTION_CONFIRMATIONS), value="Manual", label="Source of section properties")
            section_inputs = gr.Textbox(lines=8, label="Verified section properties CSV or TSV",
                                        placeholder="field,value\n" + "\n".join(f"{field}," for field in PART5_SECTION_FIELDS))
            with gr.Column(visible=False) as profile_inputs:
                gr.Markdown("Use the cylinder dimensions, allowances and joint efficiency above. Positive y points "
                            "through the flaw midpoint and positive x follows increasing angle.")
                flaw_face = gr.Radio(["Inside", "Outside"], value="Inside", label="Flaw surface")
                circum_profile = gr.Textbox(lines=5, label="Circumferential thickness profile CSV or TSV",
                                             placeholder="position,thickness\n0,12\n114.3,8.89\n228.6,12",
                                             info="Enter increasing arc positions measured at the flaw diameter, "
                                                  "from one assessed flaw boundary to the other.")
                assessment_rsf = gr.Number(value=None, label="Calculated RSF from the longitudinal Part 5 assessment",
                                           info="Enter the assessed remaining strength factor for this flaw, "
                                                "greater than zero and at most one.")
                with gr.Row(visible=False) as irregular_inputs:
                    longitudinal_factor = gr.Number(label="Verified longitudinal stress factor",
                                                    info="Use a factor reviewed for the actual irregular geometry.")
                    torsion_area = gr.Number(label="Verified effective enclosed torsion area")
            actions_ok = gr.Checkbox(label=PART5_SECTION_CONFIRMATIONS["Manual"])
            actions = gr.Textbox(lines=4, label="Section loads CSV or TSV", placeholder=",".join(PART5_ACTION_COLUMNS),
                                 info="Use mm, N, N·mm and MPa for SI, or in, lbf, lbf·in and psi for US customary.")
            with gr.Accordion("Pressure-dependent load inputs", open=False):
                gr.Markdown("For linearly pressure-dependent actions, include all five slope columns. "
                            "Enter the base actions at zero pressure and slopes per unit pressure. The solver adds closed-end pressure thrust.")
                gr.Code(value=",".join(PART5_PRESSURE_ACTION_COLUMNS), language=None, interactive=False)
                gr.Markdown("For a nonlinear load path, give each case its load values at pressure knots. WallScope "
                            "interpolates linearly between knots and reports every feasible band. Include zero and the pressure cap.")
                gr.Code(value=",".join(PART5_PATH_COLUMNS), language=None, interactive=False)
            cap = gr.Number(label="Pressure cap (lesser of design pressure and reduced MAWP)")
            material = gr.Number(label="Material allowable stress")
            solve_loads = gr.Button("Solve pressure range")
            pressure_status = gr.Textbox(label="Pressure result", interactive=False)
            pressure_results = gr.Dataframe(headers=list(PART5_PRESSURE_RESULTS), interactive=False)
            pressure_file = gr.File(label="Download load pressure results CSV", interactive=False)
            section_source.change(part5_section_source_change, section_source,
                                  [section_inputs, profile_inputs, actions_ok, irregular_inputs, circum_profile], api_name=False)
            solve_loads.click(part5_pressure_run, [actions_ok, section_inputs, actions, cap, material, allowable,
                                                   section_source, circum_profile, diameter, reference, fca, local_fca,
                                                   ec, assessment_rsf, units, flaw_face, longitudinal_factor, torsion_area],
                              [pressure_status, pressure_results, pressure_file])
        build_abaqus_depth_grid(diameter, "Level 3 Abaqus model from a metal-loss depth grid")


def part5_load_run(confirmed, text, material_allowable, allowable):
    from engine import PART5_LOAD_RESULTS, part5_combined_stress_check

    if not confirmed:
        raise gr.Error("Confirm the Point A and B stresses at the controlling pressure and the load combinations.")
    try:
        rows = part5_combined_stress_check(text, material_allowable, allowable)
        return shown(rows), csv_file("api579-part5-combined-stress", PART5_LOAD_RESULTS, rows)
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def part5_section_source_change(section_source):
    inspection = section_source != "Manual"
    irregular = section_source == "Irregular profile"
    placeholder = "start_deg,end_deg,thickness\n-15,0,8.89\n0,15,9.5" if irregular else (
        "position,thickness\n0,12\n114.3,8.89\n228.6,12")
    info = ("Enter contiguous angular sectors with one measured wall thickness per sector." if irregular else
            "Enter arc positions at the flaw diameter, from one assessed boundary to the other.")
    return (gr.update(visible=not inspection), gr.update(visible=inspection),
            gr.update(label=PART5_SECTION_CONFIRMATIONS[section_source], value=False),
            gr.update(visible=irregular), gr.update(placeholder=placeholder, info=info))


def part5_pressure_run(confirmed, properties, loads, cap, material, allowable, section_source="Manual",
                       profile="", diameter=None, reference=None, fca=None, local_fca=None,
                       circumferential_efficiency=None, assessment_rsf=None, units=None, flaw_face="Inside",
                       longitudinal_factor=None, torsion_area=None):
    from engine import (PART5_ACTION_COLUMNS, PART5_PRESSURE_ACTION_COLUMNS, PART5_PRESSURE_RESULTS, csv_rows,
                        part5_pressure_from_irregular, part5_pressure_from_loads, part5_pressure_from_profile,
                        part5_section_load_rows)

    if not confirmed:
        raise gr.Error("Confirm the selected section basis, pressure cap, and load combinations first.")
    try:
        if section_source in ("Inspection profile", "Irregular profile"):
            if units not in B31G_UNITS:
                raise ValueError("Select the unit system used for the profile and section loads.")
            basis = (profile, diameter, reference, fca, local_fca, circumferential_efficiency, assessment_rsf)
            if section_source == "Irregular profile":
                result, rows = part5_pressure_from_irregular(*basis, flaw_face, longitudinal_factor, torsion_area,
                                                              loads, cap, material, allowable)
            else:
                result, rows = part5_pressure_from_profile(*basis, loads, cap, material, allowable, flaw_face)
            result.update(section_source=section_source, units=units, material_allowable=material, allowable_rsf=allowable)
        elif section_source == "Manual":
            fields = csv_rows(properties or "")
            if (not fields or tuple(cell.strip().lower() for cell in fields[0]) != ("field", "value")
                    or any(len(row) != 2 for row in fields[1:])):
                raise ValueError("Use the section header field,value with one property per row.")
            values = {name.strip().lower(): value for name, value in fields[1:]}
            if len(values) != len(fields) - 1:
                raise ValueError("Supply each section property once.")
            result, rows = part5_pressure_from_loads(values, loads, cap, material, allowable)
        else:
            raise ValueError("Select a source for the section properties.")
        limit = result["pressure_limit"]
        status = (f"Feasible pressure range {result['minimum_pressure']:.8g} to {limit:.8g}."
                  if limit is not None else "No positive pressure satisfies all entered load cases. Rows are evaluated at the entered pressure cap.")
        tabulated = "feasible_pressure_intervals" in result
        if tabulated:
            bands = result["feasible_pressure_intervals"]
            if bands:
                status = "Feasible pressure bands " + ", ".join(f"{lo:.8g} to {hi:.8g}" for lo, hi in bands[:8])
                status += f" ({len(bands)} bands in the report)." if len(bands) > 8 else "."
            result["feasible_pressure_intervals"] = json.dumps(bands)
        headers = [*PART5_PRESSURE_RESULTS, *result]
        report_rows = [[*row, *result.values()] for row in rows]
        if tabulated:
            headers.append("load_path_input")
            for index, row in enumerate(report_rows):
                row.append(loads if index == 0 else "")
        else:
            action_data = list(part5_section_load_rows(loads))
            has_slopes = bool(action_data[0][-1])
            if section_source != "Manual" or has_slopes:
                actions_by_case = {case: [*values, compression, *slopes]
                                   for case, _, values, compression, slopes in action_data}
                columns = PART5_PRESSURE_ACTION_COLUMNS if has_slopes else PART5_ACTION_COLUMNS
                headers.extend(columns[2:])
                for row in report_rows:
                    row.extend(actions_by_case[row[0]])
        if section_source != "Manual":
            length_unit = B31G_UNITS[units][0]
            status += (f" Future ligament {result['ligament']:.8g} {length_unit}, "
                       f"net metal area {result['net_area']:.8g} {length_unit}².")
            profile_rows = csv_rows(profile)
            profile_csv = ",".join(cell.strip().lower() for cell in profile_rows[0]) + "\n" + "\n".join(
                ",".join(str(float(cell)) for cell in row) for row in profile_rows[1:])
            headers.append("circumferential_profile_input")
            for index, row in enumerate(report_rows):
                row.append(profile_csv if index == 0 else "")
        report = csv_file("api579-part5-section-loads", headers, report_rows)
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


def part6_image_run(path, units, pitch_axial, pitch_circumferential, scale, offset, threshold, axial_origin,
                    circumferential_origin, nodata):
    from PIL import Image
    from engine import PART6_IMAGE_RESULTS, PART6_PIT_COLUMNS, part6_detect_depth_image

    if not path or units not in B31G_UNITS:
        raise gr.Error("Select a unit system and upload a calibrated depth image.")
    try:
        with Image.open(path) as raster:
            if (raster.format not in ("PNG", "TIFF") or getattr(raster, "n_frames", 1) != 1 or
                    raster.mode not in ("L", "I", "I;16", "I;16B", "I;16L", "F")):
                raise ValueError("Use a single-band grayscale depth PNG or TIFF with one frame.")
            width, height = raster.size
            if width * height > 4_000_000:
                raise ValueError("Use at most 4 million image pixels.")
            rows = part6_detect_depth_image(raster.getdata(), width, height, pitch_axial, pitch_circumferential,
                                            scale, offset, threshold, axial_origin, circumferential_origin, nodata)
        complete = [row[:len(PART6_PIT_COLUMNS)] for row in rows if row[-1] == "Complete footprint"]
        audit = csv_file("api579-part6-image-pit-inventory", [*PART6_IMAGE_RESULTS, "units", "source", "axial_pixel_pitch",
                         "circumferential_pixel_pitch", "depth_scale", "depth_offset", "threshold", "axial_origin",
                         "circumferential_origin", "no_data_value"],
                         [[*row, units, Path(path).name, pitch_axial, pitch_circumferential, scale, offset, threshold,
                           axial_origin, circumferential_origin, nodata] for row in rows])
        coordinates = csv_file("api579-part6-image-pit-coordinates", PART6_PIT_COLUMNS, complete) if complete else None
        return (f"{len(rows)} candidate regions. {len(complete)} have complete threshold footprints.", shown(rows),
                audit, coordinates)
    except (ValueError, OSError, Image.DecompressionBombError) as error:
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


def part6_pit_mesh_run(path, pasted, diameter, tc, through_wall, *analysis_inputs):
    from engine import part6_abaqus_pit_analysis, part6_abaqus_pit_mesh

    try:
        text = input_text(path, pasted)
        if analysis_inputs:
            deck, mesh = part6_abaqus_pit_analysis(text, diameter, tc, through_wall, *analysis_inputs)
            name = "wallscope-metal-loss-limit-load.inp"
        else:
            deck, mesh = part6_abaqus_pit_mesh(text, diameter, tc, through_wall)
            name = "wallscope-metal-loss-mesh.inp"
        target = Path(tempfile.mkdtemp(dir=TEMP.name)) / name
        target.write_text(deck, encoding="ascii")
        status = (f"{mesh['nodes']:,} nodes, {mesh['elements']:,} {mesh.get('element_type', 'C3D8')} brick elements, "
                  f"{mesh['overlap_stations']:,} grid points with loss on both faces. "
                  f"Minimum ligament {mesh['min_ligament']:.6g} in the entered length units.")
        if analysis_inputs and mesh["nodes"] > 1000:
            status += " This model exceeds the Abaqus Learning Edition limit of 1,000 nodes."
        return status, str(target)
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def part6_riks_trace_run(path, pasted, reference_pressure):
    from engine import PART6_RIKS_COLUMNS, part6_riks_pressure_trace

    try:
        result, rows = part6_riks_pressure_trace(input_text(path, pasted), reference_pressure)
        status = (f"Peak recorded pressure {result['peak_recorded_pressure']:.8g}. "
                  f"Final pressure {result['final_pressure']:.8g}. "
                  "Review the pressure–displacement response and mesh convergence to establish the limit load.")
        report = csv_file("abaqus-riks-pressure", [*PART6_RIKS_COLUMNS, "bore_pressure", "reference_pressure"],
                          [[*row, result["reference_pressure"]] for row in rows])
        return status, report
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def part6_mesh_comparison_run(coarse, fine, reference_pressure, start, end, tolerance):
    from engine import PART6_MESH_COMPARE_COLUMNS, part6_compare_riks_meshes

    if not coarse or not fine:
        raise gr.Error("Upload both mesh histories.")
    try:
        summary, rows = part6_compare_riks_meshes(input_text(coarse, ""), input_text(fine, ""),
                                                 reference_pressure, start, end, tolerance)
        outcome = "Within tolerance" if summary["within_tolerance"] else "Outside tolerance"
        status = (f"{outcome} over the selected band. The largest pressure difference across meshes is "
                  f"{summary['max_mesh_difference_percent']:.4g}%.")
        report = csv_file("abaqus-riks-mesh-comparison", [*PART6_MESH_COMPARE_COLUMNS, *summary],
                          [[*row, *summary.values()] for row in rows])
        return status, shown(rows), report
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def part6_test_comparison_run(model, measured, reference_pressure, start, end, tolerance):
    from engine import PART6_TEST_COMPARE_COLUMNS, part6_compare_physical_test

    if not model or not measured:
        raise gr.Error("Upload both the solver history and the measured test trace.")
    try:
        summary, rows = part6_compare_physical_test(input_text(model, ""), input_text(measured, ""),
                                                   reference_pressure, start, end, tolerance)
        outcome = "Within tolerance" if summary["within_tolerance"] else "Outside tolerance"
        status = (f"{outcome} over the selected band. The largest absolute pressure error relative to the test is "
                  f"{summary['max_absolute_error_percent']:.4g}%.")
        headers = [*PART6_TEST_COMPARE_COLUMNS, *summary]
        report = csv_file("abaqus-pressure-vs-physical-test", headers, [[*row, *summary.values()] for row in rows])
        return status, shown(rows), report
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def part6_limit_comparison_run(model, established_limit, reference_pressure, start, end, tolerance):
    from engine import PART6_LIMIT_COMPARE_COLUMNS, part6_compare_limit_load

    if not model:
        raise gr.Error("Upload the solver history.")
    try:
        summary, rows = part6_compare_limit_load(input_text(model, ""), established_limit, reference_pressure,
                                               start, end, tolerance)
        outcome = "Within tolerance" if summary["within_tolerance"] else "Outside tolerance"
        status = (f"{outcome}. Predicted pressure spans {summary['predicted_pressure_min']:.6g} to "
                  f"{summary['predicted_pressure_max']:.6g}. The largest absolute error relative to the "
                  f"supplied plastic limit is {summary['max_absolute_error_percent']:.4g}%.")
        report = csv_file("abaqus-pressure-vs-plastic-limit", [*PART6_LIMIT_COMPARE_COLUMNS, *summary],
                          [[*row, *summary.values()] for row in rows])
        return status, shown(rows), report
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
                        PART6_IMAGE_RESULTS, PART6_MAPPED_PIT_COLUMNS, PART6_PIT_COLUMNS, PART6_TWO_SURFACE_COLUMNS)

    with gr.Tab("Pitting · API 579", id="api579-part6"):
        gr.Markdown("## Pitting assessment\n\n"
                    "Widespread pitting and equivalent local thin areas on internally pressurized cylindrical vessels or piping. "
                    "Enter the verified base MAWP and future-corroded inside diameter. Level 2 reports the "
                    "circumferential pressure check. Verify longitudinal capacity separately.")
        gr.HTML(f'<aside class="scope-validation-panel"><strong>Level 3 physical validation</strong>'
                f'<p>{PART6_VALIDATION}</p></aside>', padding=False)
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
        with gr.Accordion("Detect pits in a calibrated depth image", open=False):
            gr.Markdown("Use an unwrapped single-band PNG or TIFF from a depth scan. Columns run circumferentially and rows "
                        "run axially. Depth equals pixel value times scale plus offset. Review each candidate before pairing.")
            pit_image = gr.File(label="Calibrated depth image", file_types=[".png", ".tif", ".tiff"], type="filepath")
            with gr.Row():
                pitch_axial = gr.Number(label="Axial pixel pitch")
                pitch_circumferential = gr.Number(label="Circumferential pixel pitch")
                depth_scale = gr.Number(label="Depth per image count")
            with gr.Row():
                depth_offset = gr.Number(value=0, label="Depth offset")
                threshold = gr.Number(label="Minimum pit depth")
                nodata = gr.Number(label="No-data pixel value, if used")
            with gr.Row():
                axial_origin = gr.Number(value=0, label="Axial origin at first pixel center")
                circumferential_origin = gr.Number(value=0, label="Circumferential origin at first pixel center")
            detect = gr.Button("Detect pit candidates")
            image_status = gr.Textbox(label="Detection summary", interactive=False)
            image_results = gr.Dataframe(headers=list(PART6_IMAGE_RESULTS), interactive=False)
            image_audit = gr.File(label="Download calibrated inventory CSV", interactive=False)
            image_coordinates = gr.File(label="Download complete pit coordinates CSV", interactive=False)
            detect.click(part6_image_run, [pit_image, units, pitch_axial, pitch_circumferential, depth_scale, depth_offset,
                                          threshold, axial_origin, circumferential_origin, nodata],
                         [image_status, image_results, image_audit, image_coordinates])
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
        build_abaqus_depth_grid(diameter, "Level 3 Abaqus model from a pitting depth grid")


def build_abaqus_depth_grid(diameter, label):
    from engine import (PART6_LIMIT_COMPARE_COLUMNS, PART6_MESH_COLUMNS, PART6_MESH_COMPARE_COLUMNS,
                        PART6_RIKS_COLUMNS, PART6_TEST_COMPARE_COLUMNS)

    with gr.Accordion(label, open=False):
        gr.Markdown("Use a full-circumference grid referenced to both future-corroded surfaces. The grid may include opposing pits.")
        mesh_csv = gr.File(label="Registered depth grid", file_types=[".csv", ".tsv"], type="filepath")
        mesh_text = gr.Textbox(lines=4, label="Or paste the registered depth grid", placeholder=",".join(PART6_MESH_COLUMNS))
        with gr.Row():
            mesh_tc = gr.Number(label="Future-corroded wall thickness")
            through_wall = gr.Number(label="Through-wall subdivisions", value=3, precision=0)
        mesh_run = gr.Button("Export Abaqus solid mesh")
        mesh_status = gr.Textbox(label="Mesh summary", interactive=False)
        mesh_file = gr.File(label="Download Abaqus mesh", interactive=False)
        mesh_run.click(part6_pit_mesh_run, [mesh_csv, mesh_text, diameter, mesh_tc, through_wall], [mesh_status, mesh_file])
        with gr.Accordion("Closed-end cylinder under internal pressure", open=False):
            gr.Markdown("Export a proportional-pressure Riks model with closed-end thrust and an elastic-perfectly plastic "
                        "material. Use consistent units and the material and load basis from the applicable Annex 2D assessment.")
            with gr.Row():
                plastic_modulus = gr.Number(label="Elastic modulus")
                plastic_poisson = gr.Number(value=.3, label="Poisson ratio")
                limit_yield = gr.Number(label="Verified limit-load yield stress")
            with gr.Row():
                reference_pressure = gr.Number(label="Reference bore pressure")
                radial_stop = gr.Number(label="Finishing radial displacement")
            with gr.Row():
                axial_sub = gr.Number(value=1, precision=0, label="Elements per axial grid interval")
                angular_sub = gr.Number(value=1, precision=0, label="Elements per angular grid interval")
                element_type = gr.Radio(["C3D8I", "C3D8"], value="C3D8I", label="Brick formulation",
                                        info="Compare formulations when local bending influences the response.")
            symmetry = gr.Checkbox(label="Quarter model for a grid symmetric about the axial midpoint and 0° plane")
            analysis_run = gr.Button("Export Abaqus pressure model")
            analysis_run.click(part6_pit_mesh_run, [mesh_csv, mesh_text, diameter, mesh_tc, through_wall,
                                                   plastic_modulus, plastic_poisson, limit_yield, reference_pressure,
                                                   radial_stop, axial_sub, angular_sub, symmetry, element_type],
                               [mesh_status, mesh_file])
            trace_path = gr.File(label="Riks history CSV or TSV", file_types=[".csv", ".tsv"], type="filepath")
            trace_text = gr.Textbox(lines=3, label="Or paste Riks history", placeholder=",".join(PART6_RIKS_COLUMNS))
            trace_run = gr.Button("Convert load factors to pressure")
            trace_status = gr.Textbox(label="Pressure history summary", interactive=False)
            trace_file = gr.File(label="Download pressure history CSV", interactive=False)
            trace_run.click(part6_riks_trace_run, [trace_path, trace_text, reference_pressure], [trace_status, trace_file])
            with gr.Accordion("Compare two mesh results", open=False):
                gr.Markdown("Use the same defect, material, reference pressure, end loading and radial monitor location. "
                            "Enter a displacement band on the plastic loading branch of both traces.")
                with gr.Row():
                    coarse = gr.File(label="Coarser mesh Riks history", file_types=[".csv", ".tsv"], type="filepath")
                    fine = gr.File(label="Finer mesh Riks history", file_types=[".csv", ".tsv"], type="filepath")
                with gr.Row():
                    band_start = gr.Number(label="Band start displacement")
                    band_end = gr.Number(label="Band end displacement")
                    band_tolerance = gr.Number(label="Pressure variation and mesh tolerance (%)")
                compare = gr.Button("Compare mesh pressure histories")
                comparison_status = gr.Textbox(label="Mesh comparison", interactive=False)
                comparison_rows = gr.Dataframe(headers=list(PART6_MESH_COMPARE_COLUMNS), interactive=False)
                comparison_file = gr.File(label="Download mesh comparison CSV", interactive=False)
                compare.click(part6_mesh_comparison_run, [coarse, fine, reference_pressure, band_start, band_end, band_tolerance],
                              [comparison_status, comparison_rows, comparison_file])
            with gr.Accordion("Compare the model to a physical test", open=False):
                gr.Markdown("Use matched specimen geometry, material, and loading. Measure displacement at the model's radial "
                            "monitor and supply radial_displacement,pressure rows in acquisition order.")
                with gr.Row():
                    predicted = gr.File(label="Model Riks history", file_types=[".csv", ".tsv"], type="filepath")
                    measured = gr.File(label="Measured test trace", file_types=[".csv", ".tsv"], type="filepath")
                with gr.Row():
                    start = gr.Number(label="Band start displacement")
                    end = gr.Number(label="Band end displacement")
                    tolerance = gr.Number(label="Pressure error tolerance (%)")
                run_test = gr.Button("Compare measured and predicted pressures")
                test_status = gr.Textbox(label="Test comparison", interactive=False)
                test_rows = gr.Dataframe(headers=list(PART6_TEST_COMPARE_COLUMNS), interactive=False)
                test_file = gr.File(label="Download test comparison CSV", interactive=False)
                run_test.click(part6_test_comparison_run, [predicted, measured, reference_pressure, start, end, tolerance],
                               [test_status, test_rows, test_file])
            with gr.Accordion("Compare with a reference plastic limit", open=False):
                gr.Markdown("Use an independently established plastic limit for the same geometry, material and loading. "
                            "Select a displacement band on the model’s plastic loading branch. "
                            "Use a limit established by a documented criterion. Rupture pressure is a different endpoint.")
                with gr.Row():
                    limit_model = gr.File(label="Model Riks history", file_types=[".csv", ".tsv"], type="filepath")
                    established_limit = gr.Number(label="Reference plastic limit pressure")
                with gr.Row():
                    limit_start = gr.Number(label="Band start displacement")
                    limit_end = gr.Number(label="Band end displacement")
                    limit_tolerance = gr.Number(label="Pressure error tolerance (%)")
                limit_run = gr.Button("Compare against reference limit")
                limit_status = gr.Textbox(label="Plastic limit comparison", interactive=False)
                limit_rows = gr.Dataframe(headers=list(PART6_LIMIT_COMPARE_COLUMNS), interactive=False)
                limit_file = gr.File(label="Download plastic limit comparison CSV", interactive=False)
                limit_run.click(part6_limit_comparison_run,
                                [limit_model, established_limit, reference_pressure, limit_start, limit_end, limit_tolerance],
                                [limit_status, limit_rows, limit_file])


def abaqus_shell_run(path, pasted, height, thickness, modulus, poisson, pressure, axial, sector):
    try:
        deck, nodes, elements = abaqus_shell_deck(input_text(path, pasted), height, thickness,
                                                  modulus, poisson, pressure, axial, sector)
        target = Path(tempfile.mkdtemp(dir=TEMP.name)) / "wallscope-shell.inp"
        target.write_text(deck, encoding="ascii")
        return f"**{nodes:,} nodes · {elements:,} S4R shell elements**", str(target)
    except (ValueError, OSError, csv.Error) as error:
        raise gr.Error(str(error)) from None


def independent_run(key, *inputs):
    """Run dedicated assessment paths and export complete results."""
    try:
        context = {}
        if key == "roundness":
            path, pasted, *parameters = inputs
            result, rows = roundness_strength(input_text(path, pasted), *parameters)
            outcome = "Meets the entered RSF criterion" if result["within_rsf"] else "Below the entered RSF criterion"
            status = (f"{outcome}. RSF {result['rsf']:.5g}, maximum absolute bending stress "
                      f"{result['maximum_bending']:.5g}, RMS fit residual {result['rms_residual']:.5g}. "
                      f"Unreduced hoop MAWP {result['base_mawp']:.5g}.")
            if not result["within_base_mawp"]:
                status += " Trial pressure exceeds the unreduced hoop MAWP."
            columns = ROUNDNESS_OUTPUT
            context = dict(zip(("harmonics", "inside_radius_mm", "wall_mm", "pressure", "elastic_modulus",
                                "poisson_ratio", "efficiency", "allowable", "stress_factor", "required_rsf"), parameters))
        elif key == "brittle":
            rows = brittle_envelope(*inputs)
            columns = MAT_OUTPUT
            status = f"Calculated the temperature screen for {len(rows)} load cases."
            context = dict(zip(("reduction_curve", "starting_mat", "level2_floor", "level1_reduction", "inside_radius",
                                "wall", "allowable", "efficiency", "pressure_cap", "basis", "assessment_efficiency"),
                               inputs[1:]))
        elif key == "toughness":
            t, t0, front, probability, specified_yield, increment, fraction = inputs
            toughness = master_curve_toughness(t, t0, front, probability)
            residual = weld_residual_membrane(specified_yield, increment, fraction)
            columns = ("temperature_c", "t0_c", "front_mm", "probability", "toughness_mpa_sqrt_m",
                       "specified_yield_mpa", "mean_yield_increment_mpa", "residual_fraction", "residual_mpa")
            rows = [[t, t0, front, probability, toughness, specified_yield, increment, fraction, residual]]
            status = f"Master Curve toughness {toughness:.5g} MPa√m. Uniform residual stress {residual:.5g} MPa."
        elif key == "creep":
            loads, coefficients, *parameters = inputs
            damage, rows = creep_rupture(loads, coefficients.split(","), *parameters)
            columns = CREEP_OUTPUT
            status = f"Cumulative time-fraction damage {damage:.6g}."
            context = dict(zip(("a0_to_a6", "lmp_c", "minimum_ksi", "maximum_ksi", "minimum_f", "maximum_f"),
                               (coefficients, *parameters)))
        elif key == "creep_screen":
            rows = [creep_excursion(*inputs)]
            columns = CREEP_SCREEN_OUTPUT
            status = rows[0][-1]
            context = dict(zip(("isotherm", "applicability_confirmed", "pressure_psi", "unadjusted_temperature_f",
                                "input_hours", "weld_exposed", "inside_diameter_in", "nominal_wall_in",
                                "metal_loss_in", "future_allowance_in", "efficiency"), inputs))
        elif key == "fire":
            path, pasted, curve, *parameters = inputs
            rows = [fire_pressure(input_text(path, pasted), curve, *parameters)]
            columns = FIRE_OUTPUT
            status = f"Fire-adjusted allowable {rows[0][2]:.6g}. Shell pressure limit {rows[0][-1]:.6g}."
            context = dict(zip(("hardness_curve", "tensile_design_factor", "ambient_allowable", "service_allowable",
                                "inside_radius", "wall", "hoop_efficiency", "longitudinal_efficiency"), (curve, *parameters)))
        elif key == "nozzle":
            passed, rows = fire_reinforcement(*inputs)
            columns = REINFORCEMENT_OUTPUT
            status = "Area criterion met." if passed else "Insufficient credited area."
            context = {"shell_allowable": inputs[1]}
        else:
            raise ValueError("Unknown assessment.")
        return status, rows[:250], csv_file(key, (*columns, *context), [row + list(context.values()) for row in rows])
    except (ValueError, OSError, csv.Error, OverflowError) as error:
        raise gr.Error(str(error)) from None


def independent_model_run(key, *inputs):
    try:
        if key == "bulge":
            content, summary = bulged_nozzle_deck(*inputs)
            status = (f"{summary['nodes']:,} nodes, {summary['elements']:,} shell elements, "
                      f"{summary['bulges']} bulges, {summary['nozzles']} nozzles.")
            filename = "wallscope-bulges-nozzles.inp"
        elif key == "creep":
            content = abaqus_creep_subroutine(*inputs)
            status = "Generated an isothermal time-hardening Abaqus CREEP routine."
            filename = "wallscope-creep.for"
        else:
            raise ValueError("Unknown model.")
        target = Path(tempfile.mkdtemp(dir=TEMP.name)) / filename
        target.write_text(content, encoding="ascii")
        return status, str(target)
    except (ValueError, OSError, csv.Error, OverflowError) as error:
        raise gr.Error(str(error)) from None


def _assessment_numbers(*fields):
    controls = []
    for start in range(0, len(fields), 3):
        with gr.Row():
            controls.extend(gr.Number(label=label, value=value) for label, value in fields[start:start + 3])
    return controls


def _assessment_table(label, columns, data=""):
    return gr.Textbox(label=label, value=",".join(columns) + "\n" + data, lines=5)


def _assessment_button(key, title, inputs, columns, runner=independent_run):
    button = gr.Button(title)
    status = gr.Textbox(label="Calculation result", interactive=False)
    rows = gr.Dataframe(headers=list(columns), interactive=False, label="Results (first 250 rows)")
    export = gr.File(label="Download calculation CSV", interactive=False)
    button.click(lambda *values: runner(key, *values), inputs, [status, rows, export])


def build_independent_assessment(key, file, survey):
    if key == "roundness":
        with gr.Accordion("Part 8 pressure-only out-of-roundness assessment", open=False):
            gr.Markdown("Use a full evenly spaced survey, an axially uniform cylindrical shell and a verified "
                        "Part 8 basis. Enter stress and pressure in the same units and lengths in mm.")
            sample = "\n".join(f"{theta},{500 + 3*math.cos(math.radians(2*theta)):.8g},500"
                               for theta in range(0, 360, 30))
            profile = _assessment_table("Assessment survey", WORKFLOWS["roundness"].columns, sample)
            source = gr.File(label="Open assessment survey", file_types=[".csv", ".tsv"], type="filepath")
            values = _assessment_numbers(("Fourier harmonics", 3), ("Future inside radius (mm)", 495),
                ("Future wall (mm)", 10), ("Pressure", .2), ("Elastic modulus", 200000),
                ("Poisson ratio", .3), ("Joint efficiency", 1), ("Applicable allowable stress", None),
                ("Applicable Part 8 stress factor", None), ("Required RSF", .9))
            _assessment_button(key, "Calculate remaining strength factor", [source, profile, *values], ROUNDNESS_OUTPUT)
    elif key == "bulge":
        with gr.Accordion("Bulged shell with radial nozzles", open=False):
            gr.Markdown("Enter smooth bulge footprints and separated nozzle openings. The model uses shared "
                        "nodes at each nozzle junction and separate shell sections.")
            bulges = _assessment_table("Bulges", BULGE_COLUMNS, "300,100,100,130,12")
            nozzles = _assessment_table("Nozzles", NOZZLE_COLUMNS, "600,15,84,4,50\n800,250,110,6,70")
            values = _assessment_numbers(("Midsurface radius (mm)", 500), ("Shell height (mm)", 1100),
                ("Shell wall (mm)", 10), ("Elastic modulus (MPa)", 200000), ("Poisson ratio", .3),
                ("Target mesh size (mm)", 115))
            button = gr.Button("Export Abaqus geometry")
            status = gr.Textbox(label="Mesh summary", interactive=False)
            output = gr.File(label="Download Abaqus input deck", interactive=False)
            button.click(lambda *args: independent_model_run(key, *args), [bulges, nozzles, *values], [status, output])
    elif key == "brittle":
        with gr.Accordion("Part 3 pressure–temperature envelope", open=False):
            gr.Markdown("For an eligible pressure-only cylindrical shell, supply the governing starting MAT, "
                        "verified Part 3 reduction points and applicable temperature floor. Use one consistent "
                        "set of stress, pressure, length and temperature units.")
            loads = _assessment_table("Coincident metal temperatures and pressures", MAT_LOADS)
            curve = _assessment_table("Verified reduction curve", MAT_CURVE)
            values = _assessment_numbers(("Starting MAT", None), ("Applicable Level 2 temperature floor", None),
                ("Qualified Level 1 MAT reduction", 0), ("Future inside radius", None), ("Future wall", None),
                ("Allowable stress", None), ("Joint efficiency", 1), ("Verified pressure cap", None))
            basis = gr.Radio(["Stress", "Thickness"], value="Stress", label="Part 3 assessment basis")
            assessment_efficiency = gr.Number(label="Joint efficiency for MAT ratio (E*)", value=1)
            _assessment_button(key, "Calculate the temperature envelope",
                               [loads, curve, *values, basis, assessment_efficiency], MAT_OUTPUT)
        with gr.Accordion("Toughness and weld residual stress inputs", open=False):
            values = _assessment_numbers(("Assessment temperature (°C)", None), ("Measured Master Curve T0 (°C)", None),
                ("Effective crack front (mm)", None), ("Cleavage probability", .05), ("Specified weld yield (MPa)", None),
                ("Qualified mean-yield increment (MPa)", None), ("Qualified residual stress fraction", None))
            _assessment_button("toughness", "Calculate toughness and residual stress", values,
                               ("T (°C)", "T0 (°C)", "Front (mm)", "Probability", "Toughness (MPa√m)",
                                "Yield (MPa)", "Mean-yield adjustment (MPa)", "Fraction", "Residual stress (MPa)"))
    elif key == "creep":
        with gr.Accordion("Part 10 Level 1 excursion screen", open=False):
            gr.Markdown("Enter the applicable chart isotherm at the assessment temperature. When a weld was exposed, "
                        "the assessment temperature includes the 25 °F adjustment.")
            curve = _assessment_table("Verified chart isotherm", CREEP_SCREEN_CURVE)
            qualified = gr.Checkbox(label="Confirm Level 1 applicability for this material and excursion")
            pressure, temp, hours = _assessment_numbers(("Excursion pressure (psi)", None),
                ("Metal temperature (°F)", None), ("Exposure (hours)", None))
            weld = gr.Checkbox(label="A weld was exposed during the excursion")
            values = _assessment_numbers(("Original inside diameter (in)", None), ("Nominal wall (in)", None),
                ("Uniform loss (in)", 0), ("Future allowance (in)", 0), ("Joint efficiency", 1))
            _assessment_button("creep_screen", "Screen the excursion",
                               [curve, qualified, pressure, temp, hours, weld, *values], CREEP_SCREEN_OUTPUT)
        with gr.Accordion("Part 10 Larson–Miller rupture and time fractions", open=False):
            gr.Markdown("Use a verified material curve with effective stress in ksi and temperatures in °F. "
                        "Enter principal stresses for each exposure block and the curve's valid range.")
            loads = _assessment_table("Exposure blocks", CREEP_LOADS)
            coefficients = gr.Textbox(label="Material coefficients A0 through A6, separated by commas")
            values = _assessment_numbers(("Larson–Miller C", None), ("Minimum curve stress (ksi)", None),
                ("Maximum curve stress (ksi)", None), ("Minimum curve temperature (°F)", None),
                ("Maximum curve temperature (°F)", None))
            _assessment_button(key, "Calculate rupture hours and damage", [loads, coefficients, *values], CREEP_OUTPUT)
        with gr.Accordion("Abaqus creep material subroutine", open=False):
            gr.Markdown("Enter a qualified isothermal time-hardening power law in the model's stress and time units.")
            values = _assessment_numbers(("Power-law coefficient A", None), ("Stress exponent n", None),
                ("Time exponent m", None))
            button = gr.Button("Export Fortran CREEP routine")
            status = gr.Textbox(label="Export result", interactive=False)
            output = gr.File(label="Download Fortran routine", interactive=False)
            button.click(lambda *args: independent_model_run(key, *args), values, [status, output])
    elif key == "fire":
        with gr.Accordion("Part 11 post-fire shell pressure", open=False):
            gr.Markdown("Use hardness measurements from a single evaluated heat exposure zone, a verified "
                        "material conversion table and the original construction-code allowables.")
            curve = _assessment_table("Brinell to tensile strength", FIRE_CURVE)
            values = _assessment_numbers(("Construction-code tensile design factor", None), ("Ambient allowable", None),
                ("Service-temperature allowable", None), ("Future inside radius", None), ("Future shell wall", None),
                ("Hoop joint efficiency", 1), ("Longitudinal joint efficiency", 1))
            _assessment_button(key, "Calculate fire-adjusted shell pressure", [file, survey, curve, *values], FIRE_OUTPUT)
        with gr.Accordion("Fire-adjusted nozzle reinforcement areas", open=False):
            gr.Markdown("Enter the qualified geometric area contributions and required area for the same trial pressure. "
                        "Use consistent stress and area units.")
            areas = _assessment_table("Available reinforcement area by material", REINFORCEMENT)
            values = _assessment_numbers(("Fire-adjusted shell allowable", None), ("Required area", None))
            _assessment_button("nozzle", "Check reinforcement area", [areas, *values], REINFORCEMENT_OUTPUT)


DEPENDENT_ROUTES = {
    "fad": (assessment.fracture_batch, assessment.FAD_OUTPUT),
    "method_a": (assessment.fracture_method_a, assessment.METHOD_A_OUTPUT),
    "method_c": (assessment.fracture_method_c, assessment.J_OUTPUT),
    "hic_part7": (assessment.hic_groups, assessment.HIC_OUTPUT),
    "fatigue_sn": (assessment.fatigue_sn, assessment.FATIGUE_OUTPUT),
    "fatigue_screen": (assessment.fatigue_method_c_screen, assessment.FATIGUE_SCREEN_OUTPUT),
    "crack_growth": (assessment.fatigue_crack_growth, assessment.GROWTH_OUTPUT),
    "caliper": (assessment.dent_caliper, assessment.CALIPER_OUTPUT),
    "part12": (assessment.part12_dents, assessment.DENT_OUTPUT),
    "dressed_gouge": (assessment.part12_dressed_gouges, assessment.GOUGE_OUTPUT),
    "dent_fatigue": (assessment.dent_fatigue, assessment.DENT_FATIGUE_OUTPUT),
    "dent_1183": (assessment.dent_1183_restrained, assessment.DENT_1183_OUTPUT),
    "free_span": (assessment.free_span, assessment.SPAN_OUTPUT),
    "viv": (assessment.span_viv, assessment.VIV_OUTPUT),
    "fracture_library": (extensions.fracture_library_cases, extensions.FRACTURE_RESULTS),
    "axial_reference": (extensions.axial_cylinder_reference, extensions.AXIAL_REFERENCE_OUTPUT),
    "hic_circ": (extensions.hic_circumferential, extensions.HIC_CIRC_OUTPUT),
    "hydrogen_advanced": (extensions.hydrogen_advanced, extensions.HYDROGEN_OUTPUT),
    "method_c_screen_derived": (extensions.fatigue_method_c_derived, extensions.METHOD_C_DERIVED_OUTPUT),
    "growing_front": (extensions.fatigue_growing_front, extensions.FRONT_OUTPUT),
    "dent_shallow_unrestrained": (extensions.dent_shape_fatigue, extensions.DENT_SHAPE_RESULTS),
    "span_viv_modes": (extensions.span_viv_multimode, extensions.MULTIMODE_OUTPUT),
    "span_modal_history": (extensions.span_simultaneous_fatigue, extensions.SPAN_MODAL_CYCLES),
    "span_wave": (extensions.span_wave_response, extensions.WAVE_OUTPUT),
    "span_benchmark": (extensions.span_benchmark, extensions.VIV_BENCHMARK_OUTPUT),
}


def dependent_run(key, *inputs):
    try:
        method, columns = DEPENDENT_ROUTES[key]
        result = method(*inputs)
        basis = {}
        if key == "method_c":
            end, rows = result
            status = f"Highest load within the supplied history and evaluated limits is {end:.6g}."
            basis = dict(zip(("young_mpa", "poisson_ratio", "yield_mpa", "toughness_mpa_sqrt_m", "lr_cutoff",
                              "highest_load_within_evaluated_limits"), (*inputs[1:], end)))
        elif key == "free_span":
            rows = [result]
            status = result[-1]
            basis = dict(zip(("outside_diameter_m", "wall_m", "young_gpa", "effective_mass_kg_m", "load_n_m"), inputs[1:6]))
        elif key == "crack_growth":
            rows = result
            status = f"{rows[-1][-1]}. Final modeled crack depth {rows[-1][6]:.5g} mm."
        else:
            rows = result
            status = f"Calculated {len(rows):,} records."
        return status, rows[:250], csv_file(key, (*columns, *basis), [row + list(basis.values()) for row in rows])
    except (ValueError, OSError, csv.Error, OverflowError) as error:
        raise gr.Error(str(error)) from None


DEPENDENT_MODELS = {
    "cracked_plate": (assessment.abaqus_cracked_plate, "wallscope-cracked-plate.inp"),
    "span_beam": (assessment.abaqus_free_span, "wallscope-free-span.inp"),
    "advanced_crack": (assessment.abaqus_cracked_plate, "wallscope-advanced-cracked-plate.inp"),
}


def dependent_model_run(key, *inputs):
    try:
        generate, filename = DEPENDENT_MODELS[key]
        content, nodes, elements = generate(*inputs)
        target = Path(tempfile.mkdtemp(dir=TEMP.name)) / filename
        target.write_text(content, encoding="ascii")
        status = f"{nodes:,} nodes and {elements:,} structural elements."
        if key == "cracked_plate":
            reference = assessment.middle_crack_k(inputs[0], inputs[3], inputs[6])
            status += f" Elastic secant reference K I {reference:.5g} MPa√m."
        return status, str(target)
    except (ValueError, OSError, csv.Error, OverflowError) as error:
        raise gr.Error(str(error)) from None


def _dependent_table(key, label, columns, title, example="", extra=()):
    inputs = _assessment_table(label, columns, example)
    if key in ("fad", "method_a"):
        _fad_button(key, title, [inputs, *extra])
    else:
        _assessment_button(key, title, [inputs, *extra], DEPENDENT_ROUTES[key][1], dependent_run)


def _fad_button(key, title, inputs):
    def run(*values):
        status, rows, export = dependent_run(key, *values)
        plot = Figure(figsize=(6.6, 3.4), layout="constrained")
        axis = plot.subplots()
        if key == "method_c":
            axis.plot([row[5] for row in rows], [row[7] for row in rows], color=PALETTE, label="Solver-derived boundary")
            axis.axvline(values[-1], color=PALETTE, linestyle=":", alpha=.6, label="Load-ratio cutoff")
            x, y = [row[5] for row in rows], [row[6] for row in rows]
        else:
            cutoff_column = -5 if key == "fad" else -7
            cutoffs = sorted({row[cutoff_column] for row in rows})
            for i, cutoff in enumerate(cutoffs[:8]):
                stop = min(cutoff, math.sqrt(1/.14))
                lr = [stop * j / 100 for j in range(101)]
                axis.plot([*lr, stop], [*(assessment.fad_boundary(value, cutoff) for value in lr), 0],
                          alpha=.8, label=f"Cutoff {cutoff:g}" if i < 3 else None, color=PALETTE)
            x, y = [row[-4] for row in rows], [row[-3] for row in rows]
        axis.scatter(x, y, color="#9a4d25", s=18, label="Assessment points")
        axis.set(xlabel="Load ratio Lr", ylabel="Toughness ratio Kr", xlim=(0, None), ylim=(0, None))
        axis.legend(loc="best")
        return status, rows, export, plot

    button = gr.Button(title)
    status = gr.Textbox(label="Calculation result", interactive=False)
    rows = gr.Dataframe(headers=list(DEPENDENT_ROUTES[key][1]), interactive=False, label="Results (first 250 rows)")
    output = gr.File(label="Download calculation CSV", interactive=False)
    diagram = gr.Plot(label="Failure assessment diagram")
    button.click(run, inputs, [status, rows, output, diagram])


def _dependent_export(key, title, inputs):
    export = gr.Button(title)
    status = gr.Textbox(label="Model summary", interactive=False)
    deck = gr.File(label="Download Abaqus input deck", interactive=False)
    export.click(lambda *values: dependent_model_run(key, *values), inputs, [status, deck])


def build_dependent_assessment(key):
    if key == "fracture":
        with gr.Accordion("Part 9 failure assessment diagram", open=False):
            gr.Markdown("Supply verified primary and secondary stress intensities, plasticity interaction, "
                        "reference stress, toughness, and material cutoff. Keep stress and toughness units consistent.")
            _dependent_table("fad", "Assessment cases", assessment.FAD_COLUMNS, "Evaluate fracture FAD",
                             "Worked example,15.6131,27.2502,1.173925,16.929,38,53.5231,1.2")
        with gr.Accordion("Method A with qualified geometry coefficients", open=False):
            gr.Markdown("Supported geometry labels are " + ", ".join(assessment.FRACTURE_GEOMETRIES) +
                        ". Enter matched, independently determined influence coefficients for the selected crack-front "
                        "location. Enter zero for unused polynomial terms.")
            _dependent_table("method_a", "Geometry and stress polynomials", assessment.METHOD_A_COLUMNS,
                             "Evaluate Method A fracture points")
        with gr.Accordion("Method A from a crack geometry library", open=False):
            gr.Markdown("Use one series per component, crack-front location, and load basis. Supply a complete grid "
                        "of qualified Annex 9B/9C inputs over crack depth and half-length. In a KCSCCE2 deepest-point "
                        "series, leave G2–G4 blank to derive them from G0, G1 and Q.")
            library = _assessment_table("Qualified crack geometry library", extensions.FRACTURE_LIBRARY)
            _dependent_table("fracture_library", "Crack cases and stresses", extensions.FRACTURE_CASES,
                             "Evaluate crack cases from library", extra=[library])
        with gr.Accordion("Longitudinal cylinder crack reference stress", open=False):
            gr.Markdown("Pressure-only membrane branch of the Annex 9C RCSCLE1 net-section solution.")
            _dependent_table("axial_reference", "Inside surface crack dimensions and pressure", extensions.AXIAL_REFERENCE,
                             "Calculate reference stress")
        with gr.Accordion("Method C from elastic–plastic solver output", open=False):
            gr.Markdown("Use one converged crack-front history under proportional loading. Enter elastic K in "
                        "MPa√m, elastic–plastic J in N/mm and the reference stress in MPa.")
            history = _assessment_table("Solver history", assessment.J_COLUMNS)
            values = _assessment_numbers(("Young's modulus (MPa)", 200000), ("Poisson ratio", .3),
                ("Yield strength (MPa)", None), ("Material toughness (MPa√m)", None), ("FAD cutoff Lr", None))
            _fad_button("method_c", "Construct Method C FAD", [history, *values])
        with gr.Accordion("Elastic 3D middle-crack plate", open=False):
            values = _assessment_numbers(("Plate full width (mm)", 200), ("Plate full height (mm)", 350),
                ("Plate thickness (mm)", 20), ("Through crack half-length (mm)", 20), ("Young's modulus (MPa)", 200000),
                ("Poisson ratio", .3), ("Remote tensile stress (MPa)", 50), ("Mesh subdivisions", 1))
            _dependent_export("cracked_plate", "Export 3D cracked plate", values)
        with gr.Accordion("Abaqus edge and middle crack with plasticity", open=False):
            gr.Markdown("Export matching elastic and elastic–plastic models to obtain K and J histories. "
                        "An edge flaw length is measured from the plate edge.")
            values = _assessment_numbers(("Plate width (mm)", 200), ("Plate height (mm)", 350),
                ("Plate thickness (mm)", 20), ("Edge crack length or middle crack half-length (mm)", 20),
                ("Young's modulus (MPa)", 200000), ("Poisson ratio", .3), ("Remote tensile stress (MPa)", 190),
                ("Mesh subdivisions", 1))
            geometry = gr.Dropdown(["Single edge crack", "Middle crack"], value="Single edge crack", label="Crack geometry")
            plastic = gr.Textbox(label="Optional true stress and plastic strain curve",
                                 placeholder=",".join(assessment.PLASTIC_CURVE), lines=4)
            _dependent_export("advanced_crack", "Export cracked plate model", [*values, geometry, plastic])
    elif key == "hic":
        with gr.Accordion("Part 7 HIC groups and Part 9 assessment", open=False):
            gr.Markdown("Use one unwrapped inspection coordinate system. Measure depths from the future inside "
                        "surface. For each triggered group, supply the governing Part 9 point in each direction.")
            data = _assessment_table("HIC inspection boxes", assessment.HIC_COLUMNS)
            values = _assessment_numbers(("Future wall (mm)", None), ("Future inside diameter (mm)", None),
                ("Verified HIC damage factor", None), ("Verified base MAWP", None), ("Required RSF", .9))
            charging = gr.Checkbox(label="Equipment remains in hydrogen service", value=True)
            fracture = gr.Textbox(label="Part 9 cases (optional). Use the reported group ID with -axial or -circ.",
                                  placeholder=",".join(assessment.FAD_COLUMNS), lines=4)
            limits = _assessment_numbers(("Verified Part 5 circumferential pressure limit", None),
                                          ("Qualified interaction distance, in wall thicknesses", 8))
            controlled = gr.Checkbox(label="Confirm further hydrogen damage has been prevented or limited")
            _assessment_button("hic_part7", "Group and assess HIC", [data, *values, charging, fracture, *limits, controlled],
                               assessment.HIC_OUTPUT, dependent_run)
        with gr.Accordion("Automated HIC circumferential check", open=False):
            gr.Markdown("Uses the inspection boxes and assessment inputs above. Supply the qualified pressure design "
                        "basis and Part 5 joint efficiencies. The pipe route uses the applicable B31.3 Y coefficient.")
            basis = _assessment_numbers(("Allowable stress (MPa)", None), ("Longitudinal efficiency", 1),
                                        ("Circumferential efficiency", 1))
            component = gr.Dropdown(["Vessel", "Piping"], value="Vessel", label="Component")
            pipe_y = gr.Number(label="B31.3 Y coefficient for piping")
            _assessment_button("hic_circ", "Calculate circumferential limits by group",
                [data, *values, charging, fracture, limits[1], controlled, *basis, component, pipe_y],
                extensions.HIC_CIRC_OUTPUT, dependent_run)
        with gr.Accordion("SOHIC, blisters and through-wall indications", open=False):
            gr.Markdown("This route identifies interacting damage, checks supplied fracture points, and evaluates an "
                        "equivalent thin area for eligible isolated, uncracked, vented blisters.")
            typed = _assessment_table("Typed inspection indications", extensions.HYDROGEN_INDICATIONS)
            blister = gr.Textbox(label="Blister measurements and qualification (if applicable)",
                                 placeholder=",".join(extensions.HYDROGEN_GEOMETRY), lines=4)
            cases = gr.Textbox(label="Optional fracture cases by indication and direction",
                               placeholder=",".join(assessment.FAD_COLUMNS), lines=4)
            advanced = _assessment_numbers(("Future wall (mm)", None), ("Future inside diameter (mm)", None),
                ("Base MAWP (MPa)", None), ("Vessel allowable stress (MPa)", None), ("Required RSF", .9),
                ("Qualified interaction spacing (mm)", None))
            mitigated = gr.Checkbox(label="Further hydrogen damage is prevented or limited")
            reference = gr.Textbox(label="Part 9 load and toughness basis")
            _assessment_button("hydrogen_advanced", "Evaluate advanced hydrogen damage",
                [typed, blister, cases, *advanced, mitigated, reference], extensions.HYDROGEN_OUTPUT, dependent_run)
    elif key == "fatigue":
        with gr.Accordion("Stress–life fatigue batch", open=False):
            sn = _assessment_table("Qualified S–N curve, stress ranges in MPa", assessment.SN_COLUMNS)
            _dependent_table("fatigue_sn", "Asset and load blocks", assessment.FATIGUE_COLUMNS,
                             "Calculate batch fatigue damage", extra=[sn])
        with gr.Accordion("Method C screening inputs", open=False):
            gr.Markdown("Enter one component per assessment. Provide the independently established limits for " +
                        ", ".join(assessment.FATIGUE_SCREEN_CATEGORIES) + ".")
            _dependent_table("fatigue_screen", "Loading and verified limits", assessment.FATIGUE_SCREEN_COLUMNS,
                             "Check fatigue screening limits")
        with gr.Accordion("Method C screening from a material curve", open=False):
            gr.Markdown("Enter a material fatigue curve versus alternating stress in MPa. Full pressure cycles use "
                        "the allowable membrane stress. Other categories use their verified equivalent stress basis and range limit.")
            loads = _assessment_table("Screening load categories", extensions.METHOD_C_LOADS)
            curve = _assessment_table("Alternating stress (MPa) and cycles", assessment.SN_COLUMNS)
            allowable = gr.Number(label="Allowable membrane stress (MPa)")
            _assessment_button("method_c_screen_derived", "Derive Method C cycle limits", [loads, curve, allowable],
                               extensions.METHOD_C_DERIVED_OUTPUT, dependent_run)
        with gr.Accordion("Paris crack growth with FAD checks", open=False):
            gr.Markdown("Use a geometry factor and reference multiplier qualified across the entered crack-size "
                        "range. The Paris coefficient returns growth in metres per cycle.")
            blocks = _assessment_table("Ordered tensile load history", assessment.GROWTH_COLUMNS)
            values = _assessment_numbers(("Initial crack depth (mm)", None), ("Maximum qualified crack depth (mm)", None),
                ("Qualified geometry factor", None), ("Qualified reference stress multiplier", None),
                ("Paris coefficient", None), ("Paris exponent", None), ("Threshold ΔK (MPa√m)", None),
                ("Yield strength (MPa)", None), ("Toughness (MPa√m)", None), ("FAD cutoff Lr", None),
                ("Constant residual K (MPa√m)", 0))
            _assessment_button("crack_growth", "Integrate crack growth", [blocks, *values],
                               assessment.GROWTH_OUTPUT, dependent_run)
        with gr.Accordion("Growth in crack depth and half-length", open=False):
            gr.Markdown("Supply a complete crack-front grid of opening stress-intensity and reference-stress factors. "
                        "The calculation stops at a fracture or qualified grid limit.")
            history = _assessment_table("Ordered tensile stress blocks", assessment.GROWTH_COLUMNS)
            grid = _assessment_table("Growth geometry grid", extensions.FRONT_NODES)
            basis = _assessment_numbers(("Initial depth (mm)", None), ("Initial half-length (mm)", None),
                ("Depth Paris coefficient (m/cycle)", None), ("Surface Paris coefficient (m/cycle)", None),
                ("Paris exponent", None), ("Threshold ΔK (MPa√m)", 0), ("Yield strength (MPa)", None),
                ("Toughness (MPa√m)", None), ("FAD cutoff Lr", None))
            _assessment_button("growing_front", "Grow the crack front", [history, grid, *basis],
                               extensions.FRONT_OUTPUT, dependent_run)
    elif key == "dent":
        with gr.Accordion("Caliper geometry and bending strains", open=False):
            gr.Markdown("Use a complete evenly spaced radial grid. Bending strain is reconstructed at interior axial "
                        "stations. Assessment strain limits require the applicable API 1183 basis.")
            grid = _assessment_table("Caliper grid", assessment.CALIPER_COLUMNS)
            values = _assessment_numbers(("Sound outside radius (mm)", None), ("Future wall (mm)", None))
            _assessment_button("caliper", "Reconstruct caliper geometry", [grid, *values],
                               assessment.CALIPER_OUTPUT, dependent_run)
        with gr.Accordion("Part 12 plain dent or dent with dressed longitudinal gouge", open=False):
            qualified = gr.Checkbox(label="Confirm isolated smooth dent, eligible straight pipe, and absence of cracks")
            _dependent_table("part12", "Part 12 input cases (mm, MPa, J)", assessment.DENT_COLUMNS,
                             "Screen dent and gouge pressure", extra=[qualified])
        with gr.Accordion("Isolated dressed gouge", open=False):
            qualified = gr.Checkbox(label="Confirm a dressed isolated groove and absence of crack-like damage")
            _dependent_table("dressed_gouge", "Verified effective longitudinal and circumferential dimensions (mm)",
                             assessment.GOUGE_COLUMNS, "Assess dressed gouge", extra=[qualified])
        with gr.Accordion("Part 12 dent fatigue", open=False):
            _dependent_table("dent_fatigue", "Pressure stress ranges and qualified dent factors",
                             assessment.DENT_FATIGUE_COLUMNS, "Calculate dent fatigue life")
        with gr.Accordion("API 1183 deep restrained plain-dent fatigue", open=False):
            gr.Markdown("Supply all four quadrants from a plain, single-peak dent and the qualified Annex F "
                        "coefficients for each pressure cycle. Enter the coefficient A as its base-10 logarithm.")
            quadrants = _assessment_table("Dent profile dimensions", assessment.DENT_QUADRANTS)
            spectrum = _assessment_table("Pressure spectrum and qualified coefficients", assessment.DENT_SPECTRUM)
            values = _assessment_numbers(("Outside diameter (mm)", None), ("Wall thickness (mm)", None),
                ("Dent depth (mm)", None), ("SMYS (MPa)", None))
            _assessment_button("dent_1183", "Calculate four-quadrant dent fatigue", [quadrants, spectrum, *values],
                               assessment.DENT_1183_OUTPUT, dependent_run)
        with gr.Accordion("API 1183 shallow restrained and unrestrained dent fatigue", open=False):
            gr.Markdown("Use pressure-bin Annex F coefficients and, for unrestrained dents, matching Annex G factors. "
                        "Enter one row for each relevant restraint class in the transition band.")
            quadrants = _assessment_table("Four profile quadrants", extensions.DENT_SHAPE_COLUMNS)
            bins = _assessment_table("Qualified pressure bins and coefficient sources", extensions.DENT_SHAPE_LOADS)
            basis = _assessment_numbers(("Outside diameter (mm)", None), ("Wall thickness (mm)", None),
                ("Total dent deformation (mm)", None), ("SMYS (MPa)", None), ("Measurement pressure fraction of PSMYS", None))
            qualified = gr.Checkbox(label="Confirm a qualified plain single-peak dent and matching coefficient sources")
            _assessment_button("dent_shallow_unrestrained", "Calculate shallow or unrestrained dent fatigue",
                               [quadrants, bins, *basis, qualified], extensions.DENT_SHAPE_RESULTS, dependent_run)


def build_free_span_tab():
    with gr.Tab("Pipeline free span", id="free-span"):
        gr.Markdown("### Pipeline free span\n\nUse the pinned beam calculation for an isolated straight span. "
                    "The optional seabed deck uses bilateral linear shoulder springs.")
        length, diameter, wall, modulus, mass, load, compression = _assessment_numbers(("Clear span (m)", 24),
            ("Outside diameter (m)", .508), ("Wall thickness (m)", .02), ("Young's modulus (GPa)", 207),
            ("Effective mass (kg/m)", 350), ("Uniform downward load (N/m)", 1200),
            ("Effective compression (N, negative for tension)", 0))
        values = [length, diameter, wall, modulus, mass, load, compression]
        _assessment_button("free_span", "Calculate static response and modes", values, assessment.SPAN_OUTPUT, dependent_run)
        with gr.Accordion("Vortex-induced vibration and stress–life fatigue", open=False):
            gr.Markdown("Supply an applicable amplitude response curve and S–N curve for the selected mode and "
                        "steady perpendicular current.")
            blocks = _assessment_table("Current exposure blocks", assessment.VIV_COLUMNS)
            response = _assessment_table("VIV response curve", assessment.VIV_CURVE)
            sn = _assessment_table("Qualified S–N curve", assessment.SN_COLUMNS)
            mode = gr.Radio([1, 2, 3], value=1, label="Selected bending mode")
            _assessment_button("viv", "Calculate VIV fatigue damage",
                               [blocks, response, sn, length, diameter, wall, modulus, mass, compression, mode],
                               assessment.VIV_OUTPUT, dependent_run)
        with gr.Accordion("Abaqus free span with optional seabed shoulders", open=False):
            mesh = _assessment_numbers(("Span elements", 48), ("Each shoulder length (m)", 0),
                                       ("Linear seabed stiffness per length (N/m²)", 0))
            support = gr.Dropdown(["Bilateral", "Compression only"], value="Bilateral", label="Shoulder reaction")
            offset = gr.Number(value=0, label="Initial compression-only embedment (m)")
            uplift = gr.Number(value=0, label="Optional uniform uplift step (N/m)")
            _dependent_export("span_beam", "Export Abaqus pipe–seabed model", [*values, *mesh, support, offset, uplift])
        with gr.Accordion("Multimode VIV fatigue", open=False):
            gr.Markdown("Supply qualified mode amplitudes and non-overlapping modal exposure fractions for each current block.")
            modes = _assessment_table("Modal exposure blocks", extensions.MULTIMODE_BLOCKS)
            curves = _assessment_table("Mode-specific response curves", extensions.MODAL_CURVE)
            _assessment_button("span_viv_modes", "Calculate station-by-station VIV fatigue",
                [modes, curves, sn, length, diameter, wall, modulus, mass, compression], extensions.MULTIMODE_OUTPUT, dependent_run)
        with gr.Accordion("Simultaneous in-plane modal fatigue", open=False):
            gr.Markdown("Supply time-aligned signed modal displacements from a response analysis or measurements. "
                        "The calculation combines modal stress before rainflow counting at the specified station.")
            history = _assessment_table("Time-aligned modal displacements", extensions.SPAN_MODAL_HISTORY)
            station, repeats = _assessment_numbers(("Station as fraction of span", .5), ("Representative repetitions", 1))
            _assessment_button("span_modal_history", "Count cycles from combined modal stress",
                [history, sn, length, diameter, modulus, station, repeats], extensions.SPAN_MODAL_CYCLES, dependent_run)
        with gr.Accordion("Direct regular-wave response", open=False):
            gr.Markdown("Uses the first harmonic of uniform Morison loading and phase-consistent bending mode sums. "
                        "Enter collinear current and near-pipe regular-wave velocity amplitude.")
            waves = _assessment_table("Direct-wave blocks", extensions.WAVE_BLOCKS)
            count = gr.Number(value=5, precision=0, label="Highest mode to include")
            _assessment_button("span_wave", "Calculate wave response and fatigue", [waves, sn, length, diameter, wall,
                               modulus, mass, compression, count], extensions.WAVE_OUTPUT, dependent_run)
        with gr.Accordion("Compare VIV predictions with measured data", open=False):
            _dependent_table("span_benchmark", "Matched cases with measurements, predictions and references",
                             extensions.VIV_BENCHMARK, "Compare to measured response")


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
    directory = Path(__file__).parent
    with gr.Blocks(title="WallScope | Local integrity workbench", theme=gr.themes.Soft(primary_hue="teal"),
                   css_paths=directory / "workbench.css", analytics_enabled=False, delete_cache=(3600, 3600)) as app:
        with gr.Row(elem_classes="scope-masthead"):
            gr.HTML('<div class="scope-brand"><span class="scope-brand-mark" aria-hidden="true"></span>WallScope</div>',
                    elem_classes="scope-brand-block", padding=False)
            catalogue = gr.Button("Assessments", elem_classes="scope-nav")
            coverage = gr.Button("Coverage", elem_classes="scope-nav")
        with gr.Tabs(selected="home", elem_id="scope-workspace") as tabs:
            with gr.Tab("Assessment library", id="home", elem_id="scope-home"):
                build_catalogue(tabs)
            with gr.Tab("Thickness & corrosion", id="grid"):
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### Thickness grid")
                        file = gr.File(label="Open CSV or TSV", file_types=[".csv", ".tsv"], type="filepath")
                        grid = gr.Textbox(label="Headerless grid", lines=6, value=GRID_EXAMPLE)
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
                            build_independent_assessment(key, file, data)
                            build_dependent_assessment(key)
                        with gr.Column(scale=2):
                            status = gr.Markdown()
                            plot = gr.Plot(label="Results plot")
                            table = gr.Dataframe(headers=list(spec.outputs), interactive=False, label="Results (first 250 rows)")
                    run.click(workflow_handler(key), [file, data], [status, table, plot, export])
            build_free_span_tab()
            with gr.Tab("Assessment coverage", id="scope"):
                coverage_text = (directory / "COVERAGE.md").read_text(encoding="utf-8")
                gr.Markdown(coverage_text.replace("[checklist](CHECKLIST.md)", "implementation checklist"))
                gr.DownloadButton("Download implementation checklist", str(directory / "CHECKLIST.md"))
        navigate(catalogue, tabs, "home")
        navigate(coverage, tabs, "scope")
        gr.Markdown("Use the outputs for inspection review. Engineering acceptance and continued-service decisions require a validated assessment.",
                    elem_id="scope-footer")
    return app


if __name__ == "__main__":
    build().launch(server_name="127.0.0.1", server_port=7860, share=False, inbrowser=True, show_error=False,
                   max_file_size="10mb")

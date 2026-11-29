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

from engine import DIRECTIONS, WORKFLOWS, grid_analysis, number, review, tank_assessment, tank_course_calculation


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
PROJECTIONS = ["Course", "Position", "Earlier year", "Projection base year", "Earlier raw (mm)", "Latest (mm)",
               "Pair status", "Paired loss rate (mm/yr)", "Saved required (mm)", "Margin (mm)",
               "What-if years from base year", "Calculation status", "Threshold source", "Equipment check",
               "Earlier-zero policy"]
COURSE_DESIGN = ["Course", "Design equipment number", "Design equipment name", "Liquid level basis",
                 "Liquid level (mm)", "Course base (mm)", "Product head (mm)", "Diameter (mm)", "Specific gravity",
                 "Yield (MPa)", "Tensile (MPa)", "Joint efficiency", "Allowable stress (MPa)", "Structural minimum (mm)",
                 "Added allowance (mm)", "With allowance (mm)", "Saved with allowance (mm)", "Difference (mm)",
                 "Load case", "Equipment check"]
COURSE_INTERVALS = [*PROJECTIONS[:8], "Structural minimum (mm)", "Margin (mm)", "Years to structural minimum",
                    "External visual scenario (yr)", "Shell UT scenario (yr)", "Calculation status", "Equipment check",
                    "Earlier-zero policy"]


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


def tank_run(path, zeros):
    try:
        history, matrix, summary, projections, basis = tank_assessment(path, zeros)
        paired = sum(row[-1] == "Paired" for row in history)
        pending = sum(row[-1] == "Earlier zero requires review" for row in history)
        status = f"**{history[0][2]} → {history[0][3]}** · {paired} paired locations"
        if pending:
            status += f" · {pending} earlier zeros require review"
        estimated = sum(row[10] is not None for row in projections)
        status += (f"  \n**What-if projection from {history[0][3]}** · {estimated} of {len(projections)} locations "
                   f"have a time to threshold. {basis}.")
        return (status, heatmap(matrix, "Latest thickness (mm)", DIRECTIONS, ["Course 1", "Course 2", "Course 3"]),
                summary, history, csv_file("tank-course-summary", SUMMARY, summary), csv_file("tank-survey-history", HISTORY, history),
                projections, csv_file("tank-projections", PROJECTIONS, projections))
    except (ValueError, OSError, BadZipFile, ParseError, KeyError, IndexError) as error:
        raise gr.Error(str(error)) from None


def course_run(path, zeros, level):
    try:
        design, intervals, basis = tank_course_calculation(path, zeros, level)
        return (basis, design, intervals, csv_file("tank-course-design", COURSE_DESIGN, design),
                csv_file("tank-location-intervals", COURSE_INTERVALS, intervals))
    except (ValueError, OSError, BadZipFile, ParseError, KeyError, IndexError) as error:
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


def build(tank_file=None):
    with gr.Blocks(title="WallScope | Local integrity workbench", theme=gr.themes.Soft(primary_hue="teal"),
                   css=CSS, analytics_enabled=False, delete_cache=(3600, 3600)) as app:
        gr.HTML('<div class="scope-header"><h1>WallScope</h1><p>Local inspection and engineering workbench</p></div>')
        with gr.Tabs(selected="tank" if tank_file else "grid"):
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
                        gr.Markdown("### Compare tank shell inspections\n\nImport the **Template API 650 - 653 Tank Shell Evaluation** workbook. The importer reads the two compass surveys from the Remaining Life sheet.")
                        book = gr.File(label="Tank shell workbook", value=tank_file, file_types=[".xlsx"], type="filepath")
                        zero = gr.Radio(ZERO_OPTIONS, value=ZERO_OPTIONS[0], label="How should earlier zero readings be handled?")
                        run = gr.Button("Compare surveys", variant="primary")
                        summary_file = gr.File(label="Download course summary", interactive=False)
                        history_file = gr.File(label="Download inspection history", interactive=False)
                        projection_file = gr.File(label="Download projection report (CSV)", interactive=False)
                    with gr.Column(scale=2):
                        status = gr.Markdown()
                        plot = gr.Plot(label="Latest inspection")
                        with gr.Tabs():
                            with gr.Tab("Course summary"):
                                summary = gr.Dataframe(headers=SUMMARY, interactive=False)
                            with gr.Tab("Whole-course calculation"):
                                gr.Markdown("Existing welded shell, product hydrostatic load, up to 200 ft diameter. "
                                            "Blank liquid level uses the sum of the modeled course heights. "
                                            "Compare the structural minimum and added allowance with the saved design result.")
                                level = gr.Number(value=None, label="Maximum liquid level above tank bottom (mm, optional)")
                                calculate = gr.Button("Calculate whole-course thickness")
                                identity = gr.Textbox(label="Survey and design equipment check", interactive=False)
                                design = gr.Dataframe(headers=COURSE_DESIGN, interactive=False, label="Course design")
                                design_file = gr.File(label="Download course design CSV", interactive=False)
                                gr.Markdown("Location intervals assume a constant positive paired loss rate. "
                                            "Matching equipment identifiers are required to combine the two sheets. "
                                            "A tank-wide inspection schedule requires a separately verified governing basis.")
                                intervals = gr.Dataframe(headers=COURSE_INTERVALS, interactive=False, label="Location scenarios")
                                intervals_file = gr.File(label="Download location scenarios CSV", interactive=False)
                                calculate.click(course_run, [book, zero, level],
                                                [identity, design, intervals, design_file, intervals_file])
                            with gr.Tab("Location history"):
                                history = gr.Dataframe(headers=HISTORY, interactive=False)
                            with gr.Tab("Time to required thickness"):
                                gr.Markdown("What-if years from the latest survey assume the same local loss rate continues. "
                                            "Required thicknesses come from the workbook's saved course limits. "
                                            "Confirm the equipment and design basis before using the estimates.")
                                projections = gr.Dataframe(headers=PROJECTIONS, interactive=False)
                outputs = [status, plot, summary, history, summary_file, history_file, projections, projection_file]
                run.click(tank_run, [book, zero], outputs)
                if tank_file:
                    app.load(tank_run, [book, zero], outputs, api_name=False)
            for key, spec in WORKFLOWS.items():
                with gr.Tab(spec.tab, id=key):
                    with gr.Row():
                        with gr.Column(scale=1):
                            gr.Markdown(f"### {spec.title}\n\n{spec.description}")
                            file = gr.File(label="Open CSV or TSV", file_types=[".csv", ".tsv"], type="filepath")
                            data = gr.Textbox(label="Input table", lines=7, value=",".join(spec.columns) + "\n" + spec.sample)
                            run = gr.Button("Calculate", variant="primary")
                            export = gr.File(label="Download full results CSV", interactive=False)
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
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tank-workbook", help="Open the Tank shell tab with this local template workbook.")
    args = parser.parse_args()
    build(args.tank_workbook).launch(server_name="127.0.0.1", server_port=7860, share=False, inbrowser=True, show_error=False,
                   max_file_size="10mb")

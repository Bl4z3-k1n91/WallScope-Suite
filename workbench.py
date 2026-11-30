"""Assessment catalogue and navigation for the local Gradio interface."""

from html import escape

import gradio as gr


GRID_EXAMPLE = "12,11.8,11.7,12\n11.9,10,8.5,11.5\n12,,9.7,11.8"
PART6_VALIDATION = (
    "The Level 3 model underpredicted local hoop strain by 30.6–35.1% in the single-surface DNV test. "
    "Physical validation of opposing-pit collapse remains open."
)

# Tab ID, category, method, title, and the inspection input or decision that starts the workflow.
ASSESSMENTS = (
    ("grid", "Metal loss & inspection", "Inspection grid", "Thickness map",
     "Find the minimum reading and plot axial or circumferential profiles from a thickness grid."),
    ("tank", "Metal loss & inspection", "API 650 / 653", "Tank shell",
     "Compare survey workbooks by shell course and compass position to estimate remaining life."),
    ("b31g", "Metal loss & inspection", "ASME B31G", "Pipeline corrosion",
     "Assess one metal-loss flaw, look up allowable length, or group interacting ILI anomalies."),
    ("api579-part5", "Metal loss & inspection", "API 579 · Part 5", "Local metal loss",
     "Evaluate a local thin area or calculate pressure limits from section loads."),
    ("api579-part6", "Metal loss & inspection", "API 579 · Part 6", "Pitting assessment",
     "Screen measured pits, evaluate pit couples, or export a registered depth-grid model."),
    ("pitting", "Metal loss & inspection", "Inspection review", "Pit inventory",
     "Review individual pit measurements before a code-based assessment."),
    ("brittle", "Fracture & service damage", "API 579 · Part 3", "Brittle fracture",
     "Check a pressure–temperature envelope, toughness, or weld residual stress."),
    ("hic", "Fracture & service damage", "API 579 · Part 7", "Hydrogen damage",
     "Group HIC and SOHIC indications and assess the supported routes."),
    ("fracture", "Fracture & service damage", "API 579 · Part 9", "Crack-like flaws",
     "Evaluate the failure assessment diagram, geometry coefficients, or solver histories."),
    ("creep", "Fracture & service damage", "API 579 · Part 10", "Creep",
     "Screen a temperature excursion or sum rupture damage from a stress history."),
    ("fire", "Fracture & service damage", "API 579 · Part 11", "Fire damage",
     "Use hardness measurements to check material strength and pressure capacity."),
    ("fatigue", "Fracture & service damage", "API 579 · Part 14", "Fatigue",
     "Calculate stress–life damage or integrate fatigue crack growth."),
    ("roundness", "Geometry & loading", "API 579 · Part 8", "Out-of-roundness",
     "Reconstruct a radius survey and calculate the cylindrical shell response."),
    ("dent", "Geometry & loading", "API 579 · Part 12", "Dents and gouges",
     "Assess caliper profiles, gouge dimensions, or dent fatigue under pressure cycles."),
    ("bulge", "Geometry & loading", "Shell model", "Bulges and nozzles",
     "Review local radial changes or export a shell model with bulges and radial nozzles."),
    ("free-span", "Geometry & loading", "Pipeline response", "Pipeline free span",
     "Calculate beam modes, vortex-induced vibration, wave fatigue, or seabed response."),
)
CATEGORIES = ("All assessments", *dict.fromkeys(category for _, category, *_ in ASSESSMENTS))


def assessment_matches(category, query):
    terms = (query or "").casefold().split()
    matches = []
    for tab, family, method, title, detail in ASSESSMENTS:
        searchable = " ".join((tab, family, method, title, detail)).casefold()
        matches.append(category in (CATEGORIES[0], family) and all(term in searchable for term in terms))
    return matches


def _preview():
    cells = []
    for row in GRID_EXAMPLE.splitlines():
        for value in row.split(","):
            if not value:
                cells.append('<span class="demo-cell demo-missing" aria-label="Missing reading">–</span>')
                continue
            thickness = float(value)
            color = ("minimum" if thickness < 9 else "low" if thickness < 10 else
                     "medium" if thickness < 11 else "sound")
            cells.append(f'<span class="demo-cell demo-{color}">{thickness:.1f}</span>')
    return ('<figure class="scope-preview"><figcaption><strong>Thickness map</strong><span>Example · mm</span></figcaption>'
            '<div class="demo-grid" aria-label="Example thickness readings in millimetres">'
            + "".join(cells) + '</div><p><span class="demo-marker"></span> Minimum reading <strong>8.5 mm</strong></p></figure>')


def navigate(button, tabs, destination):
    button.click(lambda: gr.Tabs(selected=destination), outputs=tabs, queue=False,
                 js="() => { window.scrollTo(0, 0); return []; }", show_progress="hidden", api_name=False)


def build_catalogue(tabs):
    with gr.Group(elem_classes="scope-hero"):
        with gr.Row(elem_classes="scope-hero-row"):
            with gr.Column(scale=3, min_width=260, elem_classes="scope-hero-copy"):
                gr.HTML('<h1>Inspection workbench</h1><p>Choose an assessment for your tank, piping, or pressure vessel inspection.</p>',
                        padding=False)
                preview = gr.Button("Open thickness example", variant="primary", elem_classes="scope-hero-button")
            with gr.Column(scale=2, min_width=245, elem_classes="scope-preview-column"):
                gr.HTML(_preview(), padding=False)
        navigate(preview, tabs, "grid")

    gr.HTML('<h2>Assessment library</h2>', elem_classes="scope-library-heading", padding=False)
    with gr.Row(elem_classes="scope-filters"):
        search = gr.Textbox(value="", label="Search assessments", placeholder="Search by flaw, asset, or standard", lines=1,
                            scale=2, elem_id="scope-search")
        category = gr.Dropdown(CATEGORIES, value=CATEGORIES[0], label="Category", interactive=True,
                               scale=1, elem_id="scope-category")
    empty = gr.Markdown("No assessments match. Try a different search or category.", visible=False,
                        elem_classes="scope-empty")
    cards = []
    with gr.Column(elem_classes="scope-card-grid"):
        for tab, _, method, title, detail in ASSESSMENTS:
            with gr.Group(elem_classes="scope-card", elem_id=f"assessment-{tab}") as card:
                flag = ('<p class="scope-validation-tag">Level 3 physical validation open</p>'
                        if tab == "api579-part6" else "")
                gr.HTML(f'<p class="scope-card-method">{escape(method)}</p><h3>{escape(title)}</h3>'
                        f'<p class="scope-card-detail">{escape(detail)}</p>{flag}', padding=False)
                launch = gr.Button(f"Open {title.lower()}", elem_classes="scope-card-button")
            cards.append(card)
            navigate(launch, tabs, tab)

    def filter_catalogue(selected, query):
        matches = assessment_matches(selected, query)
        return [*(gr.update(visible=match) for match in matches), gr.update(visible=not any(matches))]

    for control in (search, category):
        control.input(filter_catalogue, inputs=[category, search], outputs=[*cards, empty],
                      queue=False, trigger_mode="always_last", show_progress="hidden", api_name=False)

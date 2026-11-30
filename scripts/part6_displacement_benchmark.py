"""Cross-check a symmetric Part 6 Riks model with displacement-controlled C3D8I elements."""

import argparse
import csv
import math
import re
from collections import defaultdict
from pathlib import Path


def unit_pressure_forces(nodes, face, scale, forces):
    """Integrate consistent nodal loads on a quadrilateral at unit pressure."""
    signs = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    points = [nodes[node] for node in face]
    gauss = 1 / math.sqrt(3)
    for xi in (-gauss, gauss):
        for eta in (-gauss, gauss):
            shape = [(1 + s * xi) * (1 + t * eta) / 4 for s, t in signs]
            a = [sum(s * (1 + t*eta) * x / 4 for (s, t), x in zip(signs, axis)) for axis in zip(*points)]
            b = [sum(t * (1 + s*xi) * x / 4 for (s, t), x in zip(signs, axis)) for axis in zip(*points)]
            normal = (a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0])
            for node, weight in zip(face, shape):
                for dof, traction in enumerate(normal, 1):
                    forces[node, dof] += scale * weight * traction


def generate(source, target, formulation="C3D8I", control_displacement=.12):
    deck = source.read_text(encoding="ascii")
    if "*Equation\n2\nGAUGE_0" not in deck:
        raise ValueError("Use a symmetric WallScope pressure deck.")
    nodes = {}
    for row in deck.split("*Node\n")[1].split("*Element", 1)[0].splitlines():
        node, *point = row.split(",")
        nodes[int(node)] = tuple(map(float, point))
    elements = {}
    for row in deck.split("*Element, type=C3D8, elset=WALL\n")[1].split("*Elset", 1)[0].splitlines():
        element, *nodes_in_element = map(int, row.split(","))
        elements[element] = nodes_in_element

    pressure = float(re.search(r"CYLINDER\.BORE, P, ([^\n]+)", deck)[1])
    end_factor = -float(re.search(r"CYLINDER\.END_B, P, ([^\n]+)", deck)[1]) / pressure
    forces = defaultdict(float)
    for surface, indices, scale in (("BORE", (0, 3, 7, 4), 1.), ("END_B", (4, 5, 6, 7), end_factor)):
        ids = deck.split(f"*Elset, elset={surface}_ELEMENTS\n")[1].split("*Surface", 1)[0]
        for element in re.findall(r"\d+", ids):
            face = [elements[int(element)][i] for i in indices]
            unit_pressure_forces(nodes, face, scale, forces)

    # Fix tangential symmetry, the axial symmetry plane, and combine the
    # dependent x gauge motion into its independent opposing gauge motion.
    gauge_0, gauge_180 = (int(re.search(rf"nset=GAUGE_{angle}, instance=CYLINDER\n(\d+)", deck)[1]) for angle in (0, 180))
    forces[gauge_180, 1] -= forces.pop((gauge_0, 1), 0.)
    first_plane = min(point[2] for point in nodes.values())
    free = [(node, dof, force) for (node, dof), force in forces.items() if abs(force) > 1e-10
            and not (dof == 2 and abs(nodes[node][1]) < 1e-10 or dof == 3 and nodes[node][2] == first_plane)]
    # Abaqus eliminates the first equation term. Use a loaded DOF that the gauge equation does not use.
    free.sort(key=lambda term: (term[0] != gauge_180, abs(term[2])), reverse=True)
    force_scale = math.fsum(abs(force) for _, _, force in free)
    terms = [f"CYLINDER.{node}, {dof}, {force / force_scale:.17g}" for node, dof, force in free]
    terms.append("CONTROL, 1, -1.")
    equation = ["*Equation", str(len(terms)), *(", ".join(terms[i:i+4]) for i in range(0, len(terms), 4))]
    control = ["*Node, nset=CONTROL", "1, 0., 0., 0.", *equation]
    prefix = deck.split("*Step, name=LIMIT_LOAD", 1)[0].replace("type=C3D8,", f"type={formulation},")
    prefix = prefix.replace("*End Assembly", "\n".join([*control, "*End Assembly"]))
    target.write_text(prefix + f"""** Pressure scale for RF1: {force_scale:.17g}
*Step, name=WORK_CONTROL, nlgeom=NO, inc=400
*Static
.005, 1., 1e-8, .01
*Boundary
CONTROL, 1, 1, {control_displacement:.17g}
*Output, history, frequency=1
*Node Output, nset=CONTROL
RF1
*Node Output, nset=RADIAL_MONITOR
U1
*End Step
""", encoding="ascii")


def extract(odb_path, output):
    from odbAccess import openOdb

    deck = odb_path.with_suffix(".inp").read_text(encoding="ascii")
    force_scale = float(re.search(r"Pressure scale for RF1: ([^\n]+)", deck)[1])
    odb = openOdb(str(odb_path), readOnly=True)
    try:
        fields = [region.historyOutputs for region in odb.steps["WORK_CONTROL"].historyRegions.values()]
        reaction, = (dict(outputs["RF1"].data) for outputs in fields if "RF1" in outputs)
        displacement, = (dict(outputs["U1"].data) for outputs in fields if "U1" in outputs)
        if not reaction or max(reaction) != 1. or reaction.keys() != displacement.keys():
            raise ValueError("Supply a completed work-control result with matched reaction and radial displacement increments.")
        with output.open("x", newline="", encoding="ascii") as handle:
            writer = csv.writer(handle)
            writer.writerow(("radial_displacement", "pressure"))
            writer.writerows((displacement[t], force / force_scale) for t, force in reaction.items())
    finally:
        odb.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--read", action="store_true")
    parser.add_argument("--element", choices=("C3D8I", "C3D8"), default="C3D8I")
    parser.add_argument("--control-displacement", type=float, default=.12)
    args = parser.parse_args()
    if args.read:
        extract(args.source, args.output)
    else:
        if not math.isfinite(args.control_displacement) or args.control_displacement <= 0:
            parser.error("the final generalized displacement must be positive")
        generate(args.source, args.output, args.element, args.control_displacement)

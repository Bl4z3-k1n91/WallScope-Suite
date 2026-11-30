"""Run and read the initial-loading comparison with DNV 96-3393 Test 1."""

import argparse
import csv
import math
from pathlib import Path


OUTER_RADIUS = 162.
WALL = 10.62
GAUGE_WALL = 5.68
MAX_PRESSURE = 11.1
GRIDS = {
    "a": ((0, 20, 60, 95, 107.5, 114, 118.5, 120.5, 122.5, 135, 170, 240, 320, 400, 525, 750),
          (0, 8, 26, 48, 60, 65, 71, 73, 75, 88, 110, 165, 260, 365, OUTER_RADIUS * math.pi), 3),
    "b": ((0, 10, 28, 58, 85, 105, 112, 118.5, 120, 122, 122.5, 130, 150, 207, 310, 400, 575, 750),
          (0, 5, 15, 37, 54, 61, 67, 71, 72.5, 74.5, 75, 82, 102, 160, 255, 380, OUTER_RADIUS * math.pi), 2),
    "c": ((0, 6, 18, 35, 58, 82, 102, 107.5, 115, 118.5, 120, 122, 122.5, 132, 300, 400, 510, 750),
          (0, 2, 8, 22, 39, 56, 61, 65, 69, 71, 72, 73.5, 75, 85, 115, 180, 300, OUTER_RADIUS * math.pi), 2),
}
MEASURED_PATH = Path(__file__).resolve().parents[1] / "fixtures/abaqus-part6/dnv-96-3393-test1-measured.csv"


def outer_depth(z, arc):
    """Use the Appendix A plan radius and approximate the 4 mm bottom fillet."""
    offset_z = abs(z) - (122.5 - 15)
    offset_arc = abs(arc) - (75 - 15)
    edge = 15 - math.hypot(max(0, offset_z), max(0, offset_arc)) - min(max(offset_z, offset_arc), 0)
    if edge <= 1e-9:
        return 0.
    fillet = 4 - math.sqrt(16 - max(0., 4 - edge)**2)
    return WALL - GAUGE_WALL - fillet


def generate(folder):
    from engine import part6_abaqus_pit_analysis

    folder.mkdir(parents=True, exist_ok=True)
    for name, (half_z, half_arc, radial) in GRIDS.items():
        z_stations = sorted(set(half_z) | {-z for z in half_z})
        # Use a binary angle increment so both reflections register exactly.
        half_angles = {round(math.degrees(arc / OUTER_RADIUS) * 2**24) / 2**24: arc for arc in half_arc}
        angles = {**half_angles, **{(-angle) % 360: arc for angle, arc in half_angles.items()}}
        rows = ["axial,angle_deg,inside_depth,outside_depth"]
        rows.extend(f"{z},{angle},0,{outer_depth(z, arc):.12g}" for z in z_stations for angle, arc in sorted(angles.items()))
        deck, summary = part6_abaqus_pit_analysis("\n".join(rows), 2 * (OUTER_RADIUS - WALL), WALL, radial,
                                                380 / .0018, .3, 380, MAX_PRESSURE, 1,
                                                symmetry=True, element_type="C3D8I")
        # Cap the standard Riks step by pressure for the measured initial loading branch.
        step_data = deck.split("*Static, Riks\n", 1)[1].splitlines()[0]
        deck = deck.replace(step_data, ".02, 1., 1e-8, .02, 1.").replace("S, PEEQ", "E, PEEQ")
        (folder / f"dnv_{name}.inp").write_text(deck, encoding="ascii")
        print(f"dnv_{name}: {summary['nodes']} nodes, {summary['elements']} elements")


def read_history(odb_path, output):
    from odbAccess import openOdb
    from abaqusConstants import ELEMENT_NODAL

    odb = openOdb(str(odb_path), readOnly=True)
    try:
        instance = odb.rootAssembly.instances["CYLINDER"]
        points = {node.label: tuple(node.coordinates) for node in instance.nodes}

        def outer_node(z, angle):
            return max((label for label, (x, y, zz) in points.items()
                        if abs(zz - z) < 1e-6 and abs(math.atan2(y, x) - angle) < 1e-7),
                       key=lambda label: math.hypot(*points[label][:2]))

        gauge_nodes = [outer_node(z, 0) for z in (0, 400)]
        samples = [(0., (0., 0., 0., 0.))]
        step = odb.steps["LIMIT_LOAD"]
        factors = dict(step.historyRegions["Assembly ASSEMBLY"].historyOutputs["LPF"].data)
        for frame in step.frames:
            if frame.frameValue == 0:
                continue
            strain_field = frame.fieldOutputs["E"].getSubset(position=ELEMENT_NODAL, readOnly=True)
            # At the zero-degree meridian, the tube axis is global z and the hoop direction is global y.
            readings = {label: [] for label in gauge_nodes}
            for value in strain_field.values:
                if value.nodeLabel in readings:
                    readings[value.nodeLabel].append((value.data[2], value.data[1]))
            strains = tuple(1e6 * sum(component) / len(component)
                            for label in gauge_nodes for component in zip(*readings[label]))
            if len(strains) != 4:
                raise ValueError("The result does not contain both gauge positions.")
            samples.append((factors[frame.frameValue] * MAX_PRESSURE, strains))
    finally:
        odb.close()

    with MEASURED_PATH.open(newline="", encoding="ascii") as handle:
        reader = csv.DictReader(handle)
        headers = reader.fieldnames
        pressures = [float(row["pressure_bar"]) for row in reader]
    rows = []
    for pressure in pressures:
        for (p0, v0), (p1, v1) in zip(samples, samples[1:]):
            if p0 <= pressure / 10 <= p1:
                fraction = (pressure / 10 - p0) / (p1 - p0)
                rows.append((pressure, *(a + fraction * (b - a) for a, b in zip(v0, v1))))
                break
        else:
            raise ValueError("The Riks history does not cover the measured sample.")
    with output.open("x", newline="", encoding="ascii") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="Output folder, or ODB path when extracting")
    parser.add_argument("--csv", type=Path, help="Write solver gauge strains at the measured pressures")
    args = parser.parse_args()
    if args.csv:
        read_history(args.path, args.csv)
    else:
        generate(args.path)

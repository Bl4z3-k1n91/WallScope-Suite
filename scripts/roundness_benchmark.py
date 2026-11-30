"""Write circular/oval benchmark decks or read section-face stresses from an Abaqus ODB."""

import argparse
import math
from pathlib import Path


def write_decks(folder, axial_uniform=False):
    from engine import abaqus_shell_deck

    folder.mkdir(parents=True, exist_ok=True)
    meshes = ((5, 3), (2.5, 3), (1.5, 3)) if axial_uniform else ((10, 8), (5, 12))
    for label, amplitude in (("circular", 0), ("oval", 3)):
        for sector, axial in meshes:
            count = round(360 / sector)
            reading = "angle_deg,measured_radius_mm,reference_radius_mm\n" + "\n".join(
                f"{theta},{500 + amplitude * math.cos(math.radians(2 * theta))},500"
                for theta in (i * sector for i in range(count))
            )
            height = 120 if axial_uniform else 1600
            deck, nodes, _ = abaqus_shell_deck(reading, height, 10, 200000, .3, .2, axial, sector)
            if axial_uniform:
                # Suppress axial displacement and out-of-ring rotations, and
                # remove in-plane rigid modes on the two symmetry diameters.
                sets = f"*Nset, nset=RING, generate\n1, {nodes}, 1\n"
                sets += f"*Nset, nset=AT_ZERO, generate\n1, {1 + count*axial}, {count}\n"
                start = count // 4 + 1
                sets += f"*Nset, nset=AT_NINETY, generate\n{start}, {start + count*axial}, {count}\n"
                deck = deck.replace("*Boundary\nBASE, 1, 6", sets + "*Boundary\nRING, 3, 5\nAT_ZERO, 2\nAT_NINETY, 1")
            (folder / f"{label}_{str(sector).replace('.', '_')}.inp").write_text(deck, encoding="ascii")


def read_odb(path):
    from odbAccess import openOdb

    odb = openOdb(str(path), readOnly=True)
    try:
        instance, = odb.rootAssembly.instances.values()
        nodes = {n.label: n.coordinates for n in instance.nodes}
        height_range = max(point[2] for point in nodes.values())
        midheight = {}
        for element in instance.elements:
            coordinates = [nodes[label] for label in element.connectivity]
            height = sum(point[2] for point in coordinates) / len(coordinates)
            if 7/16 * height_range <= height <= 9/16 * height_range:
                x, y = (sum(point[axis] for point in coordinates) / len(coordinates) for axis in (0, 1))
                midheight[element.label] = math.atan2(y, x)
        stresses = odb.steps["PRESSURIZE"].frames[-1].fieldOutputs["S"]
        faces = {}
        for item in stresses.values:
            if item.elementLabel in midheight:
                # Both shell faces share the circumferential local 1-axis.
                faces.setdefault(item.elementLabel, {})[item.sectionPoint.number] = item.data[0]
        top_and_bottom = [(midheight[label], values[min(values)], values[max(values)])
                          for label, values in faces.items() if len(values) >= 2]
        if not top_and_bottom:
            raise ValueError("No section-face stresses were recovered at midheight.")
        count = len(top_and_bottom)
        hoop = sum((bottom + top) / 2 for _, bottom, top in top_and_bottom) / count
        bending = max(abs(top - bottom) / 2 for _, bottom, top in top_and_bottom)
        harmonic = math.hypot(
            sum((top - bottom) * math.cos(2 * angle) for angle, bottom, top in top_and_bottom) / count,
            sum((top - bottom) * math.sin(2 * angle) for angle, bottom, top in top_and_bottom) / count)
        return len(nodes), len(instance.elements), hoop, bending, harmonic
    finally:
        odb.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--odb", action="store_true")
    parser.add_argument("--axial-uniform", action="store_true")
    args = parser.parse_args()
    if args.odb:
        print(",".join(map(str, (args.path.stem, *read_odb(args.path)))))
    else:
        write_decks(args.path, args.axial_uniform)

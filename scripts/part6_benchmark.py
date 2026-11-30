"""Generate the Part 6 verification decks used in the WallScope README."""

import argparse
import math
from pathlib import Path

from engine import part6_abaqus_pit_analysis


CASES = {
    "uniform_benchmark": (
        (0, 10, 20, 35, 55, 80, 120), tuple(range(0, 181, 10)), 6, .1, True,
    ),
    "pit_coarse": (
        (0, 15, 30, 45, 60, 90, 120), (0, 7.5, 15, 22.5, 30, 45, 60, 75, 90, 110, 130, 150, 165, 180), 4, 1.2, False,
    ),
    "pit_refined": (
        (0, 5, 10, 20, 30, 45, 60, 90, 120),
        (0, 2.5, 5, 10, 15, 20, 25, 30, 45, 60, 75, 90, 110, 130, 150, 165, 180), 5, 2.4, False,
    ),
    "pit_alternate": (
        (0, 5, 10, 15, 22.5, 30, 45, 60, 90, 120),
        (0, 2.5, 5, 7.5, 10, 15, 20, 25, 30, 45, 60, 75, 90, 110, 130, 150, 165, 180), 4, 2.4, False,
    ),
}


def generate(folder, element_type="C3D8"):
    folder.mkdir(parents=True, exist_ok=True)
    for name, (half_z, half_angles, layers, stop, uniform) in CASES.items():
        zs = sorted(set(half_z) | {-z for z in half_z})
        angles = sorted(set(half_angles) | {(-a) % 360 for a in half_angles})
        rows = ["axial,angle_deg,inside_depth,outside_depth"]
        for z in zs:
            for angle in angles:
                axial_fraction = max(0, 1 - abs(z) / 60)
                hoop_fraction = max(0, 1 - min(angle, 360 - angle) / 30)
                depth = 1 if uniform else axial_fraction * hoop_fraction
                rows.append(f"{z},{angle},{depth},{2 * depth}")
        deck, summary = part6_abaqus_pit_analysis("\n".join(rows), 100, 5, layers, 200000, .3, 250, 25, stop,
                                                symmetry=True, element_type=element_type)
        with (folder / f"{name}.inp").open("x", encoding="ascii") as handle:
            handle.write(deck)
        print(f"{name}: {summary['nodes']} nodes")
    exact = (2 * 250 / math.sqrt(3)) * math.log(53 / 51)
    print(f"Uniform annulus analytical limit: {exact:.6f} MPa")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--element", choices=("C3D8", "C3D8I"), default="C3D8")
    args = parser.parse_args()
    generate(args.folder, args.element)

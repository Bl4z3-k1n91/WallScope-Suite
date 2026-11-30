"""Write the round-cylinder benchmark decks with WallScope's own Abaqus export.

A perfectly round open-ended cylinder under internal pressure has a closed-form membrane answer away from the
clamped base: hoop stress p R / t, no axial stress, and radial growth p R^2 / (E t).
Run from the project root: python abaqus-benchmark/make_round_cylinder.py
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from engine import abaqus_shell_deck  # noqa: E402

RADIUS, THICKNESS, HEIGHT = 500.0, 10.0, 2000.0      # mm, midsurface radius
MODULUS, POISSON, PRESSURE = 200_000.0, 0.3, 1.0      # MPa
SURVEY = "angle_deg,measured_radius_mm,reference_radius_mm\n" + "\n".join(
    f"{angle},{RADIUS},{RADIUS}" for angle in (0, 90, 180, 270))
MESHES = {"coarse": (20, 10.0), "medium": (40, 5.0), "fine": (80, 2.5)}   # axial elements, max sector degrees

if __name__ == "__main__":
    print(f"Expected away from the base: hoop stress {PRESSURE * RADIUS / THICKNESS:g} MPa, "
          f"radial growth {PRESSURE * RADIUS ** 2 / (MODULUS * THICKNESS):g} mm")
    for name, (axial, sector) in MESHES.items():
        deck, nodes, elements = abaqus_shell_deck(SURVEY, HEIGHT, THICKNESS, MODULUS, POISSON, PRESSURE, axial, sector)
        target = HERE / f"round-cylinder-{name}.inp"
        target.write_text(deck, encoding="ascii")
        print(f"{target.name}: {nodes} nodes, {elements} elements")

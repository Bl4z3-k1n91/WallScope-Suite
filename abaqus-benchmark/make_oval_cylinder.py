"""Write the ovalized-cylinder benchmark deck with WallScope's own Abaqus export.

The midsurface radius is R + w0 cos(2 theta), the same at every elevation. Away from the clamped base and the free
top edge, the shell bends like a long ring in plane strain. The hoop force p R acting on the out-of-round shape gives
a hoop bending moment of amplitude p R w0, reduced by pressure stiffening (Timoshenko, Theory of Elastic Stability,
ring with an n = 2 initial imperfection):

    alpha   = p R^3 / (3 D),  with D = E t^3 / (12 (1 - nu^2))
    sigma_b = 6 p R w0 / (t^2 (1 + alpha))       surface hoop bending stress amplitude
    sigma_m = p R / t                            hoop membrane stress

Without stiffening, sigma_b / sigma_m = 1.5 (D_max - D_min) / t, the familiar out-of-roundness bending ratio.
The low pressure keeps alpha near 0.015, so the result does not depend on which stiffening form is used.
The clamped base holds the oval shape and its disturbance decays over several meters, not the ~200 mm of the round
case: on a 6 m cylinder the mid-height bending was still 13% low. At 24 m the bending is level from about 8 m to
22 m, so the check reads the band around 12 m. Elements are about 923 mm axially by 87 mm around, acceptable
because the n = 2 response hardly varies along the height there.
The deck stays below the Abaqus Learning Edition limit of 1,000 nodes.
Run from the project root: python abaqus-benchmark/make_oval_cylinder.py
"""

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from engine import abaqus_shell_deck  # noqa: E402

RADIUS, OVALITY, THICKNESS, HEIGHT = 500.0, 5.0, 25.0, 24000.0   # mm; OVALITY is w0, so D_max - D_min = 20 mm
MODULUS, POISSON, PRESSURE = 200_000.0, 0.3, 0.1                  # MPa
AXIAL_ELEMENTS, SECTOR = 26, 10.0                                 # 36 x 27 = 972 nodes
SURVEY = "angle_deg,measured_radius_mm,reference_radius_mm\n" + "\n".join(
    f"{angle},{RADIUS + OVALITY * math.cos(math.radians(2 * angle)):.12g},{RADIUS}" for angle in range(0, 360, 10))


def expected():
    rigidity = MODULUS * THICKNESS ** 3 / (12 * (1 - POISSON ** 2))
    alpha = PRESSURE * RADIUS ** 3 / (3 * rigidity)
    return dict(alpha=alpha, membrane=PRESSURE * RADIUS / THICKNESS,
                bending=6 * PRESSURE * RADIUS * OVALITY / (THICKNESS ** 2 * (1 + alpha)))


if __name__ == "__main__":
    values = expected()
    print(f"Expected at mid-height, theta = 90 deg (ring value): hoop bending {values['bending']:.5g} MPa "
          f"(alpha {values['alpha']:.4f}), hoop membrane about {values['membrane']:.4g} MPa")
    deck, nodes, elements = abaqus_shell_deck(SURVEY, HEIGHT, THICKNESS, MODULUS, POISSON, PRESSURE,
                                              AXIAL_ELEMENTS, SECTOR)
    target = HERE / "oval-cylinder.inp"
    target.write_text(deck, encoding="ascii")
    print(f"{target.name}: {nodes} nodes, {elements} elements")

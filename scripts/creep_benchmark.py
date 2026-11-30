"""Generate equivalent Abaqus built-in and user CREEP laws for a uniaxial coupon."""

import argparse
import csv
from pathlib import Path
import sys


COEFFICIENT, STRESS_EXPONENT, TIME_EXPONENT, STRESS = 1.6e-16, 5., -.2, 100.


def write_coupon(folder):
    from independent import abaqus_creep_subroutine

    folder.mkdir(parents=True, exist_ok=True)
    for name, law in (("creep_builtin", ("*Creep, law=TIME, time=CREEP\n"
                                         f"{COEFFICIENT}, {STRESS_EXPONENT}, {TIME_EXPONENT}")),
                      ("creep_user", "*Creep, law=USER")):
        (folder / f"{name}.inp").write_text(f"""*Heading
WallScope constant-stress creep coupon (N, mm, MPa, s)
*Node
1, 0, 0, 0
2, 1, 0, 0
3, 1, 1, 0
4, 0, 1, 0
5, 0, 0, 1
6, 1, 0, 1
7, 1, 1, 1
8, 0, 1, 1
*Element, type=C3D8, elset=COUPON
1, 1, 2, 3, 4, 5, 6, 7, 8
*Nset, nset=X0
1, 4, 5, 8
*Nset, nset=Y0
1, 2, 5, 6
*Nset, nset=Z0
1, 2, 3, 4
*Material, name=COUPON_MATERIAL
*Elastic
200000, .3
{law}
*Solid Section, elset=COUPON, material=COUPON_MATERIAL
*Boundary
X0, 1
Y0, 2
Z0, 3
*Step, name=APPLY, nlgeom=NO
*Static
1., 1.
*Dload
COUPON, P2, {-STRESS}
*End Step
*Step, name=HOLD, inc=3000
*Visco, cetol=1e-8
.02, 100., 1e-8, 5.
*Output, field, frequency=1
*Element Output
S, CEEQ
*End Step
""", encoding="ascii")
    routine = abaqus_creep_subroutine(COEFFICIENT, STRESS_EXPONENT, TIME_EXPONENT)
    (folder / "creep_law.for").write_text(routine, encoding="ascii")


def read_coupon(path):
    from odbAccess import openOdb

    odb = openOdb(str(path), readOnly=True)
    try:
        for frame in odb.steps["HOLD"].frames:
            elapsed = frame.frameValue
            if elapsed <= 0 or "CEEQ" not in frame.fieldOutputs:
                continue
            strains = [point.data for point in frame.fieldOutputs["CEEQ"].values]
            expected = COEFFICIENT * STRESS**STRESS_EXPONENT * elapsed**(1 + TIME_EXPONENT) / (1 + TIME_EXPONENT)
            modeled = sum(strains) / len(strains)
            yield elapsed, modeled, expected, 100 * (modeled - expected) / expected
    finally:
        odb.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--read", action="store_true")
    args = parser.parse_args()
    if args.read:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(("time_s", "creep_strain", "exact_strain", "error_percent"))
        writer.writerows(read_coupon(args.path))
    else:
        write_coupon(args.path)

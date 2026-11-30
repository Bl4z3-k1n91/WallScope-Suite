"""Run a geometric and elastic section benchmark using Lu and Wang's M6 profile."""

import argparse
import csv
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIAMETER = 772.16
REFERENCE_WALL = 29.21
ALLOWANCE = 2.54
PROFILE_RADIUS = 381.0
MODULUS = 200_000
LENGTH = 1.0
BASE_STRESS = 52.0
X_GRADIENT = 0.02
Y_GRADIENT = 0.04
REFERENCE_COLUMNS = (
    "net_area", "centroid_x", "centroid_y", "ix", "iy", "ixy", "force",
    "moment_x_centroid", "moment_y_centroid", "flaw_stress_min", "flaw_stress_max",
)
CODEWARE = (1000., 12., 1.2, -16674.8, 1160300., 1.0662)
CODEWARE_REFERENCE_COLUMNS = ("bore_area", "bore_centroid_x", "bore_centroid_y", "axial_force",
                             "moment_x", "moment_y", "flaw_stress_min", "flaw_stress_max")


def inspection_sectors():
    """Assign the measured values to midpoint cells between the sound endpoints."""
    with (ROOT / "fixtures" / "lu-wang-2020-m6.csv").open(newline="", encoding="utf-8") as handle:
        readings = [(float(row["arc_position_mm"]), float(row["thickness_mm"])) for row in csv.DictReader(handle)]
    positions = [position for position, _ in readings]
    bounds = [positions[0], *((a + b) / 2 for a, b in zip(positions, positions[1:])), positions[-1]]
    return [(a / PROFILE_RADIUS, b / PROFILE_RADIUS, thickness)
            for a, b, (_, thickness) in zip(bounds, bounds[1:], readings)]


def codeware_sectors():
    diameter, wall, *_ = CODEWARE
    radius = (diameter + wall) / 2
    with (ROOT / "fixtures" / "codeware-part5-circumferential-profile.csv").open(newline="", encoding="ascii") as handle:
        positions, walls = zip(*[(float(row["position"]), float(row["thickness"])) for row in csv.DictReader(handle)])
    midpoint = (positions[0] + positions[-1]) / 2
    bounds = [positions[0], *((a + b) / 2 for a, b in zip(positions, positions[1:])), positions[-1]]
    return [((a - midpoint) / radius, (b - midpoint) / radius, wall) for a, b, wall in zip(bounds, bounds[1:], walls)]


def profile_csv(sectors=None):
    return "start_deg,end_deg,thickness\n" + "\n".join(
        f"{math.degrees(a):.17g},{math.degrees(b):.17g},{wall:.17g}"
        for a, b, wall in (inspection_sectors() if sectors is None else sectors))


def write_deck(output, codeware=False):
    diameter, wall, allowance = (*CODEWARE[:2], 0.) if codeware else (DIAMETER, REFERENCE_WALL, ALLOWANCE)
    sectors = codeware_sectors() if codeware else inspection_sectors()
    sectors.append((sectors[-1][1], sectors[0][0] + math.tau, wall))
    outer = diameter / 2 + wall - allowance
    nodes, elements, flaw_nodes = {}, [], set()
    bore = []

    def node(radius, angle, z):
        key = (radius, round((angle + math.pi) % math.tau - math.pi, 12), z)
        if key not in nodes:
            nodes[key] = len(nodes) + 1
        return nodes[key]

    for i, (a, b, thickness) in enumerate(sectors):
        inner = outer - thickness + allowance
        count = math.ceil((b - a) / math.radians(1.6))
        for j in range(count):
            left, right = a + (b - a) * j / count, a + (b - a) * (j + 1) / count
            corners = ((inner, left), (inner, right), (outer, right), (outer, left))
            bore.extend((inner * math.sin(angle), inner * math.cos(angle)) for angle in (left, right))
            elements.append([node(r, angle, z) for z in (0, LENGTH) for r, angle in corners])
            if i < len(sectors) - 1:
                flaw_nodes.update(elements[-1][4:])

    with output.open("x", encoding="ascii") as handle:
        def emit(*lines):
            handle.write("\n".join(lines) + "\n")

        title = "Codeware stepped-section check under published section loads" if codeware else (
            "Elastic section check from Lu and Wang (2020), Table 2, M6")
        emit("*Heading", title, "*Node")
        boundary = []
        for (radius, angle, z), identifier in nodes.items():
            x, y = radius * math.sin(angle), radius * math.cos(angle)
            emit(f"{identifier},{x:.17g},{y:.17g},{z:.17g}")
            displacement = z * (BASE_STRESS + X_GRADIENT * x + Y_GRADIENT * y) / MODULUS
            boundary.append(f"{identifier},3,3,{displacement:.17g}")
        if codeware:
            # Compute pressure end thrust and its eccentric moments on the faceted bore.
            crosses = [(x*v - u*y, x+u, y+v) for (x, y), (u, v) in zip(bore, [*bore[1:], bore[0]])]
            area = -math.fsum(cross for cross, _, _ in crosses) / 2
            cx = -math.fsum(cross*x for cross, x, _ in crosses) / (6 * area)
            cy = -math.fsum(cross*y for cross, _, y in crosses) / (6 * area)
            _, _, pressure, force, mx, _ = CODEWARE
            thrust = pressure * area
            totals = (area, cx, cy, force + thrust, mx + thrust*cy, thrust*cx)
            top, bottom = ([identifier for (_, _, z), identifier in nodes.items() if z == level] for level in (LENGTH, 0))
            rp = len(nodes) + 1
            emit(f"{rp},0,0,{LENGTH}", f"** Reference: {','.join(f'{value:.17g}' for value in totals)}")
        emit("*Element,type=C3D8,elset=SECTION")
        for i, connectivity in enumerate(elements, 1):
            emit(",".join(str(value) for value in (i, *connectivity)))
        emit("*Nset,nset=ALLNODES,generate", f"1,{len(nodes)},1", "*Nset,nset=FLAW_SURFACE")
        sorted_ids = sorted(flaw_nodes)
        for i in range(0, len(sorted_ids), 16):
            emit(",".join(map(str, sorted_ids[i:i + 16])))
        emit("*Solid Section,elset=SECTION,material=ELASTIC_SECTION", ",", "*Material,name=ELASTIC_SECTION",
             "*Elastic", f"{MODULUS},0.")
        if codeware:
            for label, ids in (("TOP_END", top), ("BOTTOM_END", bottom)):
                emit(f"*Nset,nset={label}")
                for i in range(0, len(ids), 16):
                    emit(",".join(map(str, ids[i:i + 16])))
            emit("*Surface,name=LOAD_END,type=NODE", "TOP_END,", f"*Coupling,constraint name=PLANE_END,ref node={rp},surface=LOAD_END",
                 "*Kinematic", "3,3", "*Step,name=ELASTIC_CHECK", "*Static", "1.,1.", "*Boundary", "ALLNODES,1,2",
                 "BOTTOM_END,3,3", f"{rp},1,2", f"{rp},6,6", "*Cload",
                 f"{rp},3,{totals[3]:.17g}", f"{rp},4,{totals[4]:.17g}", f"{rp},5,{-totals[5]:.17g}")
        else:
            emit("*Step,name=ELASTIC_CHECK", "*Static", "1.,1.", "*Boundary", "ALLNODES,1,2", *boundary)
        emit("*Output,field", "*Element Output",
             "COORD,IVOL,S", "*Node Output,nset=FLAW_SURFACE", "U", "*End Step")
    print(f"{output} ({len(nodes) + int(codeware)} nodes, {len(elements)} elements)")


def read_reference(odb_path, output, codeware=False):
    from odbAccess import openOdb

    odb = openOdb(str(odb_path), readOnly=True)
    try:
        frame = odb.steps["ELASTIC_CHECK"].frames[-1]
        # Abaqus integrates the chorded mesh at its solid element points.
        def samples(name):
            return {(value.elementLabel, value.integrationPoint): value.data
                    for value in frame.fieldOutputs[name].values}

        points, stress, volumes = (samples(name) for name in ("COORD", "S", "IVOL"))
        geometry = [(volume / LENGTH, *points[key][:2], stress[key][2]) for key, volume in volumes.items()]
        area = math.fsum(a for a, _, _, _ in geometry)
        cx = math.fsum(a*x for a, x, _, _ in geometry) / area
        cy = math.fsum(a*y for a, _, y, _ in geometry) / area
        ix = math.fsum(a*(y-cy)**2 for a, _, y, _ in geometry)
        iy = math.fsum(a*(x-cx)**2 for a, x, _, _ in geometry)
        ixy = math.fsum(a*(x-cx)*(y-cy) for a, x, y, _ in geometry)
        force = math.fsum(a*s for a, _, _, s in geometry)
        mx = math.fsum(a*s*(y-cy) for a, _, y, s in geometry)
        my = math.fsum(a*s*(x-cx) for a, x, _, s in geometry)
        # With Poisson ratio zero, the prescribed axial displacement gives
        # axial stress directly at the section's surface nodes.
        instance, = odb.rootAssembly.instances.values()
        flaws = instance.nodeSets["FLAW_SURFACE"]
        surface_stress = [u.data[2] * MODULUS / LENGTH for u in frame.fieldOutputs["U"].getSubset(region=flaws).values]
        if codeware:
            deck = odb_path.with_suffix(".inp").read_text(encoding="ascii").splitlines()
            reference = next(line.removeprefix("** Reference: ") for line in deck if line.startswith("** Reference: "))
            bore_area, bore_x, bore_y, *_ = map(float, reference.split(","))
            factor = CODEWARE[-1]
            output_row = (bore_area, bore_x, bore_y, force, mx + force*cy, my + force*cx,
                          factor * min(surface_stress), factor * max(surface_stress))
        else:
            output_row = (area, cx, cy, ix, iy, ixy, force, mx, my, min(surface_stress), max(surface_stress))
    finally:
        odb.close()
    with output.open("x", newline="", encoding="ascii") as handle:
        writer = csv.writer(handle)
        writer.writerow(CODEWARE_REFERENCE_COLUMNS if codeware else REFERENCE_COLUMNS)
        writer.writerow(output_row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--odb", type=Path, help="Extract Abaqus reference quantities from this result database.")
    parser.add_argument("--codeware", action="store_true", help="Use the published Codeware profile and load case.")
    args = parser.parse_args()
    if args.odb:
        read_reference(args.odb, args.output, args.codeware)
    else:
        write_deck(args.output, args.codeware)

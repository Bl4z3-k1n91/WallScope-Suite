"""Write dependent-workflow Abaqus models or read their solver results."""

import argparse
import csv
import re
import sys
from pathlib import Path


def write_decks(folder):
    from dependent import abaqus_cracked_plate, abaqus_free_span

    folder.mkdir(parents=True, exist_ok=True)
    crack, _, _ = abaqus_cracked_plate(200, 350, 20, 20, 200000, .3, 50, 1)
    (folder / "cracked_plate.inp").write_text(crack, encoding="ascii")
    for name, supports in (("free_span", (0, 0)), ("spring_span", (6, 1e6))):
        beam, _, _ = abaqus_free_span(24, .508, .02, 207, 350, 1200, 0, 48, *supports)
        (folder / f"{name}.inp").write_text(beam, encoding="ascii")
    for name, stress, plasticity in (("edge_elastic", 50, ""),
                                    ("edge_plastic", 190, "true_stress_mpa,plastic_strain\n250,0\n325,.01\n400,.05")):
        for refine, suffix in ((1, ""), (2, "_refined")):
            deck, _, _ = abaqus_cracked_plate(200, 350, 20, 20, 200000, .3, stress, refine, "Single edge crack", plasticity)
            (folder / f"{name}{suffix}.inp").write_text(deck, encoding="ascii")
        for level in (1, 2, 3):
            deck, _, _ = abaqus_cracked_plate(200, 350, 20, 20, 200000, .3, stress, level, "Single edge crack",
                                             plasticity, opening_symmetry=True, contours=7)
            (folder / f"{name}_convergence_{level}.inp").write_text(deck, encoding="ascii")
    deck, _, _ = abaqus_free_span(24, .508, .02, 207, 350, 1200, 0, 48, 6, 1e6, "Compression only", 0, 120)
    (folder / "contact_span.inp").write_text(deck, encoding="ascii")


def crack_contours(path, tip="RIGHT_2"):
    output = path.read_text(encoding="ascii")
    # Abaqus writes extra contours as unlabeled K1 groups before the next front node.
    pattern = rf"^[ \t]*{re.escape(tip)}[ \t]+K1:[ \t]+(.+)$"
    matches = list(re.finditer(pattern, output, re.MULTILINE))
    if not matches:
        raise ValueError("No right-tip mid-thickness K I values were found.")
    last = matches[-1]
    following = re.split(r"^[ \t]*\S+[ \t]+K1:", output[last.end():], maxsplit=1, flags=re.MULTILINE)[0]
    wrapped = re.findall(r"^[ \t]*K1:[ \t]+(.+)$", following, re.MULTILINE)
    return [float(token) for line in (last[1], *wrapped) for token in line.split()]


def crack_j_history(path, tip, contour):
    pattern = (rf"FRACTION OF STEP COMPLETED[ \t]+([\d.Ee+-]+).*?"
               rf"^[ \t]*{re.escape(tip)}[ \t]+([\d.Ee+\- \t]+(?:\n[ \t]+[\d.Ee+\- \t]+)*)$")
    output = path.read_text(encoding="ascii")
    reports = re.split(r"(?=\bINCREMENT\s+\d+ SUMMARY)", output)
    values = []
    for report in reports:
        match = re.search(pattern, report, re.DOTALL | re.MULTILINE)
        if match:
            numbers = match[2].split()
            if len(numbers) < contour:
                raise ValueError("The plastic history does not contain the requested contour.")
            values.append((float(match[1]), float(numbers[contour - 1])))
    if not values or values[-1][0] != 1 or "THE ANALYSIS HAS BEEN COMPLETED" not in output:
        raise ValueError("Supply a completed plastic tension step with the requested J contours.")
    return values


def proportional_fracture_history(plastic, elastic, plastic_stress, elastic_stress, reference_at_max, tip, contour):
    if min(plastic_stress, elastic_stress, reference_at_max) <= 0:
        raise ValueError("Supply positive tensile load bases and end-of-step reference stress.")
    k_values = crack_contours(elastic, tip)
    if not 1 <= contour <= len(k_values):
        raise ValueError("The elastic analysis does not contain the requested contour.")
    k_value = k_values[contour - 1]
    if k_value <= 0:
        raise ValueError("The selected contour gave a nonpositive opening-mode K under tensile load. Check the mesh and contour.")
    k_per_stress = k_value / (1000**.5 * elastic_stress)
    rows = [(0., 0., 0., 0.)]
    for factor, j in crack_j_history(plastic, tip, contour):
        rows.append((factor * plastic_stress, j, factor * plastic_stress * k_per_stress, factor * reference_at_max))
    return rows


def span_results(path):
    from odbAccess import openOdb

    odb = openOdb(str(path), readOnly=True)
    try:
        frame = odb.steps["STATIC"].frames[-1]
        deflection = -min(value.data[1] for value in frame.fieldOutputs["U"].values)
        frequencies = [frame.frequency for frame in odb.steps["MODES"].frames if frame.mode > 0]
        return deflection, frequencies
    finally:
        odb.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--read", action="store_true")
    parser.add_argument("--elastic-dat", type=Path, help="Elastic companion for a plastic .dat history")
    parser.add_argument("--plastic-stress", type=float)
    parser.add_argument("--elastic-stress", type=float)
    parser.add_argument("--reference-at-max", type=float)
    parser.add_argument("--tip", default="RIGHT_2")
    parser.add_argument("--contour", type=int, choices=range(1, 11), default=3)
    args = parser.parse_args()
    if not args.read:
        write_decks(args.path)
    elif args.elastic_dat:
        from dependent import J_COLUMNS

        basis = (args.plastic_stress, args.elastic_stress, args.reference_at_max)
        if any(value is None for value in basis):
            parser.error("a companion run requires --plastic-stress, --elastic-stress and --reference-at-max")
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(J_COLUMNS)
        writer.writerows(proportional_fracture_history(args.path, args.elastic_dat, *basis, args.tip, args.contour))
    elif args.path.suffix.lower() == ".dat":
        print(crack_contours(args.path, args.tip))
    else:
        print(span_results(args.path))

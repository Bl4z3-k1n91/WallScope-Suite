"""Export one WallScope Abaqus Riks job's history using Abaqus Python."""

import argparse
import csv

from odbAccess import openOdb


def export_history(odb_path, csv_path):
    odb = openOdb(odb_path, readOnly=True)
    try:
        step = odb.steps["LIMIT_LOAD"]
        factors = step.historyRegions["Assembly ASSEMBLY"].historyOutputs["LPF"].data
        monitor, = (region.historyOutputs["U1"].data for region in step.historyRegions.values()
                    if "U1" in region.historyOutputs)
        if len(factors) != len(monitor) or any(x != y for (x, _), (y, _) in zip(factors, monitor)):
            raise ValueError("The recorded load and displacement histories have different increments.")
        with open(csv_path, "w", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(("arc_length", "load_factor", "radial_displacement"))
            for (arc, factor), (_, displacement) in zip(factors, monitor):
                writer.writerow((arc, factor, displacement))
    finally:
        odb.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("odb")
    parser.add_argument("csv")
    args = parser.parse_args()
    export_history(args.odb, args.csv)

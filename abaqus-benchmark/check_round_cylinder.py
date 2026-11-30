"""Compare an Abaqus round-cylinder benchmark result with the closed-form answer.

Run with Abaqus's own Python, from this folder:
    abaqus python check_round_cylinder.py round-cylinder-coarse.odb

Reads the last frame of step PRESSURIZE. Reports the radial growth of the mid-height nodes and the maximum
principal and Mises stress of the elements in the mid-height band, against p R / t and p R^2 / (E t).
Works with the Python 2.7 and Python 3 interpreters shipped with different Abaqus releases.
"""
from __future__ import print_function

import math
import sys

from abaqusConstants import MAX_PRINCIPAL, MISES
from odbAccess import openOdb

RADIUS, THICKNESS, MODULUS, PRESSURE = 500.0, 10.0, 200000.0, 1.0
MID_HEIGHT, BAND, TOLERANCE = 1000.0, 100.0, 0.02   # mm, mm, fraction

if len(sys.argv) != 2:
    sys.exit("Usage: abaqus python check_round_cylinder.py <job>.odb")
odb = openOdb(sys.argv[1], readOnly=True)
try:
    frame = odb.steps["PRESSURIZE"].frames[-1]
    instance = list(odb.rootAssembly.instances.values())[0]
    coords = dict((node.label, node.coordinates) for node in instance.nodes)
    growth = []
    for value in frame.fieldOutputs["U"].getSubset(region=instance).values:
        x, y, z = coords[value.nodeLabel]
        if abs(z - MID_HEIGHT) < 1e-6:
            growth.append(math.hypot(x + value.data[0], y + value.data[1]) - math.hypot(x, y))
    centroid = dict((element.label, sum(coords[n][2] for n in element.connectivity) / len(element.connectivity))
                    for element in instance.elements)
    stress = frame.fieldOutputs["S"].getSubset(region=instance)

    def band(invariant):
        return [v.data for v in stress.getScalarField(invariant=invariant).values
                if abs(centroid[v.elementLabel] - MID_HEIGHT) <= BAND + 1e-6]
    principal, mises = band(MAX_PRINCIPAL), band(MISES)
finally:
    odb.close()

expected_growth = PRESSURE * RADIUS ** 2 / (MODULUS * THICKNESS)
expected_stress = PRESSURE * RADIUS / THICKNESS
failures = 0
for name, values, expected, unit in (("Radial growth", growth, expected_growth, "mm"),
                                     ("Max principal stress", principal, expected_stress, "MPa"),
                                     ("Mises stress", mises, expected_stress, "MPa")):
    if not values:
        print("%-21s no values found at mid-height" % name)
        failures += 1
        continue
    mean = sum(values) / len(values)
    error = mean / expected - 1
    ok = abs(error) <= TOLERANCE
    failures += not ok
    print("%-21s %.5g %s (expected %.5g, %+.2f%%, range %.5g to %.5g, n=%d) %s"
          % (name, mean, unit, expected, 100 * error, min(values), max(values), len(values), "OK" if ok else "CHECK"))
print("Benchmark %s within %.0f%%." % ("passed" if not failures else "NOT passed", 100 * TOLERANCE))

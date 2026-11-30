"""Compare the Abaqus ovalized-cylinder result with the ring-bending answer in make_oval_cylinder.py.

Run with Abaqus's own Python, from this folder:
    abaqus python check_oval_cylinder.py oval-cylinder.odb

Reads the last frame of step PRESSURIZE and the elements in the mid-height band whose centroids lie within 6 degrees
of 90 or 270 degrees, where the radius is smallest. There the S4R local 1-direction (the projection of global X)
is the hoop direction, so S11 at the bottom and top section points gives the hoop membrane and bending stresses.
Each element is compared with the ring answer at its own centroid angle, so the 85 and 95 degree centroids
expect |cos(2 theta)| = 0.985 of the peak bending.
Works with the Python 2.7 and Python 3 interpreters shipped with different Abaqus releases.
"""
from __future__ import print_function

import math
import sys

from odbAccess import openOdb

RADIUS, OVALITY, THICKNESS, MODULUS, POISSON, PRESSURE = 500.0, 5.0, 25.0, 200000.0, 0.3, 0.1
MID_HEIGHT, BAND, ANGLE_BAND, TOLERANCE = 12000.0, 500.0, 6.0, 0.03   # mm, mm, degrees, fraction

rigidity = MODULUS * THICKNESS ** 3 / (12 * (1 - POISSON ** 2))
alpha = PRESSURE * RADIUS ** 3 / (3 * rigidity)
expected_bending = 6 * PRESSURE * RADIUS * OVALITY / (THICKNESS ** 2 * (1 + alpha))
peak_bending = expected_bending

if len(sys.argv) != 2:
    sys.exit("Usage: abaqus python check_oval_cylinder.py <job>.odb")
odb = openOdb(sys.argv[1], readOnly=True)
try:
    frame = odb.steps["PRESSURIZE"].frames[-1]
    instance = list(odb.rootAssembly.instances.values())[0]
    coords = dict((node.label, node.coordinates) for node in instance.nodes)
    selected = {}
    for element in instance.elements:
        points = [coords[n] for n in element.connectivity]
        x, y, z = [sum(p[i] for p in points) / len(points) for i in range(3)]
        angle = math.degrees(math.atan2(y, x)) % 360
        if abs(z - MID_HEIGHT) <= BAND and min(abs(angle - 90), abs(angle - 270)) <= ANGLE_BAND:
            selected[element.label] = angle
    faces = {}
    for value in frame.fieldOutputs["S"].getSubset(region=instance).values:
        if value.elementLabel in selected and value.sectionPoint is not None:
            faces.setdefault(value.elementLabel, {})[value.sectionPoint.number] = value.data[0]
finally:
    odb.close()

bending, membrane, bending_target, membrane_target = [], [], [], []
for label, points in faces.items():
    if len(points) < 2:
        continue
    low, high = points[min(points)], points[max(points)]
    shape = math.cos(math.radians(2 * selected[label]))
    bending.append(abs(high - low) / 2)
    membrane.append((high + low) / 2)
    bending_target.append(peak_bending * abs(shape))
    membrane_target.append(PRESSURE * (RADIUS + OVALITY * shape) / THICKNESS)

failures = 0
for name, values, targets in (("Hoop bending stress", bending, bending_target),
                              ("Hoop membrane stress", membrane, membrane_target)):
    if not values:
        print("%-21s no values found" % name)
        failures += 1
        continue
    mean = sum(values) / len(values)
    target = sum(targets) / len(targets)
    error = mean / target - 1
    ok = abs(error) <= TOLERANCE
    failures += not ok
    print("%-21s %.5g MPa (expected %.5g, %+.2f%%, range %.5g to %.5g, n=%d) %s"
          % (name, mean, target, 100 * error, min(values), max(values), len(values), "OK" if ok else "CHECK"))
print("alpha = %.4f. Benchmark %s within %.0f%%." % (alpha, "passed" if not failures else "NOT passed", 100 * TOLERANCE))

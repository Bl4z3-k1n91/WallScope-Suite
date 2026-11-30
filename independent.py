"""Engineering calculation paths for the independent assessment workflows."""

import math
from bisect import bisect_left

from engine import csv_rows, number, review


def _records(text, columns, maximum=2000):
    rows = csv_rows(text)
    if (not rows or tuple(cell.strip().lower() for cell in rows[0]) != columns
            or not 1 <= len(rows) - 1 <= maximum
            or any(len(row) != len(columns) or not row[0].strip() for row in rows[1:])):
        raise ValueError(f"Enter 1 to {maximum} complete records with the header {','.join(columns)}.")
    return rows[1:]


def _curve(text, columns):
    points = [tuple(number(value, field) for value, field in zip(row, columns))
              for row in _records(text, columns)]
    if len(points) < 2 or any(left[0] >= right[0] for left, right in zip(points, points[1:])):
        raise ValueError(f"Supply at least two points with strictly increasing {columns[0]}.")
    return points


def _interpolate(points, value):
    index = bisect_left(points, (value,))
    if index < len(points) and points[index][0] == value:
        return points[index][1]
    if index == 0 or index == len(points):
        raise ValueError(f"The supplied curve does not bracket {value:.8g}.")
    (left, low), (right, high) = points[index - 1:index + 1]
    return low + (high - low) * (value - left) / (right - left)


ROUNDNESS_OUTPUT = ("angle_deg", "measured_radius", "reconstructed_radius", "centered_radius", "residual",
                    "membrane_stress", "induced_bending_stress", "local_rsf", "conservative_section_rsf",
                    "undistorted_hoop_mawp")


def roundness_strength(survey, harmonics, inner_radius, wall, pressure, modulus, poisson,
                       efficiency, allowable, stress_factor, required_rsf):
    """Pressure-only cylindrical shell with axially uniform arbitrary ovality, Part 8 Eq. 8.23."""
    rows, _ = review("roundness", survey)
    rows.sort()
    count = len(rows)
    harmonics = number(harmonics, "Harmonics", positive=True)
    if not harmonics.is_integer() or not 2 <= harmonics <= min(30, count // 2):
        raise ValueError("Use 2 to 30 harmonics and at least 2 × harmonics survey stations.")
    step = 360 / count
    if any(abs(end[0] - start[0] - step) > 1e-4 for start, end in zip(rows, rows[1:])):
        raise ValueError("Use equally spaced stations covering one full turn without repeating 360 degrees.")
    radius = number(inner_radius, "Future inside radius", positive=True)
    wall = number(wall, "Future wall thickness", positive=True)
    modulus = number(modulus, "Elastic modulus", positive=True)
    pressure = number(pressure, "Applied internal pressure", positive=True)
    poisson = number(poisson, "Poisson ratio")
    efficiency = number(efficiency, "Joint efficiency", positive=True)
    allowable = number(allowable, "Stress allowable", positive=True)
    factor = number(stress_factor, "Stress factor", positive=True)
    required_rsf = number(required_rsf, "Required RSF", positive=True)
    if not -1 < poisson < .5 or max(efficiency, required_rsf) > 1 or wall >= radius / 2:
        raise ValueError("Check the elastic constants, efficiency, required RSF and thin-cylinder dimensions.")
    radians = [math.radians(row[0]) for row in rows]
    measured = [row[1] for row in rows]
    mean_radius = math.fsum(measured) / count
    coefficients = [
        (n, (1 if n * 2 == count else 2) / count * math.fsum(
             (r - mean_radius) * math.cos(n * a) for a, r in zip(radians, measured)),
         (1 if n * 2 == count else 2) / count * math.fsum(
             (r - mean_radius) * math.sin(n * a) for a, r in zip(radians, measured)))
        for n in range(1, int(harmonics) + 1)
    ]
    stiffness = modulus * wall**3 / (12 * (1 - poisson**2))
    membrane = pressure * (radius / wall + .6) / efficiency
    # The first Fourier term describes a center offset and is excluded from bending.
    response = []
    for n, cosine, sine in coefficients[1:]:
        relaxation = pressure * radius**3 / ((n*n - 1) * stiffness)
        scale = 6 * membrane / (wall * (1 + relaxation))
        response.append((n, scale * cosine, scale * sine))

    def series(terms, angle):
        return math.fsum(a * math.cos(n * angle) + b * math.sin(n * angle) for n, a, b in terms)

    # Bound the maximum between samples using the maximum second derivative.
    divisions = 4096
    spacing = math.tau / divisions
    maximum = max(abs(series(response, i * spacing)) for i in range(divisions))
    maximum += spacing**2 / 8 * math.fsum(n*n * math.hypot(a, b) for n, a, b in response)
    rsf = min(1., factor * allowable / (membrane + maximum))
    base_mawp = allowable * efficiency / (radius / wall + .6)
    table = []
    for angle, row in zip(radians, rows):
        fit = mean_radius + series(coefficients, angle)
        bending = series(response, angle)
        centered = mean_radius + series(coefficients[1:], angle)
        table.append([row[0], row[1], fit, centered, row[1] - fit, membrane, bending,
                      min(1., factor * allowable / (membrane + abs(bending))), rsf, base_mawp])
    result = {"rsf": rsf, "required_rsf": required_rsf, "maximum_bending": maximum,
              "within_rsf": rsf >= required_rsf, "within_base_mawp": pressure <= base_mawp,
              "base_mawp": base_mawp, "coefficients": coefficients,
              "rms_residual": math.sqrt(math.fsum(row[4]**2 for row in table) / count)}
    return result, table


MAT_LOADS = ("case", "pressure", "metal_temperature")
MAT_CURVE = ("stress_ratio", "temperature_reduction")
MAT_OUTPUT = (*MAT_LOADS, "level1_mat", "level1_margin", "stress_ratio", "level2_mat", "temperature_margin",
              "envelope_pressure", "status")


def brittle_envelope(loads, curve, base_mat, floor_mat, qualified_level1_reduction,
                     radius, wall, allowable, efficiency, pressure_cap, basis="Stress", assessment_efficiency=1):
    """Part 3 Option A pressure-only shell with applicable curve ordinates."""
    points = _curve(curve, MAT_CURVE)
    if (points[0][0] < 0 or points[-1][0] > 1 or points[-1][1] < 0
            or any(a[1] < b[1] for a, b in zip(points, points[1:]))):
        raise ValueError("Use stress ratios from 0 to 1 and nonnegative, nonincreasing temperature reductions.")
    base = number(base_mat, "Starting MAT")
    floor = number(floor_mat, "Applicable Level 2 temperature floor")
    reduction = number(qualified_level1_reduction, "Qualified Level 1 reduction", minimum=0)
    radius = number(radius, "Future inside radius", positive=True)
    wall = number(wall, "Future wall thickness", positive=True)
    allowable = number(allowable, "Allowable stress", positive=True)
    efficiency = number(efficiency, "Joint efficiency", positive=True)
    assessment_efficiency = number(assessment_efficiency, "Joint efficiency for the MAT ratio", positive=True)
    cap = number(pressure_cap, "Pressure cap", positive=True)
    if max(efficiency, assessment_efficiency) > 1 or wall >= radius / 2 or floor > base:
        raise ValueError("Check joint efficiency, thin-shell dimensions and the Level 2 temperature floor.")

    def ratio_at(pressure):
        if basis == "Stress":
            return pressure * (radius / wall + .6) * assessment_efficiency / (allowable * efficiency)
        return pressure * radius * assessment_efficiency / (wall * (allowable * efficiency - .6 * pressure))

    def pressure_at(ratio):
        if basis == "Stress":
            return ratio * allowable * efficiency / ((radius / wall + .6) * assessment_efficiency)
        return ratio * wall * allowable * efficiency / (radius * assessment_efficiency + .6 * ratio * wall)

    if basis not in ("Stress", "Thickness"):
        raise ValueError("Select the stress or thickness basis.")
    low = points[0][0]
    high = ratio_at(min(cap, pressure_at(points[-1][0])))
    if high < low:
        raise ValueError("The reduction curve does not cover any pressure below the supplied cap.")

    def mat(ratio):
        return max(floor, base - _interpolate(points, ratio))

    rows = []
    for case, pressure, metal in _records(loads, MAT_LOADS):
        pressure = number(pressure, "Pressure", minimum=0)
        metal = number(metal, "Coincident minimum metal temperature")
        ratio = ratio_at(pressure) if basis == "Stress" or .6 * pressure < allowable * efficiency else None
        level2 = None
        if ratio is not None and low - 1e-12 <= ratio <= high + 1e-12:
            level2 = mat(min(points[-1][0], max(low, ratio)))
        upper = None
        if metal >= mat(low):
            if metal >= mat(high):
                upper = pressure_at(high)
            else:
                left, right = low, high
                for _ in range(52):
                    middle = (left + right) / 2
                    if metal >= mat(middle):
                        left = middle
                    else:
                        right = middle
                upper = pressure_at(left)
        margin = None if level2 is None else metal - level2
        status = ("Outside verified pressure range" if margin is None else
                  "Meets temperature criterion" if margin >= 0 else "Below the Level 2 MAT")
        level1 = base - reduction
        rows.append([case, pressure, metal, level1, metal - level1, ratio, level2, margin, upper, status])
    return rows


def master_curve_toughness(temperature_c, reference_c, crack_front_mm, probability=.05):
    """Quasi-static 1T Master Curve with Weibull size adjustment, in MPa sqrt(m)."""
    difference = number(temperature_c, "Assessment temperature") - number(reference_c, "Measured T0")
    front = number(crack_front_mm, "Effective crack-front length (mm)", positive=True)
    probability = number(probability, "Cleavage probability", positive=True)
    if abs(difference) > 50 or probability >= 1:
        raise ValueError("Use the transition range within 50 °C of T0 and a probability strictly between 0 and 1.")
    return 20 + (11 + 77 * math.exp(.019 * difference)) * (
        25.4 / front * -math.log1p(-probability))**.25


CREEP_LOADS = ("block", "hours", "temperature_f", "principal_1_ksi", "principal_2_ksi", "principal_3_ksi")
CREEP_OUTPUT = (*CREEP_LOADS, "effective_stress_ksi", "larson_miller_thousands", "rupture_hours",
                "time_fraction", "cumulative_fraction")
CREEP_SCREEN_CURVE = ("stress_ksi", "permissible_hours")
CREEP_SCREEN_OUTPUT = ("assessment_temperature_f", "future_wall_in", "wall_floor_in", "hoop_ksi",
                       "longitudinal_ksi", "governing_ksi", "exposure_hours", "permissible_hours", "status")


def creep_excursion(curve, qualified, pressure, temperature, hours, weld_exposed, diameter,
                    nominal, loss, allowance, efficiency):
    """Part 10 Level 1 pressure-only cylinder screen using an applicable isotherm."""
    if not qualified:
        raise ValueError("Confirm material, hardness, inspection and excursion history are eligible for Level 1.")
    points = _curve(curve, CREEP_SCREEN_CURVE)
    if (any(min(point) <= 0 for point in points)
            or any(a[1] < b[1] for a, b in zip(points, points[1:]))):
        raise ValueError("Use positive, nonincreasing permissible hours as stress increases.")
    p = number(pressure, "Excursion pressure (psi)", positive=True)
    temperature = number(temperature, "Excursion metal temperature (°F)") + (25 if weld_exposed else 0)
    hours = number(hours, "Excursion duration (hours)", positive=True)
    diameter = number(diameter, "Original inside diameter (in)", positive=True)
    nominal = number(nominal, "Nominal wall (in)", positive=True)
    loss = number(loss, "Uniform loss (in)", minimum=0)
    allowance = number(allowance, "Future allowance (in)", minimum=0)
    efficiency = number(efficiency, "Joint efficiency", positive=True)
    wall, floor = nominal - loss - allowance, min(.9 * nominal, .1)
    radius = diameter / 2 + loss + allowance
    if wall <= floor or wall >= radius / 2 or efficiency > 1:
        raise ValueError("Future wall must exceed the Part 10 floor and satisfy the thin-shell and efficiency limits.")
    hoop = p * (radius / wall + .6) / efficiency / 1000
    axial = p * (radius / wall - .4) / (2 * efficiency) / 1000
    governing = max(hoop, axial)
    permissible = 10**_interpolate([(stress, math.log10(time)) for stress, time in points], governing)
    return [temperature, wall, floor, hoop, axial, governing, hours, permissible,
            "Meets the entered screening criterion" if hours < permissible else "Exposure reaches the screened time limit"]


def creep_rupture(loads, coefficients, constant, min_stress, max_stress, min_temperature, max_temperature):
    """Part 10 effective stress and life fractions using a verified Annex 10B-style curve."""
    if len(coefficients) != 7:
        raise ValueError("Supply coefficients A0 through A6.")
    a0, a1, a2, a3, a4, a5, a6 = [number(value, "Larson–Miller coefficient") for value in coefficients]
    constant = number(constant, "Larson–Miller constant", positive=True)
    low_stress = number(min_stress, "Minimum qualified stress (ksi)", positive=True)
    high_stress = number(max_stress, "Maximum qualified stress (ksi)", positive=True)
    low_temp = number(min_temperature, "Minimum qualified temperature (°F)")
    high_temp = number(max_temperature, "Maximum qualified temperature (°F)")
    if low_stress > high_stress or not -460 < low_temp <= high_temp:
        raise ValueError("Use ordered qualified stress and temperature bounds.")
    rows = []
    cumulative = 0.
    for block, hours, temperature, s1, s2, s3 in _records(loads, CREEP_LOADS):
        hours = number(hours, f"{block} exposure hours", minimum=0)
        temperature = number(temperature, f"{block} metal temperature")
        stresses = [number(value, f"{block} principal stress") for value in (s1, s2, s3)]
        s1, s2, s3 = stresses
        norm = math.hypot(*stresses)
        equivalent = math.hypot(s1 - s2, s2 - s3, s3 - s1) / math.sqrt(2)
        effective = equivalent * math.exp(.24 * (math.fsum(stresses) / norm - 1)) if norm else 0.
        if not low_temp <= temperature <= high_temp or not low_stress <= effective <= high_stress:
            raise ValueError(f"{block} falls outside the qualified material curve (effective stress {effective:.6g} ksi).")
        root = math.sqrt(effective)
        denominator = 1 + root * (a1 + root * (a3 + root * a5))
        if denominator <= 1e-12:
            raise ValueError(f"{block} gives a singular or nonpositive material curve denominator.")
        lmp = (a0 + root * (a2 + root * (a4 + root * a6))) / denominator
        log_hours = 1000 * lmp / (temperature + 460) - constant
        if not -30 <= log_hours <= 30:
            raise ValueError(f"{block} gives a rupture time outside the supported numeric range.")
        rupture = 10**log_hours
        fraction = hours / rupture
        cumulative = number(cumulative + fraction, "Cumulative creep damage", minimum=0)
        rows.append([block, hours, temperature, *stresses, effective, lmp, rupture, fraction, cumulative])
    return cumulative, rows


def abaqus_creep_subroutine(coefficient, exponent, time_exponent):
    """Fixed-form Abaqus CREEP routine for an isothermal time-hardening power law."""
    coefficient = number(coefficient, "Creep coefficient", positive=True)
    exponent = number(exponent, "Stress exponent", positive=True)
    time_exponent = number(time_exponent, "Time exponent")
    if exponent < 1 or time_exponent <= -1:
        raise ValueError("Use stress exponent at least 1 and time exponent greater than −1.")
    a, n, m = (f"{value:.12e}".replace("e", "D") for value in (coefficient, exponent, time_exponent))
    return f"""      SUBROUTINE CREEP(DECRA,DESWA,STATEV,SERD,EC,ESW,P,QTILD,
     1 TEMP,DTEMP,PREDEF,DPRED,TIME,DTIME,CMNAME,LEXIMP,LEND,
     2 COORDS,NSTATV,NOEL,NPT,LAYER,KSPT,KSTEP,KINC)
      INCLUDE 'ABA_PARAM.INC'
      CHARACTER*80 CMNAME
      DIMENSION DECRA(5),DESWA(5),STATEV(*),PREDEF(*),DPRED(*),
     1 TIME(3),EC(2),ESW(2),COORDS(*)
      DOUBLE PRECISION A,AN,AM,T0,T1,Q,FACTOR
      PARAMETER (A={a})
      PARAMETER (AN={n})
      PARAMETER (AM={m})
      DO I=1,5
        DECRA(I)=0.D0
        DESWA(I)=0.D0
      END DO
      SERD=0.D0
      T1=TIME(3)
      T0=MAX(0.D0,T1-DTIME)
      Q=MAX(0.D0,QTILD)
      IF (Q.GT.0.D0 .AND. T1.GT.T0) THEN
        FACTOR=A*(T1**(AM+1.D0)-T0**(AM+1.D0))/(AM+1.D0)
        DECRA(1)=FACTOR*Q**AN
        IF (LEXIMP.EQ.1) DECRA(5)=AN*DECRA(1)/Q
      END IF
      RETURN
      END
"""


FIRE_CURVE = ("brinell", "tensile_strength")
FIRE_OUTPUT = ("minimum_hb", "estimated_ultimate", "fire_allowable", "hoop_mawp", "axial_mawp",
               "shell_pressure_limit")
REINFORCEMENT = ("source", "available_area", "source_allowable")
REINFORCEMENT_OUTPUT = (*REINFORCEMENT, "strength_ratio", "credited_area", "required_area", "total_credited_area")


def fire_pressure(hardness, curve, comparison_factor, ambient_allowable, service_allowable,
                  radius, wall, hoop_efficiency, axial_efficiency):
    """Part 11 Eq. 11.1 plus Annex 2C pressure-only thin cylinder calculations."""
    rows, _ = review("fire", hardness)
    points = _curve(curve, FIRE_CURVE)
    if any(min(point) <= 0 for point in points) or any(a[1] > b[1] for a, b in zip(points, points[1:])):
        raise ValueError("Use a material-qualified positive and nondecreasing hardness-to-strength curve.")
    if any(not points[0][0] <= row[1] <= points[-1][0] for row in rows):
        raise ValueError("Every measured hardness must be within the qualified conversion range.")
    minimum = min(row[1] for row in rows)
    ultimate = _interpolate(points, minimum)
    factor = number(comparison_factor, "Construction-code tensile design factor", positive=True)
    ambient = number(ambient_allowable, "Original ambient allowable stress", positive=True)
    service = number(service_allowable, "Original service-temperature allowable stress", positive=True)
    radius = number(radius, "Future inside radius", positive=True)
    wall = number(wall, "Future wall thickness", positive=True)
    hoop = number(hoop_efficiency, "Hoop joint efficiency", positive=True)
    axial = number(axial_efficiency, "Longitudinal joint efficiency", positive=True)
    if max(hoop, axial) > 1 or wall >= radius / 2:
        raise ValueError("Check joint efficiencies and thin-cylinder geometry.")
    stress = min(service, ultimate / factor * service / ambient)
    p_hoop = stress * hoop * wall / (radius + .6 * wall)
    p_axial = 2 * stress * axial * wall / (radius - .4 * wall)
    return [minimum, ultimate, stress, p_hoop, p_axial, min(p_axial, p_hoop)]


def fire_reinforcement(areas, shell_allowable, required_area):
    """Strength-weight verified construction-code area credits for a nozzle opening."""
    shell = number(shell_allowable, "Fire-adjusted shell allowable", positive=True)
    required = number(required_area, "Required reinforcement area at trial pressure", positive=True)
    rows = []
    for source, area, allowable in _records(areas, REINFORCEMENT):
        area = number(area, "Available qualified reinforcement area", minimum=0)
        allowable = number(allowable, "Fire-adjusted reinforcement allowable", positive=True)
        ratio = min(1., allowable / shell)
        rows.append([source, area, allowable, ratio, ratio * area, required])
    total = number(math.fsum(row[4] for row in rows), "Total reinforcement area", minimum=0)
    return total >= required, [row + [total] for row in rows]


def weld_residual_membrane(specified_yield, mean_yield_increment, residual_fraction):
    """Uniform tensile residual stress for a separately qualified weld condition."""
    specified = number(specified_yield, "Specified room-temperature yield", positive=True)
    increment = number(mean_yield_increment, "Adjustment to mean yield", minimum=0)
    fraction = number(residual_fraction, "Qualified residual stress fraction", minimum=0)
    if fraction > 1:
        raise ValueError("The residual stress fraction cannot exceed 1.")
    return fraction * (specified + increment)


BULGE_COLUMNS = ("axial_mm", "angle_deg", "axial_half_width_mm", "arc_half_width_mm", "rise_mm")
NOZZLE_COLUMNS = ("axial_mm", "angle_deg", "od_mm", "wall_mm", "projection_mm")


def bulged_nozzle_deck(bulges, nozzles, radius, height, thickness, modulus, poisson, mesh_size):
    """Conforming midsurface mesh of a bulged cylinder with open radial nozzles."""
    radius = number(radius, "Shell midsurface radius (mm)", positive=True)
    height = number(height, "Shell model height (mm)", positive=True)
    thickness = number(thickness, "Shell wall (mm)", positive=True)
    modulus = number(modulus, "Elastic modulus (MPa)", positive=True)
    poisson = number(poisson, "Poisson ratio")
    size = number(mesh_size, "Target mesh size (mm)", positive=True)
    perimeter = math.tau * radius
    if not -1 < poisson < .5 or thickness >= radius / 2 or size > perimeter / 8:
        raise ValueError("Check the thin-shell dimensions, elastic Poisson ratio and mesh size.")

    def coordinates(text, columns):
        if not text.strip() or text.strip() == ",".join(columns):
            return []
        result = []
        for row in _records(text, columns, 30):
            axial, angle, a, b, c = (number(value, field) for value, field in zip(row, columns))
            if not 0 < axial < height or not 0 <= angle < 360 or min(a, b, c) <= 0:
                raise ValueError("Use centers inside the shell, angles in [0,360), and positive feature dimensions.")
            result.append((axial, radius * math.radians(angle), a, b, c))
        return result

    bumps = coordinates(bulges, BULGE_COLUMNS)
    branches = coordinates(nozzles, NOZZLE_COLUMNS)
    for z, _, half_z, half_u, _ in bumps:
        if not 0 < z - half_z < z + half_z < height or half_u >= perimeter / 2:
            raise ValueError("Each bulge footprint must fit between the shell ends and within one revolution.")
    patch_sizes = []
    for z, _, diameter, wall, projection in branches:
        hole_radius = (diameter - wall) / 2
        half = 1.5 * radius * math.asin(hole_radius / radius) if 0 < hole_radius < radius / 2 else 0
        if wall >= diameter / 2 or not 0 < z - half < z + half < height or projection < wall:
            raise ValueError("A nozzle must have a valid bore, projection and transition clear of both shell ends.")
        patch_sizes.append(half)

    def distance(u, center):
        return (u - center + perimeter / 2) % perimeter - perimeter / 2

    centers = sorted(branch[1] for branch in branches)
    gaps = [(u, v) for u, v in zip(centers, centers[1:] + [centers[0] + perimeter])] if centers else []
    seams = [0., *((left + right) / 2 % perimeter for left, right in gaps)]
    seam = next((u for u in seams if all(abs(distance(u, branch[1])) > half
                                         for branch, half in zip(branches, patch_sizes))), None)
    if seam is None:
        raise ValueError("No circumferential seam clears all nozzle transition patches.")
    patches = []
    for (z, center, diameter, wall, projection), half in zip(branches, patch_sizes):
        u = (center - seam) % perimeter
        for other_u, other_z, other_half, *_ in patches:
            if abs(u - other_u) <= half + other_half and abs(z - other_z) <= half + other_half:
                raise ValueError("Nozzle transition patches overlap. Supply separated openings.")
        for bz, bu, hz, hu, _ in bumps:
            if abs(distance(center, bu)) <= half + hu and abs(z - bz) <= half + hz:
                raise ValueError("A nozzle transition intersects a bulge. This geometry requires a local model.")
        patches.append((u, z, half, diameter, wall, projection))

    # Preserve the feature coordinates and refine both directions between them.
    u_stations, z_stations = {0., perimeter}, {0., height}
    for u, z, half, *_ in patches:
        u_stations.update((u - half, u, u + half))
        z_stations.update((z - half, z, z + half))
    for z, u, hz, hu, _ in bumps:
        u_stations.update((u - seam + fraction * hu) % perimeter for fraction in (-1, -.5, 0, .5, 1))
        z_stations.update(z + fraction * hz for fraction in (-1, -.5, 0, .5, 1))

    def subdivide(stations):
        cuts = sorted(stations)
        mesh = [cuts[0]]
        for end in cuts[1:]:
            start = mesh[-1]
            if end - start < 1e-9:
                continue
            span = end - start
            divisions = min(100_001, math.ceil(span / size))
            if divisions > 100_000 or len(mesh) + divisions > 100_000:
                raise ValueError("Use a larger mesh size.")
            mesh.extend(start + span * i / divisions for i in range(1, divisions))
            mesh.append(end)
        return mesh

    axial = subdivide(z_stations)
    arc = subdivide(u_stations)
    if len(arc) * len(axial) > 50_000:
        raise ValueError("Use a coarser mesh to stay within the 50,000-node shell export limit.")

    def offset(u, z):
        total = 0.
        for bz, bu, hz, hu, rise in bumps:
            s, a = abs(z - bz) / hz, abs(distance(u + seam, bu)) / hu
            if max(s, a) < 1:
                total += rise * (1 - s*s)**2 * (1 - a*a)**2
        return total

    nodes, shell = [], []
    grid_nodes = {}

    def node(x, y, z):
        nodes.append((x, y, z))
        return len(nodes)

    def shell_node(i, j):
        i %= len(arc) - 1
        key = i, j
        if key not in grid_nodes:
            u, z = arc[i], axial[j]
            angle = (u + seam) / radius
            r = radius + offset(u, z)
            grid_nodes[key] = node(r * math.cos(angle), r * math.sin(angle), z)
        return grid_nodes[key]

    # Use index bounds for each excluded transition footprint.
    def station_index(stations, value):
        return bisect_left(stations, value - 1e-9)

    bounds = [(station_index(arc, u - half), station_index(arc, u + half),
               station_index(axial, z - half), station_index(axial, z + half))
              for u, z, half, *_ in patches]
    for j in range(len(axial) - 1):
        for i in range(len(arc) - 1):
            if not any(i0 <= i < i1 and j0 <= j < j1 for i0, i1, j0, j1 in bounds):
                shell.append((shell_node(i, j), shell_node(i + 1, j), shell_node(i + 1, j + 1), shell_node(i, j + 1)))
    groups = [("SHELL", thickness, shell)]
    for k, ((u, z, _, diameter, wall, projection), (i0, i1, j0, j1)) in enumerate(zip(patches, bounds), 1):
        border = ([(i, j0) for i in range(i0, i1)] + [(i1, j) for j in range(j0, j1)]
                  + [(i, j1) for i in range(i1, i0, -1)] + [(i0, j) for j in range(j1, j0, -1)])
        outer = [shell_node(i, j) for i, j in border]
        angle = (u + seam) / radius
        cosine, sine = math.cos(angle), math.sin(angle)
        hole = (diameter - wall) / 2
        ring = []
        for i, j in border:
            tangent, vertical = arc[i] - u, axial[j] - z
            scale = hole / math.hypot(tangent, vertical)
            ring.append((tangent * scale, z + vertical * scale))

        def branch_node(tangent, vertical, radial):
            return node(radial * cosine - tangent * sine, radial * sine + tangent * cosine, vertical)

        root_radius = [math.sqrt(radius**2 - tangent**2) for tangent, _ in ring]
        root = [branch_node(t, h, r) for (t, h), r in zip(ring, root_radius)]
        n = len(ring)
        shell.extend((outer[i], outer[(i + 1) % n], root[(i + 1) % n], root[i]) for i in range(n))
        n_layers = math.ceil((radius + projection - min(root_radius)) / size)
        if len(nodes) + n_layers * n > 50_000:
            raise ValueError("Use a coarser mesh to stay within the 50,000-node export limit.")
        branch = []
        previous = root
        for layer in range(1, n_layers + 1):
            following = [branch_node(t, h, r + (radius + projection - r) * layer / n_layers)
                         for (t, h), r in zip(ring, root_radius)]
            branch.extend((previous[i], previous[(i + 1) % n], following[(i + 1) % n], following[i])
                          for i in range(n))
            previous = following
        groups.append((f"NOZZLE_{k}", wall, branch))
    lines = ["*Heading", "WallScope cylindrical shell with radial nozzles",
             "** Units: mm, N, MPa. Shared shell/nozzle nodes and separate sections.",
             "** Geometry and material only. Define operating loads and boundary conditions separately.", "*Node"]
    lines.extend(f"{i}, {x:.12g}, {y:.12g}, {z:.12g}" for i, (x, y, z) in enumerate(nodes, 1))
    first = 1
    for name, _, elements in groups:
        lines.append(f"*Element, type=S4R, elset={name}")
        lines.extend(f"{i}, " + ", ".join(map(str, element)) for i, element in enumerate(elements, first))
        first += len(elements)
    lines.extend(("*Material, name=ELASTIC", "*Elastic", f"{modulus:.12g}, {poisson:.12g}"))
    for name, wall, _ in groups:
        lines.extend((f"*Shell Section, elset={name}, material=ELASTIC", f"{wall:.12g}, 5"))
    return "\n".join(lines) + "\n", {"nodes": len(nodes), "elements": first - 1,
                                    "bulges": len(bumps), "nozzles": len(branches)}

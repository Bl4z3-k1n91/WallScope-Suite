"""Shared fracture, fatigue, HIC, dent, and free-span calculations."""

import math
from collections import defaultdict
from itertools import combinations

from engine import _part5_strength, number, part5_local_thin_area
from independent import _curve, _interpolate, _records


def _named_rows(text, columns, maximum=2000):
    rows = _records(text, columns, maximum)
    ids = [row[0].strip() for row in rows]
    if len(set(ids)) != len(ids):
        raise ValueError(f"Every {columns[0]} must be unique.")
    return rows


def fad_boundary(lr, cutoff):
    if lr > cutoff or lr >= math.sqrt(1 / .14):
        return 0.
    return (1 - .14 * lr**2) * (.3 + .7 * math.exp(-.65 * lr**6))


def fracture_fad(primary_k, secondary_k, interaction, reference_stress, yield_strength, toughness, lr_cutoff):
    """Evaluate the API 579 Part 9 general FAD given qualified fracture inputs."""
    kp = number(primary_k, "Primary stress intensity", minimum=0)
    ks = number(secondary_k, "Secondary and residual stress intensity")
    phi = number(interaction, "Plasticity interaction factor", minimum=0)
    reference = number(reference_stress, "Primary reference stress", minimum=0)
    ys = number(yield_strength, "Yield strength", positive=True)
    k_mat = number(toughness, "Material toughness", positive=True)
    cutoff = number(lr_cutoff, "Qualified load-ratio cutoff", positive=True)
    lr = reference / ys
    kr = max(0., kp + phi * ks) / k_mat
    limit = fad_boundary(lr, cutoff)
    inside = limit > 0 and kr <= limit
    return lr, kr, limit, "Inside FAD" if inside else "Outside FAD"


FRACTURE_GEOMETRIES = ("KPECE2", "KCSCLE2", "KCSCCE2", "KTWCLC", "KTWCCC", "KCSCCL2", "KPECL")
FAD_COLUMNS = ("case", "primary_k", "secondary_k", "interaction", "reference_stress", "yield_strength",
               "toughness", "lr_cutoff")
FAD_OUTPUT = (*FAD_COLUMNS, "lr", "kr", "fad_limit", "status")
METHOD_A_COLUMNS = (
    "case", "geometry", "coefficient_source", "scale_m", "q",
    *(f"g{i}" for i in range(5)), *(f"p{i}_mpa" for i in range(5)), *(f"s{i}_mpa" for i in range(5)),
    "primary_direct_k", "secondary_direct_k", "interaction", "reference_mpa", "yield_mpa",
    "toughness_mpa_sqrt_m", "lr_cutoff",
)
METHOD_A_OUTPUT = (*METHOD_A_COLUMNS, "primary_k", "secondary_k", "lr", "kr", "fad_limit", "status")


def fracture_method_a(cases):
    """Apply qualified Annex 9B influence coefficients to two stress polynomials."""
    rows = []
    for case, geometry, source, *raw in _named_rows(cases, METHOD_A_COLUMNS):
        geometry = geometry.strip().upper()
        if geometry not in FRACTURE_GEOMETRIES or not source.strip():
            raise ValueError(f"{case}: identify one supported geometry and the influence-coefficient source.")
        values = [number(value, field) for value, field in zip(raw, METHOD_A_COLUMNS[3:])]
        scale = number(values[0], "Geometry solution length scale (m)", positive=True)
        q = number(values[1], "Geometry shape factor", positive=True)
        factors = values[2:7]
        multiplier = math.sqrt(math.pi * scale / q)
        kp = multiplier * math.fsum(g * stress for g, stress in zip(factors, values[7:12])) + values[17]
        ks = multiplier * math.fsum(g * stress for g, stress in zip(factors, values[12:17])) + values[18]
        rows.append([case.strip(), geometry, source.strip(), *values, kp, ks,
                     *fracture_fad(kp, ks, *values[19:])])
    return rows


def fracture_batch(cases):
    rows = []
    for case, *record in _named_rows(cases, FAD_COLUMNS):
        values = [number(value, field) for value, field in zip(record, FAD_COLUMNS[1:])]
        rows.append([case.strip(), *values, *fracture_fad(*values)])
    return rows


def middle_crack_k(plate_width_mm, half_crack_mm, remote_stress_mpa):
    """Secant solution for a middle-crack tension plate, in MPa sqrt(m)."""
    width = number(plate_width_mm, "Full plate width (mm)", positive=True)
    a = number(half_crack_mm, "Crack half-length (mm)", positive=True)
    stress = number(remote_stress_mpa, "Applied membrane tension (MPa)", minimum=0)
    if 2*a > .8*width:
        raise ValueError("Use a crack length no greater than 80% of the plate width.")
    return stress * math.sqrt(math.pi * a / (1000 * math.cos(math.pi * a / width)))


J_COLUMNS = ("load", "j_ep_n_mm", "k_el_mpa_sqrt_m", "reference_mpa")
J_OUTPUT = (*J_COLUMNS, "k_j_mpa_sqrt_m", "lr", "assessment_kr", "derived_fad_limit", "status")


def fracture_method_c(history, modulus, poisson, yield_strength, toughness, lr_cutoff):
    """Construct a Method C FAD from a verified monotone elastic–plastic solver history."""
    e = number(modulus, "Elastic modulus (MPa)", positive=True)
    nu = number(poisson, "Poisson ratio")
    ys = number(yield_strength, "Yield strength (MPa)", positive=True)
    k_mat = number(toughness, "Material toughness (MPa√m)", positive=True)
    cutoff = number(lr_cutoff, "Qualified load-ratio cutoff", positive=True)
    if not -1 < nu < .5:
        raise ValueError("Use an elastic Poisson ratio greater than −1 and less than 0.5.")
    rows = [
        [number(value, field, minimum=0) for value, field in zip(record, J_COLUMNS)]
        for record in _records(history, J_COLUMNS)
    ]
    if (len(rows) < 2 or rows[0] != [0, 0, 0, 0] or
            any(after[0] <= before[0] or any(b < a for a, b in zip(before[1:], after[1:]))
                for before, after in zip(rows, rows[1:]))):
        raise ValueError("Use a monotone proportional history starting at zero load, J, elastic K and reference stress.")
    e_prime = e / (1 - nu**2)
    j_critical = 1000 * k_mat**2 / e_prime
    last = rows[-1][0]
    for before, after in zip(rows, rows[1:]):
        for column, limit in ((1, j_critical), (2, k_mat), (3, cutoff * ys)):
            if before[column] <= limit < after[column]:
                fraction = (limit - before[column]) / (after[column] - before[column])
                last = min(last, before[0] + (after[0] - before[0]) * fraction)
    result = []
    for load, j_value, ke, reference in rows:
        kj = math.sqrt(e_prime * j_value / 1000)
        if not kj and ke:
            raise ValueError("Positive elastic K requires positive J at the same load.")
        result.append([load, j_value, ke, reference, kj, reference / ys, ke / k_mat,
                       min(1., ke / kj) if kj else 1.,
                       "Within evaluated limits" if j_value <= j_critical and ke <= k_mat and reference <= cutoff * ys
                       else "Outside evaluated limits"])
    return last, result


HIC_COLUMNS = ("indication", "x_start_mm", "x_end_mm", "y_start_mm", "y_end_mm",
               "depth_start_mm", "depth_end_mm", "weld_distance_mm", "discontinuity_distance_mm")
HIC_OUTPUT = ("group", "indications", "axial_length_mm", "circumferential_length_mm", "through_extent_mm",
              "inside_ligament_mm", "outside_ligament_mm", "nearest_axial_gap_mm", "effective_depth_mm",
              "longitudinal_rsf", "longitudinal_pressure_limit", "level1_geometry", "fracture_status",
              "combined_pressure_limit", "combined_status")


def hic_groups(indications, wall, diameter, damage_factor, base_pressure, required_rsf, charging,
               fracture_cases="", part5_limit=None, interaction_multiple=8, damage_controlled=False, *,
               circumferential_basis=None):
    """Group HIC boxes by planar edge spacing and assess the longitudinal route."""
    wall = number(wall, "Future wall thickness (mm)", positive=True)
    diameter = number(diameter, "Future inside diameter (mm)", positive=True)
    factor = number(damage_factor, "Verified HIC damage factor", positive=True)
    base_pressure = number(base_pressure, "Verified base MAWP", positive=True)
    required_rsf = number(required_rsf, "Required RSF", positive=True)
    interaction = number(interaction_multiple, "Qualified spacing multiple", positive=True) * wall
    if max(factor, required_rsf) > 1:
        raise ValueError("Use HIC damage and required strength factors no greater than 1.")
    if part5_limit is not None:
        part5_limit = number(part5_limit, "Verified Part 5 circumferential pressure limit", positive=True)
    raw = _named_rows(indications, HIC_COLUMNS, 1500)
    data = []
    for name, *fields in raw:
        values = [number(value, field) for value, field in zip(fields, HIC_COLUMNS[1:])]
        x1, x2, y1, y2, d1, d2, weld, discontinuity = values
        if x1 >= x2 or y1 >= y2 or not 0 <= d1 < d2 <= wall or min(weld, discontinuity) < 0:
            raise ValueError(f"{name}: use ordered extents and depths within the same future wall reference.")
        data.append((name.strip(), *values))
    parent = list(range(len(data)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def gap(x1, x2, y1, y2):
        return max(0., x1 - y2, y1 - x2)

    for i, j in combinations(range(len(data)), 2):
        _, a, b, c, d, *_ = data[i]
        _, x, y, u, v, *_ = data[j]
        if math.hypot(gap(a, b, x, y), gap(c, d, u, v)) < interaction:
            left, right = root(i), root(j)
            parent[max(left, right)] = min(left, right)

    groups = defaultdict(list)
    for index, record in enumerate(data):
        groups[root(index)].append(record)
    grouped = [
        (f"HIC-{min(row[0] for row in group)}", tuple(sorted(row[0] for row in group)),
         tuple(operation(row[column] for row in group) for column, operation in
               ((1, min), (2, max), (3, min), (4, max), (5, min), (6, max), (7, min), (8, min))))
        for group in groups.values()
    ]
    grouped.sort()
    checked = {row[0]: row[-1] for row in fracture_batch(fracture_cases)} if fracture_cases.strip() else {}
    expected_ids = {f"{name}-{direction}" for name, _, _ in grouped for direction in ("axial", "circ")}
    if checked.keys() - expected_ids:
        raise ValueError("Use each reported HIC group ID followed by -axial or -circ.")
    result = []
    scale = math.sqrt(diameter * wall)
    for group, ids, bounds in grouped:
        x1, x2, y1, y2, d1, d2, weld, discontinuity = bounds
        axial, circum = x2 - x1, y2 - y1
        extent, outside = d2 - d1, wall - d2
        nearest = min((gap(x1, x2, lo, hi) for name, _, (lo, hi, ylo, yhi, *_) in grouped
                       if name != group and ylo <= y2 and yhi >= y1), default=None)
        reinforcement = 8 * wall if nearest is None else min(nearest / 2, 8 * wall)
        surface_break = min(d1, outside) < .2 * wall
        both_surfaces = max(d1, outside) < .2 * wall
        effective = factor * (extent + min(d1, outside) if surface_break else extent)
        if both_surfaces or effective >= wall:
            rsf = None
        elif surface_break:
            _, _, rsf = _part5_strength(axial, effective / wall, scale)
        else:
            rsf = 1 - axial * effective / (wall * (axial + 2 * reinforcement))
        longitudinal = None if rsf is None else base_pressure * min(1., rsf / required_rsf)
        level1 = (max(axial, circum) <= .6 * scale and extent <= wall / 3 and not surface_break
                  and weld > max(2 * wall, 25) and discontinuity >= 1.8 * scale and not charging and damage_controlled)
        both = [checked.get(f"{group}-{direction}") for direction in ("axial", "circ")]
        fracture_required = charging or surface_break or extent > min(wall / 3, 13)
        fracture = ("Outside FAD" if "Outside FAD" in both else "Both directions inside FAD" if all(both) else
                    "Supply both Part 9 directions" if fracture_required else "No Part 9 trigger in entered screen")
        circum_limit = part5_limit
        circ_issue = "Supply the verified Part 5 circumferential limit"
        if circumferential_basis is not None and not both_surfaces and effective < wall:
            allowable, el, ec, component, pipe_y = circumferential_basis
            equivalent = part5_local_thin_area(1, "SI (mm, MPa)", diameter, wall, 0, 0, circum, discontinuity,
                el, ec, base_pressure, base_pressure, required_rsf, minimum=wall - effective, length=axial,
                vessel_allowable=allowable, component=component, pipe_y=pipe_y)
            # Part 7 already has a separate longitudinal RSF. Borrow only the circumferential gate.
            if equivalent["longitudinal_mawp"] is not None and circum <= equivalent["width_limit"]:
                circum_limit = base_pressure
            else:
                circum_limit = equivalent.get("circumferential_mawp")
            circ_issue = equivalent["status"]
        combined = None
        if longitudinal is None:
            status = "HIC near both surfaces requires an advanced assessment"
        elif weld <= max(2 * wall, 25) or discontinuity < 1.8 * scale:
            status = "Weld or discontinuity separation criterion not met"
        elif fracture in ("Outside FAD", "Supply both Part 9 directions"):
            status = fracture
        elif not damage_controlled:
            status = "Confirm that further hydrogen damage has been prevented or limited"
        elif circum_limit is None:
            status = circ_issue
        else:
            combined = min(longitudinal, circum_limit)
            status = f"Screened pressure limit {combined:.8g}"
        result.append([group, "; ".join(ids), axial, circum, extent, d1, outside, nearest, effective, rsf,
                       longitudinal, "Meets geometry screen" if level1 else "Needs further assessment",
                       fracture, combined, status])
        if circumferential_basis is not None:
            face = "Inside" if d1 < .2 * wall and not both_surfaces else "Outside" if not both_surfaces else None
            result[-1].extend((wall - effective, face, circum_limit))
    return result


SN_COLUMNS = ("stress_range_mpa", "allowable_cycles")
FATIGUE_COLUMNS = ("asset", "block", "cycles", "stress_range_mpa")
FATIGUE_OUTPUT = (*FATIGUE_COLUMNS, "allowable_cycles", "damage_fraction", "asset_total_damage")


def _sn_curve(curve):
    points = _curve(curve, SN_COLUMNS)
    if any(min(point) <= 0 for point in points) or any(a[1] < b[1] for a, b in zip(points, points[1:])):
        raise ValueError("Use positive stress ranges and nonincreasing allowable cycles.")
    return [(math.log(stress), math.log(life)) for stress, life in points]


def _sn_damage(curve, cycles, stress):
    if not stress or not cycles:
        return None, 0.
    life = math.exp(_interpolate(curve, math.log(stress)))
    return life, cycles / life


def fatigue_sn(cases, curve):
    sn = _sn_curve(curve)
    rows, totals, identifiers = [], defaultdict(float), set()
    for asset, block, raw_cycles, raw_stress in _records(cases, FATIGUE_COLUMNS):
        asset, block = asset.strip(), block.strip()
        if not block or (asset, block) in identifiers:
            raise ValueError("Each asset requires unique, nonblank block IDs.")
        identifiers.add((asset, block))
        cycles = number(raw_cycles, "Applied cycles", minimum=0)
        stress = number(raw_stress, "Stress range (MPa)", minimum=0)
        life, damage = _sn_damage(sn, cycles, stress)
        totals[asset] += damage
        rows.append([asset, block, cycles, stress, life, damage])
    return [row + [totals[row[0]]] for row in rows]


FATIGUE_SCREEN_COLUMNS = ("case", "category", "actual_range", "range_limit", "actual_cycles", "cycle_limit")
FATIGUE_SCREEN_OUTPUT = (*FATIGUE_SCREEN_COLUMNS, "range_ratio", "cycle_ratio", "total_cycle_damage", "status")
FATIGUE_SCREEN_CATEGORIES = ("full_pressure", "pressure_fluctuation", "startup_temperature",
                             "operating_temperature", "differential_expansion", "mechanical")


def fatigue_method_c_screen(cases):
    """Compare the six screening case types against independently established limits."""
    rows = []
    for case, category, amplitude, amplitude_limit, cycles, cycle_limit in _named_rows(cases, FATIGUE_SCREEN_COLUMNS):
        if category not in FATIGUE_SCREEN_CATEGORIES:
            raise ValueError(f"{case}: choose a recognized Method C screening category.")
        amplitude = number(amplitude, "Actual range", minimum=0)
        amplitude_limit = number(amplitude_limit, "Qualified range limit", positive=True)
        cycles = number(cycles, "Actual cycles", minimum=0)
        cycle_limit = number(cycle_limit, "Qualified cycle limit", positive=True)
        rr, cr = amplitude / amplitude_limit, cycles / cycle_limit
        rows.append([case, category, amplitude, amplitude_limit, cycles, cycle_limit, rr, cr])
    total = math.fsum(row[-1] for row in rows)
    return [row + [total, "Above entered range limit" if row[-2] > 1 else
                   "Combined cycle damage exceeds one" if total > 1 else "Meets entered screening limits"]
            for row in rows]


GROWTH_COLUMNS = ("block", "cycles", "minimum_mpa", "maximum_mpa")
GROWTH_OUTPUT = (*GROWTH_COLUMNS, "cycles_applied", "initial_depth_mm", "final_depth_mm",
                 "delta_k_start", "delta_k_end", "final_lr", "final_kr", "status")


def fatigue_crack_growth(blocks, initial_mm, maximum_qualified_mm, geometry_factor, reference_multiplier,
                         paris_c, paris_m, threshold, yield_strength, toughness, lr_cutoff, residual_k=0):
    """Integrate Paris growth with a qualified constant-Y, constant-reference-multiplier geometry."""
    a = number(initial_mm, "Initial depth (mm)", positive=True) / 1000
    end = number(maximum_qualified_mm, "Maximum qualified depth (mm)", positive=True) / 1000
    y = number(geometry_factor, "Qualified geometry factor", positive=True)
    ref_factor = number(reference_multiplier, "Qualified reference multiplier", positive=True)
    c = number(paris_c, "Paris coefficient in metres/cycle", positive=True)
    m = number(paris_m, "Paris exponent", positive=True)
    threshold = number(threshold, "Stress-intensity threshold", minimum=0)
    residual = number(residual_k, "Constant nonnegative residual K", minimum=0)
    if end <= a:
        raise ValueError("The qualified maximum depth must exceed the initial depth.")
    rows = []
    for block, raw_cycles, raw_min, raw_max in _named_rows(blocks, GROWTH_COLUMNS):
        cycles = number(raw_cycles, "Block cycles", minimum=0)
        stress_min = number(raw_min, "Minimum tensile stress (MPa)", minimum=0)
        stress_max = number(raw_max, "Maximum tensile stress (MPa)", minimum=0)
        if stress_max < stress_min:
            raise ValueError(f"{block}: maximum stress must be at least the minimum stress.")
        ref = ref_factor * stress_max
        delta = y * (stress_max - stress_min) * math.sqrt(math.pi)
        start = a
        initial_dk = delta * math.sqrt(start)
        lr, kr, limit, status = fracture_fad(y * stress_max * math.sqrt(math.pi * a), residual, 1,
                                             ref, yield_strength, toughness, lr_cutoff)
        applied = 0.
        if status != "Inside FAD":
            status = "FAD limit reached before growth"
        else:
            k_available = max(0., limit * float(toughness) - residual)
            critical = (k_available / (y * stress_max))**2 / math.pi if stress_max else math.inf
            upper = max(a, min(end, critical))
            applied = cycles
            status = "Below growth threshold" if initial_dk < threshold or not delta else "Block complete"
            if status == "Block complete":
                power = 1 - m / 2
                rate = c * delta**m
                log_ratio = math.log(upper / start)
                cycles_to_limit = (start**power * math.expm1(power * log_ratio) / (power * rate)
                                   if abs(power) > 1e-9 else log_ratio / rate)
                if cycles >= cycles_to_limit:
                    a, applied = upper, cycles_to_limit
                    status = "FAD limit reached" if critical <= end else "Qualified depth limit reached"
                else:
                    log_growth = (math.log1p(cycles * rate * power / start**power) / power
                                  if abs(power) > 1e-9 else cycles * rate)
                    a = min(upper, start * math.exp(log_growth))
            lr, kr, _, _ = fracture_fad(y * stress_max * math.sqrt(math.pi * a), residual, 1,
                                         ref, yield_strength, toughness, lr_cutoff)
        rows.append([block, cycles, stress_min, stress_max, applied, start * 1000, a * 1000, initial_dk,
                     delta * math.sqrt(a), lr, kr, status])
        if "reached" in status:
            break
    return rows


CALIPER_COLUMNS = ("axial_mm", "angle_deg", "radius_mm")
CALIPER_OUTPUT = (*CALIPER_COLUMNS, "dent_depth_mm", "axial_curvature_per_mm", "hoop_curvature_per_mm",
                  "axial_bending_percent", "hoop_bending_percent", "equivalent_bending_percent")


def dent_caliper(measurements, reference_radius, thickness):
    """Reconstruct bending curvature on a registered, evenly spaced radial caliper grid."""
    radius = number(reference_radius, "Sound outside radius (mm)", positive=True)
    wall = number(thickness, "Future wall (mm)", positive=True)
    if wall >= radius / 2:
        raise ValueError("Use a thin pipe wall relative to the measured radius.")
    grid = {}
    for z, theta, r in _records(measurements, CALIPER_COLUMNS, 20000):
        z, theta, r = number(z, "Axial coordinate"), number(theta, "Angle", minimum=0), number(r, "Radius", positive=True)
        if theta >= 360 or (z, theta) in grid:
            raise ValueError("Use unique axial and angular coordinates between 0° and 360°.")
        grid[z, theta] = r
    axial = sorted({z for z, _ in grid})
    angles = sorted({theta for _, theta in grid})
    if len(axial) < 3 or len(angles) < 8 or len(axial) * len(angles) != len(grid):
        raise ValueError("Supply a complete grid with at least three axial stations and eight angles per ring.")
    dz, step = axial[1] - axial[0], 360 / len(angles)
    if any(not math.isclose(b - a, dz, rel_tol=1e-7) for a, b in zip(axial, axial[1:])) or any(
            abs(b - a - step) > 1e-4 for a, b in zip(angles, angles[1:])):
        raise ValueError("Use equal axial and circumferential spacing for the centered curvature calculation.")
    dt = math.radians(step)
    rows = []
    for i, z in enumerate(axial):
        for j, theta in enumerate(angles):
            r = grid[z, theta]
            row = [z, theta, r, max(0., radius - r)]
            if i in (0, len(axial) - 1):
                rows.append(row + [None] * 5)
                continue
            before, after = grid[axial[i - 1], theta], grid[axial[i + 1], theta]
            axial_slope, axial_second = (after - before) / (2 * dz), (after - 2*r + before) / dz**2
            axial_curvature = axial_second / (1 + axial_slope**2)**1.5
            left, right = grid[z, angles[j - 1]], grid[z, angles[(j + 1) % len(angles)]]
            hoop_slope, hoop_second = (right - left) / (2 * dt), (right - 2*r + left) / dt**2
            hoop_curvature = (r*r + 2*hoop_slope**2 - r*hoop_second) / (r*r + hoop_slope**2)**1.5
            ea, eh = 50 * wall * axial_curvature, 50 * wall * (1/radius - hoop_curvature)
            equivalent = 2 / math.sqrt(3) * math.sqrt(ea*ea + ea*eh + eh*eh)
            rows.append(row + [axial_curvature, hoop_curvature, ea, eh, equivalent])
    return rows


DENT_COLUMNS = ("case", "outside_diameter_mm", "measured_wall_mm", "future_allowance_mm", "unpressurized_depth_mm",
                "pressurized_depth_mm", "dent_radius_mm", "gouge_depth_mm", "gouge_root_radius_mm",
                "weld_distance_mm", "discontinuity_distance_mm", "pressure_mpa", "allowable_mpa", "efficiency",
                "y_coefficient", "yield_mpa", "uts_mpa", "young_mpa", "cvn_two_thirds_j", "required_rsf")
DENT_OUTPUT = (*DENT_COLUMNS, "future_wall_mm", "remaining_ligament_mm", "base_mawp_mpa", "dent_percent_od",
               "combined_rsf", "screened_pressure_limit_mpa", "status")


def part12_dents(cases, qualified):
    """Part 12 pressure screening for isolated plain dents and dressed longitudinal gouges in dents."""
    if not qualified:
        raise ValueError("Confirm an eligible straight pipe and isolated smooth dent, and rule out cracks.")
    rows = []
    for case, *raw in _named_rows(cases, DENT_COLUMNS):
        values = [number(value, field, minimum=0) for value, field in zip(raw, DENT_COLUMNS[1:])]
        (od, measured, fca, measured_depth, pressed, radius, gouge, root, weld, discontinuity, pressure,
         allowable, efficiency, y, ys, uts, e, cvn, required_rsf) = values
        wall = measured - fca
        if (not 0 < wall < od / 6 or pressed > measured_depth or measured_depth >= od
                or not 0 < efficiency <= 1 or not 0 < required_rsf <= 1 or y > 1
                or min(allowable, ys, uts, e, radius) <= 0 or uts < ys or gouge >= wall):
            raise ValueError(f"{case}: invalid dimensions, material, ligament, efficiency or strength basis.")
        base = 2 * allowable * efficiency * wall / (od - 2*y*wall)
        messages = []
        if ys > 482 or uts > 711:
            messages.append("Above qualified strength range")
        if not measured_depth or not pressed or pressed > .07 * od or radius < 5 * wall:
            messages.append("Dent depth or curvature criterion failed")
        if weld < max(2 * wall, 25) or discontinuity < 1.8 * math.sqrt((od - 2*wall)*wall):
            messages.append("Weld or discontinuity separation criterion failed")
        ligament = wall - gouge
        rsf = None
        if gouge:
            if (ligament < max(.2 * measured, 1.3) or gouge > .66 * wall or root < .5 * gouge or .738 * cvn <= 0):
                messages.append("Dressed gouge ligament, radius or Charpy input failed")
            elif not messages:
                ratio = gouge / wall
                y1 = 1.12 + ratio * (-.23 + ratio*(10.6 + ratio*(-21.7 + ratio*30.4)))
                y2 = 1.12 + ratio * (-1.39 + ratio*(7.32 + ratio*(-13.1 + ratio*14.0)))
                flow = 1.15 * ys * (1 - ratio)
                c1 = 1.5 * math.pi * e * 113 / (flow**2 * (160 / 3) * gouge)
                c2 = y1 * (1 - 1.8 * measured_depth / od) + y2 * 10.2 * measured_depth / (2 * wall)
                c3 = math.exp((math.log(.738 * cvn) - 1.9) / .57)
                rsf = 2 / math.pi * math.acos(math.exp(-c1*c3/c2**2)) * (1 - ratio)
        limit = None if messages else base * (min(1., rsf / required_rsf) if rsf is not None else 1.)
        status = (". ".join(messages) if messages else "Meets the evaluated static pressure criterion"
                  if pressure <= limit else "Above the evaluated static pressure limit")
        rows.append([case, *values, wall, ligament, base, 100 * pressed / od, rsf, limit, status])
    return rows


DENT_FATIGUE_COLUMNS = ("case", "stress_range_mpa", "stress_concentration", "uts_mpa", "confidence_factor",
                        "weld_multiplier", "applied_cycles")
DENT_FATIGUE_OUTPUT = (*DENT_FATIGUE_COLUMNS, "allowable_cycles", "usage")


def dent_fatigue(cases):
    """Part 12 dent fatigue life using a qualified dent stress concentration factor."""
    rows = []
    for case, *fields in _named_rows(cases, DENT_FATIGUE_COLUMNS):
        values = [number(value, field, positive=field != "applied_cycles", minimum=0)
                  for value, field in zip(fields, DENT_FATIGUE_COLUMNS[1:])]
        stress, concentration, uts, confidence, weld, applied = values
        if uts <= 50 or min(concentration, weld) < 1:
            raise ValueError(f"{case}: check strength and concentration or weld multiplier.")
        life = 1000 / (confidence * weld) * ((uts - 50) / (stress * concentration))**4.292
        rows.append([case, *values, life, applied / life])
    return rows


GOUGE_COLUMNS = ("case", "outside_diameter_mm", "measured_wall_mm", "future_allowance_mm", "gouge_depth_mm",
                 "root_radius_mm", "effective_axial_extent_mm", "effective_circumferential_extent_mm",
                 "weld_distance_mm", "discontinuity_distance_mm", "pressure_mpa", "allowable_mpa",
                 "efficiency", "y_coefficient", "required_rsf")
GOUGE_OUTPUT = (*GOUGE_COLUMNS, "future_wall_mm", "remaining_ligament_mm", "base_mawp_mpa", "rsf",
                "pressure_limit_mpa", "status")


def part12_dressed_gouges(cases, qualified):
    """Pass a dressed, non-crack-like isolated groove to the Part 5 pressure assessment."""
    if not qualified:
        raise ValueError("Confirm a dressed isolated groove on straight pipe and rule out crack-like damage.")
    rows = []
    for case, *record in _named_rows(cases, GOUGE_COLUMNS):
        values = [number(value, field, minimum=0) for value, field in zip(record, GOUGE_COLUMNS[1:])]
        od, measured, fca, depth, radius, length, width, weld, discontinuity, pressure, allowable, efficiency, y, target = values
        wall, ligament = measured - fca, measured - fca - depth
        if not (0 < wall < od/6 and 0 < efficiency <= 1 and y <= 1 and allowable > 0 and
                0 < target <= 1 and depth > 0 and min(length, width, pressure) > 0):
            raise ValueError(f"{case}: invalid pipe geometry, pressure or material basis.")
        mawp = 2 * allowable * efficiency * wall / (od - 2*y*wall)
        result = {"rsf": None, "assessment_mawp": None,
                  "status": "Dressed groove radius, ligament or weld separation criterion failed"}
        if radius >= .5*depth and ligament >= max(.2*measured, 1.3) and weld >= max(2*wall, 25):
            result = part5_local_thin_area(
                1, "SI (mm, MPa)", od - 2*wall, measured, fca, fca, width, discontinuity,
                efficiency, efficiency, mawp, pressure, target, minimum=measured - depth, length=length,
                vessel_allowable=allowable, component="Piping", pipe_y=y)
        rows.append([case, *values, wall, ligament, mawp, result["rsf"], result["assessment_mawp"], result["status"]])
    return rows


DENT_QUADRANTS = ("quadrant", "ax_area_10_mm2", "ax_area_15_mm2", "tr_area_15_mm2", "ax_area_30_mm2",
                  "ax_area_75_mm2", "ax_len_10_mm", "ax_len_15_mm", "ax_len_30_mm", "ax_len_50_mm",
                  "ax_len_75_mm", "tr_len_70_mm", "tr_len_75_mm", "tr_len_80_mm")
DENT_SPECTRUM = ("block", "min_fraction_of_psmys", "max_fraction_of_psmys", "applied_cycles", "log10_a", "b")
DENT_1183_OUTPUT = ("block", "quadrant", "restraint_parameter", "maximum_restraint_parameter", "low_shape_factor",
                    "high_shape_factor", "pressure_factor", "shape_parameter", "allowable_cycles",
                    "governing_block_cycles", "block_damage", "total_damage")


def _dent_restraint(a15, tr15, l15, l30, l50, tr70, tr80):
    return max(18 * math.sqrt(abs(a15 - tr15)) / tr70, 8 * (l15 / l30)**.25 * math.sqrt((l30 - l50) / tr80))


def dent_1183_restrained(quadrants, spectrum, diameter, wall, depth, smys):
    """API 1183 first-edition deep-restrained plain-dent shape parameter and fatigue."""
    diameter = number(diameter, "Pipe outside diameter (mm)", positive=True)
    wall = number(wall, "Pipe wall thickness (mm)", positive=True)
    depth = number(depth, "Dent depth (mm)", positive=True)
    smys = number(smys, "Pipe SMYS (MPa)", positive=True)
    threshold = .04 if diameter <= 12.75 * 25.4 else .025 if diameter >= 13 * 25.4 else None
    if threshold is None or depth / diameter < threshold or depth >= diameter or wall >= diameter / 2:
        raise ValueError("This route requires a deep restrained plain dent within the applicable diameter and depth ranges.")
    geometry = {}
    for quadrant, *fields in _named_rows(quadrants, DENT_QUADRANTS, 4):
        a10, a15, tr15, a30, a75, l10, l15, l30, l50, l75, tr70, tr75, tr80 = [
            number(value, field, positive=True) for value, field in zip(fields, DENT_QUADRANTS[1:])]
        if not (a10 >= a15 >= a30 >= a75 and l10 >= l15 >= l30 >= l50 >= l75 and tr70 >= tr75 >= tr80):
            raise ValueError(f"{quadrant}: length and area should decrease toward the dent apex.")
        restraint = _dent_restraint(a15, tr15, l15, l30, l50, tr70, tr80)
        low = (math.sqrt(a30 * a75) / (wall * l75))**1.5 * math.sqrt(l75 / tr75)
        high = (a10 / (l10 * l75))**.75 * tr75 / l75
        geometry[quadrant] = restraint, low, high
    if set(geometry) != {"US-CW", "US-CCW", "DS-CW", "DS-CCW"}:
        raise ValueError("Supply all four quadrants as US-CW, US-CCW, DS-CW and DS-CCW.")
    peak = max(value[0] for value in geometry.values())
    if peak <= 25:
        raise ValueError("This route handles clearly restrained dents. The supplied shape needs a different restraint evaluation.")
    total, result = 0., []
    for block, lower, upper, count, log_a, b in _named_rows(spectrum, DENT_SPECTRUM, 500):
        pmin = number(lower, "Minimum pressure fraction", minimum=0)
        pmax = number(upper, "Maximum pressure fraction", positive=True)
        cycles = number(count, "Applied cycles", minimum=0)
        log_a = number(log_a, "Base-10 exponent for coefficient A")
        exponent = number(b, "Shape parameter exponent")
        if pmax > 1 or pmax - pmin < .1 - 1e-12 or pmax - pmin > .8 + 1e-12:
            raise ValueError(f"{block}: use a qualified pressure cycle spanning 10% to 80% of PSMYS.")
        pressure_factor = ((pmax + pmin) / 2 * (pmax - pmin))**(1 / 3)
        weight = -2.3053 * pressure_factor + 1.5685
        estimates = []
        for quadrant, (restraint, low, high) in geometry.items():
            shape = (weight*low + (1 - weight)*high) * (smys / 358)**4 * (diameter / wall)**.25
            if shape <= 0:
                raise ValueError(f"{block}/{quadrant}: shape parameter is outside the supported domain.")
            life = 10**(log_a + exponent * math.log10(shape))
            estimates.append([block, quadrant, restraint, peak, low, high, pressure_factor, shape, life])
        controlling = min(row[-1] for row in estimates)
        damage = cycles / controlling
        total += damage
        result.extend(row + [controlling, damage] for row in estimates)
    return [row + [total] for row in result]


SPAN_OUTPUT = ("span_length_m", "section_area_m2", "inertia_m4", "euler_load_n", "axial_compression_n",
               "deflection_m", "midspan_moment_nm", "maximum_fibre_stress_mpa", "frequency_1_hz",
               "frequency_2_hz", "frequency_3_hz", "status")
VIV_COLUMNS = ("block", "current_m_s", "exposure_hours")
VIV_CURVE = ("reduced_velocity", "amplitude_over_diameter")
VIV_OUTPUT = (*VIV_COLUMNS, "frequency_hz", "reduced_velocity", "amplitude_m", "stress_range_mpa",
              "cycles", "sn_allowable_cycles", "damage_fraction", "total_damage", "selected_mode")


def free_span(length, outside_diameter, thickness, modulus_gpa, mass_per_length, load, compression):
    """Static response and first three modes of a simply supported tubular beam in SI."""
    length = number(length, "Free-span length (m)", positive=True)
    od = number(outside_diameter, "Outside diameter (m)", positive=True)
    wall = number(thickness, "Wall thickness (m)", positive=True)
    modulus = number(modulus_gpa, "Young's modulus (GPa)", positive=True) * 1e9
    mass = number(mass_per_length, "Effective dynamic mass (kg/m)", positive=True)
    load = number(load, "Uniform downward load (N/m)", minimum=0)
    compression = number(compression, "Effective axial compression (N, negative for tension)")
    bore = od - 2*wall
    if not 0 < bore < od:
        raise ValueError("Tubular wall thickness must be less than half the outside diameter.")
    area = math.pi / 4 * (od**2 - bore**2)
    inertia = math.pi / 64 * (od**4 - bore**4)
    ei = modulus * inertia
    euler = math.pi**2 * ei / length**2
    if compression >= euler:
        return [length, area, inertia, euler, compression, *(None,)*6, "At or above first-mode Euler load"]
    frequencies = []
    for mode in range(1, 4):
        k = mode * math.pi / length
        frequencies.append(math.sqrt((ei * k**4 - compression*k*k) / mass) / math.tau)
    if not compression:
        deflection = 5 * load * length**4 / (384 * ei)
        moment = load * length**2 / 8
    else:
        terms = []
        for n in range(1, 200, 2):
            k = n * math.pi / length
            midspan = (-1)**(n//2)
            amplitude = 4 * load / (n*math.pi * (ei*k**4 - compression*k*k))
            terms.append((midspan * amplitude, midspan * ei*k*k * amplitude))
        deflection = math.fsum(item[0] for item in terms)
        moment = math.fsum(item[1] for item in terms)
    fibre = (abs(compression) / area + abs(moment) * od / (2 * inertia)) / 1e6
    return [length, area, inertia, euler, compression, deflection, moment, fibre, *frequencies, "Stable in beam model"]


def span_viv(blocks, response, sn, length, diameter, thickness, modulus, mass, compression, mode):
    selected = number(mode, "Bending mode", positive=True)
    if selected not in (1, 2, 3):
        raise ValueError("Select mode 1, 2 or 3.")
    dynamic = free_span(length, diameter, thickness, modulus, mass, 0, compression)
    if dynamic[8] is None:
        raise ValueError("The span model has reached the first-mode Euler load.")
    frequency = dynamic[7 + int(selected)]
    points = _curve(response, VIV_CURVE)
    if any(min(point) < 0 for point in points):
        raise ValueError("Use nonnegative reduced velocity and response amplitude.")
    fatigue = _sn_curve(sn)
    length, diameter, modulus = float(length), float(diameter), float(modulus)
    results = []
    for block, velocity, hours in _named_rows(blocks, VIV_COLUMNS):
        velocity = number(velocity, "Steady perpendicular current speed (m/s)", minimum=0)
        hours = number(hours, "Exposure (hours)", minimum=0)
        reduced = velocity / (frequency * diameter)
        amplitude = diameter * _interpolate(points, reduced) if velocity and hours else 0.
        stress = modulus * 1000 * diameter * amplitude * (selected * math.pi / length)**2
        cycles = frequency * hours * 3600 if amplitude else 0.
        life, damage = _sn_damage(fatigue, cycles, stress)
        results.append([block, velocity, hours, frequency, reduced, amplitude, stress, cycles, life, damage])
    total = math.fsum(row[-1] for row in results)
    return [row + [total, int(selected)] for row in results]


def _node_set(name, labels):
    return [f"*Nset, nset={name}", *(", ".join(map(str, labels[i:i+12])) for i in range(0, len(labels), 12))]


PLASTIC_CURVE = ("true_stress_mpa", "plastic_strain")


def abaqus_cracked_plate(width, height, thickness, half_crack, modulus, poisson, remote_stress, refinement,
                        configuration="Middle crack", plasticity="", *, opening_symmetry=False, contours=3):
    """Generate a 3D tension plate with an elastic K or elastic–plastic J output."""
    w = number(width, "Full plate width (mm)", positive=True) / 2
    h = number(height, "Full plate height (mm)", positive=True) / 2
    t = number(thickness, "Wall thickness (mm)", positive=True) / 2
    a = number(half_crack, "Through-crack half length (mm)", positive=True)
    e = number(modulus, "Elastic modulus (MPa)", positive=True)
    nu = number(poisson, "Poisson ratio")
    stress = number(remote_stress, "Remote tension (MPa)", positive=True)
    refine = number(refinement, "Mesh subdivisions", positive=True)
    contours = number(contours, "Crack contour count", positive=True)
    if min(w, h) <= 1.6 * a or not -1 < nu < .5 or refine not in (1, 2, 3):
        raise ValueError("The half-width and half-height must exceed 1.6 times the crack half-length. Use 1 to 3 subdivisions.")
    refine = int(refine)
    if contours not in range(1, 11):
        raise ValueError("Request 1 to 10 crack contours.")
    if configuration not in ("Middle crack", "Single edge crack"):
        raise ValueError("Select a middle crack or single edge crack.")
    edge = configuration == "Single edge crack"
    plastic = []
    if plasticity.strip():
        plastic = [tuple(number(value, field, minimum=0) for value, field in zip(row, PLASTIC_CURVE))
                   for row in _records(plasticity, PLASTIC_CURVE, 500)]
        if (len(plastic) < 2 or plastic[0][1] or not plastic[0][0] or
                any(b[0] < a[0] or b[1] <= a[1] for a, b in zip(plastic, plastic[1:]))):
            raise ValueError("Enter a true-stress curve starting at positive yield and zero plastic strain, with increasing strain and nondecreasing stress.")

    def symmetric_axis(positive, divisions):
        refined = [0.]
        for start, end in zip(positive, positive[1:]):
            refined.extend(start + (end - start)*i / divisions for i in range(1, divisions))
            refined.append(end)
        return [-item for item in reversed(refined[1:])] + refined

    x_axis = symmetric_axis([0, .55*a, .83*a, .95*a, a, 1.05*a, 1.17*a, 1.55*a, (w + 1.55*a)/2, w], refine)
    tip_x = -w + a
    if edge:
        stations = [-w, -w + .55*a, -w + .83*a, tip_x - .05*a, tip_x, tip_x + .05*a, tip_x + .17*a,
                    tip_x + .55*a, w / 2, w]
        x_axis = [x0 + (x1 - x0) * i / refine for x0, x1 in zip(stations, stations[1:]) for i in range(refine)] + [w]
    opening = [0, .05*a, .16*a, .48*a, 1.3*a, (h + 1.3*a)/2, h]
    if edge:
        opening[1:1] = [.05*a * i / refine for i in range(1, refine)]
    y_axis = symmetric_axis(opening, 1 if edge else refine)
    z_axis = symmetric_axis([0, t], 1 if edge else refine)
    if opening_symmetry:
        y_axis = y_axis[len(y_axis) // 2:]
    nodes, lookup, mids, xs, zs = [], {}, [], [], []
    seam_index = 0 if opening_symmetry else len(y_axis) // 2
    tips = {-1: [], 1: []}
    crack_faces = [x < tip_x if edge else abs(x) < a for x in x_axis]
    for k, z in enumerate(z_axis):
        for j, y in enumerate(y_axis):
            for i, x in enumerate(x_axis):
                faces = (0, 1) if not opening_symmetry and j == seam_index and crack_faces[i] else (0,)
                for side in faces:
                    nodes.append((x, y, z))
                    label = len(nodes)
                    lookup[i, j, k, side] = label
                    if (edge and x == w and not y and not z) or (not edge and not x):
                        xs.append(label)
                    if not z:
                        zs.append(label)
                    if j == seam_index and not crack_faces[i]:
                        mids.append(label)
                        if (edge and x == tip_x) or (not edge and abs(x) == a):
                            tips[1 if edge or x > 0 else -1].append(label)

    def node(i, j, k, above):
        side = int(not opening_symmetry and above and j == seam_index and crack_faces[i])
        return lookup[i, j, k, side]

    lines = ["*Heading", f"WallScope {configuration.lower()} tension plate (N, mm, MPa)", "*Node"]
    lines.extend(f"{i}, {x:.12g}, {y:.12g}, {z:.12g}" for i, (x, y, z) in enumerate(nodes, 1))
    lines.append("*Element, type=C3D8, elset=PLATE")
    faces = {"BOTTOM": [], "TOP": []}
    element = 0
    for k in range(len(z_axis) - 1):
        for j in range(len(y_axis) - 1):
            for i in range(len(x_axis) - 1):
                element += 1
                corners = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                lines.append(f"{element}, " + ", ".join(str(node(cx, cy, kz, j >= seam_index))
                             for kz in (k, k + 1) for cx, cy in corners))
                if j == 0 and not opening_symmetry:
                    faces["BOTTOM"].append(element)
                if j == len(y_axis) - 2:
                    faces["TOP"].append(element)
    for name, ids in faces.items():
        if ids:
            lines.extend([f"*Elset, elset={name}", *(", ".join(map(str, ids[i:i+12])) for i in range(0, len(ids), 12))])
    for name, ids in (("XSYM", xs), ("ZSYM", zs), ("YLIG", mids)):
        lines.extend(_node_set(name, ids))
    for sign, prefix in ((-1, "LEFT"), (1, "RIGHT")):
        for i, label in enumerate(tips[sign], 1):
            lines.extend(_node_set(f"{prefix}_{i}", [label]))
    lines.extend(("*Material, name=PLATE_MATERIAL", "*Elastic", f"{e:.12g}, {nu:.12g}"))
    if plastic:
        lines.extend(("*Plastic", *(f"{sigma:.12g}, {strain:.12g}" for sigma, strain in plastic)))
    lines.extend(("*Solid Section, elset=PLATE, material=PLATE_MATERIAL", "*Boundary", "XSYM, 1", "YLIG, 2", "ZSYM, 3",
                  "*Step, name=TENSION, inc=250", "*Static", "0.025, 1., 1e-8, .05" if plastic else "1., 1.", "*Dload",
                  f"TOP, P5, {-stress:.12g}"))
    if not opening_symmetry:
        lines.append(f"BOTTOM, P3, {-stress:.12g}")
    for sign, name in ((-1, "LEFT"), (1, "RIGHT")):
        if tips[sign]:
            kind = "J" if plastic else "K FACTORS"
            symmetry = ", symm" if opening_symmetry else ""
            lines.append(f"*Contour Integral, crack name={name}, contours={int(contours)}, type={kind}, surface normal=BOTH{symmetry}")
            lines.extend(f"{name}_{i}, {sign}, 0, 0" for i in range(1, len(tips[sign]) + 1))
    lines.extend(("*Output, field", "*Node Output", "U", "*Element Output", "S, PEEQ" if plastic else "S", "*End Step"))
    return "\n".join(lines) + "\n", len(nodes), element


def abaqus_free_span(length, diameter, thickness, modulus, mass, load, compression,
                     elements, shoulder_length=0, seabed_stiffness=0, support="Bilateral", embedment=0, uplift=0):
    """Export a B31 beam span with optional symmetric elastic spring-supported shoulders."""
    model = free_span(length, diameter, thickness, modulus, mass, load, compression)
    if model[8] is None:
        raise ValueError("The entered compression reaches the ideal pinned span Euler load.")
    length, area = model[:2]
    diameter, thickness, modulus, mass, load, compression = map(float, (diameter, thickness, modulus, mass, load, compression))
    count = number(elements, "Span elements", positive=True)
    shoulder = number(shoulder_length, "Shoulder length on each side (m)", minimum=0)
    stiffness = number(seabed_stiffness, "Linear seabed support per metre (N/m²)", minimum=0)
    embedment = number(embedment, "Initial shoulder embedment (m)", minimum=0)
    uplift = number(uplift, "Optional uplift load (N/m)", minimum=0)
    if support not in ("Bilateral", "Compression only") or (support == "Compression only" and (not shoulder or not stiffness or not load)):
        raise ValueError("Compression-only support needs shoulder length, stiffness and a positive downward preload.")
    if (embedment or uplift) and support != "Compression only":
        raise ValueError("Initial embedment and the optional uplift step apply to compression-only shoulders.")
    if not count.is_integer() or not 4 <= count <= 200 or bool(shoulder) != bool(stiffness):
        raise ValueError("Use 4–200 span elements and supply both shoulder length and stiffness if modeling a seabed.")
    count = int(count)
    shoulder_count = min(200, math.ceil(shoulder * count / length))
    coordinates = [length * i / count for i in range(count + 1)]
    if shoulder_count:
        dx = shoulder / shoulder_count
        coordinates = ([-dx * i for i in range(shoulder_count, 0, -1)] + coordinates
                       + [length + dx * i for i in range(1, shoulder_count + 1)])
    last = len(coordinates)
    lines = ["*Heading", "WallScope elastic pipe-beam span (m, N, kg, Pa)", "*Node"]
    lines.extend(f"{i}, {x:.12g}, 0., 0." for i, x in enumerate(coordinates, 1))
    lines.append("*Element, type=B31, elset=PIPE")
    lines.extend(f"{i}, {i}, {i+1}" for i in range(1, last))
    if shoulder_count:
        for name, nodes, factor in (
            ("BED_INTERIOR", list(range(2, shoulder_count + 1)) + list(range(last - shoulder_count + 1, last)), 1),
            ("BED_EDGE", [shoulder_count + 1, last - shoulder_count], .5),
        ):
            if nodes:
                lines.append(f"*Element, type=SPRING1, elset={name}")
                lines.extend(f"{last + n}, {n}" for n in nodes)
                nodal = factor * stiffness * dx
                if support == "Compression only":
                    reach = max(length, 2 * embedment)
                    lines.extend((f"*Spring, nonlinear, elset={name}", "2", f"{-nodal * (reach + embedment):.12g}, {-reach:.12g}",
                                  f"0., {embedment:.12g}", f"0., {embedment + reach:.12g}"))
                else:
                    lines.extend((f"*Spring, elset={name}", "2", f"{nodal:.12g}"))
    lines.extend(("*Material, name=STEEL_EFFECTIVE_MASS", "*Elastic", f"{modulus*1e9:.12g}, .3", "*Density",
                  f"{mass / area:.12g}", "*Beam Section, elset=PIPE, material=STEEL_EFFECTIVE_MASS, section=PIPE",
                  f"{diameter/2:.12g}, {thickness:.12g}", "0., 0., -1.", "*Boundary", "1, 1, 4",
                  f"{last}, 2, 3", "*Step, name=STATIC, nlgeom=YES", "*Static", "0.1, 1.", "*Dload",
                  f"PIPE, PY, {-load:.12g}", "*Cload", f"{last}, 1, {-compression:.12g}",
                  "*Output, field", "*Node Output", "U, RF", "*End Step", "*Step, name=MODES, perturbation",
                  "*Frequency, eigensolver=SUBSPACE", "6,", "*End Step"))
    if uplift:
        lines.extend(("*Step, name=LIFTOFF, nlgeom=YES, inc=250", "*Static", ".05, 1., 1e-8, .1", "*Dload",
                      f"PIPE, PY, {uplift:.12g}", "*Output, field", "*Node Output", "U, RF", "*End Step"))
    return "\n".join(lines) + "\n", last, last - 1

"""Extended assessment routes for the dependent integrity workflows."""

import math
from bisect import bisect_left, bisect_right
from collections import defaultdict
from itertools import combinations, product

from dependent import (FATIGUE_SCREEN_CATEGORIES, FRACTURE_GEOMETRIES, GROWTH_COLUMNS, HIC_COLUMNS, HIC_OUTPUT,
                       METHOD_A_OUTPUT, VIV_CURVE, _dent_restraint, _named_rows, _sn_curve, _sn_damage,
                       fracture_batch, fracture_fad, free_span, hic_groups)
from engine import number, part5_local_thin_area
from independent import _interpolate, _records


FRACTURE_LIBRARY = ("series", "geometry", "source", "depth_mm", "half_length_mm", "scale_over_depth", "q", "polynomial_depth_scale",
                    *(f"g{i}" for i in range(5)), "reference_per_membrane")
FRACTURE_CASES = ("case", "series", "depth_mm", "half_length_mm", *(f"p{i}_mpa" for i in range(5)),
                  *(f"s{i}_mpa" for i in range(5)), "primary_direct_k", "secondary_direct_k", "interaction",
                  "primary_reference_basis_mpa", "yield_mpa", "toughness_mpa_sqrt_m", "lr_cutoff")
FRACTURE_RESULTS = (*METHOD_A_OUTPUT, "series", "depth_mm", "half_length_mm", "polynomial_depth_scale", "reference_per_membrane")
AXIAL_REFERENCE = ("case", "inside_radius_mm", "wall_mm", "depth_mm", "half_length_mm", "pressure_mpa")
AXIAL_REFERENCE_OUTPUT = (*AXIAL_REFERENCE, "lambda", "mt", "reference_multiplier", "membrane_mpa", "reference_mpa")


def axial_cylinder_reference(cases):
    """Annex 9C RCSCLE1 net-section reference stress for the pressure-only membrane branch."""
    rows = []
    for case, *raw in _named_rows(cases, AXIAL_REFERENCE):
        radius, wall, a, c, pressure = [number(value, field, positive=True) for value, field in zip(raw, AXIAL_REFERENCE[1:])]
        if a >= wall or c >= math.pi * radius or wall >= radius:
            raise ValueError(f"{case}: use a part-through, longitudinal surface crack and applicable cylindrical shell geometry.")
        lam2 = (1.818 * c)**2 / (radius * a)
        mt = math.sqrt((1.02 + .4411 * lam2 + .006124 * lam2**2) /
                       (1 + .02642 * lam2 + 1.533e-6 * lam2**2))
        multiplier = 1 / (1 - a / wall + a / (wall * mt))
        membrane = pressure * radius / wall
        rows.append([case, radius, wall, a, c, pressure, math.sqrt(lam2), mt, multiplier, membrane, multiplier * membrane])
    return rows


def _bracket(axis, value):
    index = bisect_left(axis, value)
    if index < len(axis) and axis[index] == value:
        return ((value, 1.),)
    if index == 0 or index == len(axis):
        raise ValueError(f"Crack dimension {value:g} mm is outside the qualified grid [{axis[0]:g}, {axis[-1]:g}] mm.")
    low, high = axis[index - 1:index + 1]
    fraction = (value - low) / (high - low)
    return (low, 1 - fraction), (high, fraction)


class _CrackGrid:
    """A complete grid for one component, load basis and crack-front location."""

    def __init__(self, nodes):
        self.nodes = nodes
        self.depths = sorted({a for a, _ in nodes})
        self.lengths = sorted({c for _, c in nodes})
        if len(nodes) != len(self.depths) * len(self.lengths):
            raise ValueError("Each crack-front series must contain a complete rectangular grid.")

    def sample(self, a, c):
        values = [(wx * wy, self.nodes[x, y]) for (x, wx), (y, wy) in
                  product(_bracket(self.depths, a), _bracket(self.lengths, c))]
        return [math.fsum(weight * row[i] for weight, row in values) for i in range(len(values[0][1]))]


def _deepest_weight_factors(q, g0, g1):
    """Annex 9B deepest-point weight function moments for the 2nd–4th stress terms."""
    scale = 2 * math.pi / math.sqrt(2*q)
    m1 = scale * (3*g1 - g0) - 4.8
    m2 = 3.
    m3 = 3 * scale * (g0 - 2*g1) + 1.6
    weight = math.sqrt(2*q) / math.pi
    return (weight * (16/15 + m1/3 + 16*m2/105 + m3/12),
            weight * (32/35 + m1/4 + 32*m2/315 + m3/20),
            weight * (256/315 + m1/5 + 256*m2/3465 + m3/30))


def _crack_library(text):
    grids, metadata = defaultdict(dict), {}
    for series, geometry, source, *raw in _records(text, FRACTURE_LIBRARY, 10000):
        series, geometry, source = series.strip(), geometry.strip().upper(), source.strip()
        if geometry not in FRACTURE_GEOMETRIES or not series or not source:
            raise ValueError("Identify the fracture series, supported geometry and coefficient source.")
        if metadata.setdefault(series, (geometry, source)) != (geometry, source):
            raise ValueError(f"{series}: keep geometry and source consistent across the grid.")
        values = [number(value, label) for value, label in zip(raw[:7], FRACTURE_LIBRARY[3:10])]
        a, c, scale, q, depth_ratio, g0, g1 = values
        reference = number(raw[-1], "Reference stress multiplier", positive=True)
        if min(a, c, scale, q, depth_ratio, reference) <= 0 or depth_ratio > 1 or (a, c) in grids[series]:
            raise ValueError(f"{series}: use positive dimensions, scales, Q and reference multiplier, and unique grid nodes.")
        explicit = raw[7:10]
        if geometry == "KCSCCE2" and all(not value.strip() for value in explicit):
            higher = _deepest_weight_factors(q, g0, g1)
        else:
            higher = [number(value, f"G{index}") for index, value in enumerate(explicit, 2)]
        grids[series][a, c] = (scale, q, depth_ratio, g0, g1, *higher, reference)
    return {key: (*metadata[key], _CrackGrid(nodes)) for key, nodes in grids.items()}


def fracture_library_cases(cases, library):
    """Evaluate Method A from bounded, source-tagged Annex 9B/9C input grids."""
    available = _crack_library(library)
    rows = []
    for case, series, raw_a, raw_c, *raw in _named_rows(cases, FRACTURE_CASES):
        series = series.strip()
        if series not in available:
            raise ValueError(f"{case}: fracture grid {series!r} is missing.")
        geometry, source, grid = available[series]
        a, c = number(raw_a, "Crack depth (mm)", positive=True), number(raw_c, "Crack half-length (mm)", positive=True)
        scale, q, depth_ratio, *factors, reference_multiplier = grid.sample(a, c)
        values = [number(value, name) for value, name in zip(raw, FRACTURE_CASES[4:])]
        p, s = values[:5], values[5:10]
        direct_p, direct_s, interaction, reference_basis, ys, toughness, cutoff = values[10:]
        scale_m = a * scale / 1000
        multiplier = math.sqrt(math.pi * scale_m / q)
        weighted = [g * depth_ratio**index for index, g in enumerate(factors)]
        kp = multiplier * math.fsum(g * stress for g, stress in zip(weighted, p)) + direct_p
        ks = multiplier * math.fsum(g * stress for g, stress in zip(weighted, s)) + direct_s
        reference = reference_basis * reference_multiplier
        rows.append([case.strip(), geometry, source, scale_m, q, *factors, *p, *s, direct_p, direct_s, interaction,
                     reference, ys, toughness, cutoff, kp, ks, *fracture_fad(kp, ks, interaction, reference, ys, toughness,
                     cutoff), series, a, c, depth_ratio, reference_multiplier])
    return rows


HIC_CIRC_OUTPUT = (*HIC_OUTPUT, "equivalent_wall_mm", "equivalent_face", "part5_circumferential_limit_mpa")


def hic_circumferential(indications, wall, diameter, factor, mawp, rsf, charging, fracture_cases, spacing,
                        controlled, allowable, el, ec, component, pipe_y):
    """Apply the Part 5 circumferential gate to the equivalent HIC wall for each group."""
    if component not in ("Vessel", "Piping"):
        raise ValueError("Select an applicable cylindrical vessel or straight pipe.")
    return hic_groups(indications, wall, diameter, factor, mawp, rsf, charging, fracture_cases, None, spacing,
                      controlled, circumferential_basis=(allowable, el, ec, component, pipe_y))


HYDROGEN_INDICATIONS = ("indication", "type", *HIC_COLUMNS[1:])
HYDROGEN_GEOMETRY = ("indication", "face", "projection_mm", "projection_limit_mm", "sound_wall_mm",
                     "crown_cracked", "periphery_cracked", "vented", "basis")
HYDROGEN_OUTPUT = ("indication", "damage_type", "axial_length_mm", "circ_extent_mm", "through_extent_mm",
                   "inside_ligament_mm", "outside_ligament_mm", "interacting_indications", "fracture_status",
                   "equivalent_lta_mpa", "basis", "status", "cluster", "cluster_axial_length_mm",
                   "cluster_circ_extent_mm", "cluster_through_extent_mm", "nearest_through_wall_gap_mm",
                   "blister_code_projection_limit_mm")


def hydrogen_advanced(indications, blisters, fracture_cases, wall, diameter, mawp, allowable, rsf, spacing,
                      controlled, pressure_basis):
    """Route advanced hydrogen damage and screen isolated, uncracked vented blisters."""
    wall = number(wall, "Future wall thickness (mm)", positive=True)
    diameter = number(diameter, "Future inside diameter (mm)", positive=True)
    mawp = number(mawp, "Base MAWP (MPa)", positive=True)
    spacing = number(spacing, "Qualified interaction spacing (mm)", positive=True)
    checked = {row[0]: row[-1] for row in fracture_batch(fracture_cases)} if fracture_cases.strip() else {}
    blister_data = {row[0].strip(): row[1:] for row in _named_rows(blisters, HYDROGEN_GEOMETRY)} if blisters.strip() else {}
    records = {}
    for name, kind, *raw in _named_rows(indications, HYDROGEN_INDICATIONS, 1500):
        values = [number(value, label) for value, label in zip(raw, HIC_COLUMNS[1:])]
        x1, x2, y1, y2, d1, d2, weld, dis = values
        if kind not in ("hic", "sohic", "blister") or not (x1 < x2 and y1 < y2 and 0 <= d1 < d2 <= wall and min(weld, dis) >= 0):
            raise ValueError(f"{name}: enter a recognized damage type and ordered extents within the wall.")
        records[name.strip()] = (kind, *values)
    if checked.keys() - {f"{key}-{side}" for key in records for side in ("axial", "circ")}:
        raise ValueError("Use an inspection ID with an -axial or -circ suffix for each fracture case.")
    if blister_data.keys() - {key for key, row in records.items() if row[0] == "blister"}:
        raise ValueError("Use blister geometry IDs that correspond to blister indications.")
    neighbors = defaultdict(dict)
    for (name, (_, x1, x2, y1, y2, d1, d2, *_)), (other, (_, a, b, c, d, lower, upper, *_)) in \
            combinations(records.items(), 2):
        if math.hypot(max(0., a - x2, x1 - b), max(0., c - y2, y1 - d)) < spacing:
            neighbors[name][other] = neighbors[other][name] = max(0., lower - d2, d1 - upper)
    clusters = {}
    for name in records:
        if name in clusters:
            continue
        group, pending = {name}, [name]
        while pending:
            new = set(neighbors[pending.pop()]) - group
            group.update(new)
            pending.extend(new)
        extents = [max(records[key][col+1] for key in group) - min(records[key][col] for key in group)
                   for col in (1, 3, 5)]
        for key in group:
            clusters[key] = [f"H-{min(group)}", *extents]
    rows = []
    for name, (kind, x1, x2, y1, y2, d1, d2, weld, dis) in records.items():
        nearby = neighbors[name]
        both = [checked.get(f"{name}-{side}") for side in ("axial", "circ")]
        fracture = ("Outside FAD" if "Outside FAD" in both else "Both directions inside FAD at entered load"
                    if all(both) else "Two qualified fracture cases required")
        axial, circum, depth = x2 - x1, y2 - y1, d2 - d1
        outside = wall - d2
        limit, projection_code, basis = None, None, pressure_basis.strip() if any(both) else ""
        if any(both) and not basis:
            raise ValueError("Record the applied pressure/load basis and toughness basis for the fracture cases.")
        if nearby:
            status = "Interacting indications require a combined Level 3 geometry and load model"
        elif kind == "sohic" or (kind == "hic" and max(d1, outside) < .2 * wall):
            status = "Advanced fracture and collapse assessment required"
        elif kind == "hic":
            status = "Use the Part 7 HIC grouping and circumferential calculation"
        elif name not in blister_data:
            status = "Supply the blister projection, ligament and crack inspection results"
        else:
            face, projection, projection_limit, ligament, crown, periphery, vented, blister_basis = blister_data[name]
            if face not in ("Inside", "Outside") or {crown, periphery, vented} - {"yes", "no"} or not blister_basis.strip():
                raise ValueError(f"{name}: enter the blister face, yes/no inspection flags and projection basis.")
            projection = number(projection, "Blister projection (mm)", minimum=0)
            projection_code = .1 * min(axial, circum)
            projection_limit = (min(projection_code, number(projection_limit, "Optional lower projection limit (mm)", positive=True))
                                if projection_limit.strip() else projection_code)
            ligament = number(ligament, "Remaining sound wall (mm)", positive=True)
            if ligament >= wall:
                raise ValueError(f"{name}: blister sound wall must be smaller than the future wall.")
            basis = blister_basis.strip()
            if crown == "yes" or periphery == "yes" or vented != "yes" or not controlled or weld <= max(2*wall, 25):
                status = "Crack, venting, damage control or weld proximity requires separate assessment"
            elif projection <= projection_limit:
                status = "Within supplied projection limit. Complete the blister service and applicability checks."
            else:
                assessment = part5_local_thin_area(1, "SI (mm, MPa)", diameter, wall, 0, 0, circum, dis, 1, 1,
                    mawp, mawp, rsf, minimum=ligament, length=axial, vessel_allowable=allowable)
                limit, status = assessment["assessment_mawp"], assessment["status"]
        rows.append([name, kind, axial, circum, depth, d1, outside, "; ".join(sorted(nearby)), fracture, limit, basis,
                     status, *clusters[name], min(nearby.values(), default=None), projection_code])
    return rows


METHOD_C_LOADS = ("case", "category", "cycles", "actual_range", "range_limit", "alternating_stress_basis_mpa",
                  "fatigue_factor", "temperature_factor")
METHOD_C_DERIVED_OUTPUT = (*METHOD_C_LOADS, "equivalent_alternating_stress_mpa", "allowable_cycles", "cycle_usage",
                           "total_cycle_usage", "status")


def fatigue_method_c_derived(loads, curve, allowable_membrane):
    """Derive category life from the qualified alternating-stress fatigue curve."""
    allowable = number(allowable_membrane, "Allowable membrane stress (MPa)", positive=True)
    sn = _sn_curve(curve)
    rows = []
    for name, category, *raw in _named_rows(loads, METHOD_C_LOADS):
        if category not in FATIGUE_SCREEN_CATEGORIES:
            raise ValueError(f"{name}: unknown fatigue screening category.")
        cycles, amplitude, limit, stress, factor, thermal = [number(value, field, minimum=0)
            for value, field in zip(raw, METHOD_C_LOADS[2:])]
        if min(factor, thermal) <= 0 or (category != "full_pressure" and (not limit or (amplitude and not stress))):
            raise ValueError(f"{name}: supply positive screening factors and the applicable category range and stress basis.")
        equivalent = (1.5 * allowable if category == "full_pressure" else stress) * factor * thermal
        # The input curve uses alternating stress (amplitude), even though the shared interpolator is unit-agnostic.
        life, damage = _sn_damage(sn, cycles, equivalent)
        rows.append([name, category, cycles, amplitude, limit, stress, factor, thermal, equivalent, life, damage])
    total = math.fsum(row[-1] for row in rows)
    return [row + [total, "Above entered range limit" if row[4] and row[3] > row[4] else
                   "Combined cycle damage exceeds one" if total > 1 else "Within evaluated screen"] for row in rows]


DENT_SHAPE_COLUMNS = ("quadrant", "ax_area_15_mm2", "tr_area_15_mm2", "ax_area_30_mm2", "ax_area_75_mm2",
                      "ax_area_85_mm2", "tr_area_75_mm2", "ax_len_15_mm", "ax_len_30_mm", "ax_len_50_mm",
                      "ax_len_75_mm", "ax_len_85_mm", "tr_len_15_mm", "tr_len_70_mm", "tr_len_75_mm",
                      "tr_len_80_mm", "tr_len_85_mm", "ax_area_10_mm2", "ax_len_10_mm")
DENT_SHAPE_LOADS = ("block", "dent_class", "pmin_fraction", "pmax_fraction", "cycles", "log10_a", "b",
                    "lambda_low", "lambda_high", "source")
DENT_SHAPE_RESULTS = (*DENT_SHAPE_LOADS, "quadrant", "maximum_restraint", "measurement_pressure_fraction",
                      "low_factor", "high_factor", "pressure_weight", "shape_parameter", "life_cycles",
                      "governing_bin_cycles", "bin_damage", "total_damage")


def _dent_shape_life(low, high, material, weight, log_a, exponent):
    shape = (weight * low + (1 - weight) * high) * material
    if shape <= 0:
        raise ValueError("Dent shape parameter is outside the supported domain.")
    return shape, 10**(log_a + exponent * math.log10(shape))


def dent_shape_fatigue(profiles, pressure_bins, diameter, wall, depth, smys, measurement_pressure, qualified):
    """API 1183 shallow restrained and unrestrained plain-dent shape fatigue."""
    if not qualified:
        raise ValueError("Confirm a qualified single-peak plain dent and source-matched pressure-bin coefficients.")
    diameter, wall, depth, smys = [number(value, name, positive=True) for value, name in zip((diameter, wall, depth, smys),
                                 ("Outside diameter (mm)", "Wall (mm)", "Dent deformation (mm)", "SMYS (MPa)"))]
    measured = number(measurement_pressure, "Measurement pressure fraction of PSMYS", minimum=0)
    if measured > 1 or wall >= diameter / 2 or depth >= diameter:
        raise ValueError("Check pipe geometry and measurement pressure fraction.")
    quadrants, restraint = {}, []
    shallow = depth / diameter < (.04 if diameter <= 12.75 * 25.4 else .025)
    for name, *raw in _named_rows(profiles, DENT_SHAPE_COLUMNS, 4):
        p = dict(zip(DENT_SHAPE_COLUMNS[1:], (number(value, field, minimum=0)
                     for value, field in zip(raw, DENT_SHAPE_COLUMNS[1:]))))
        al15, al30, al50, al75, al85 = (p[f"ax_len_{suffix}_mm"] for suffix in (15, 30, 50, 75, 85))
        tl15, tl70, tl75, tl80, tl85 = (p[f"tr_len_{suffix}_mm"] for suffix in (15, 70, 75, 80, 85))
        aa15, aa30, aa75, aa85 = (p[f"ax_area_{suffix}_mm2"] for suffix in (15, 30, 75, 85))
        if not (al15 >= al30 >= al50 >= al75 > 0 and al75 >= al85 and tl15 >= tl70 >= tl75 >= tl80 > 0
                and tl80 >= tl85 and aa15 >= aa30 >= aa75 > 0 and aa75 >= aa85):
            raise ValueError(f"{name}: lengths and areas must decrease toward the apex. Check the required positive dimensions.")
        restraint.append(_dent_restraint(aa15, p["tr_area_15_mm2"], al15, al30, al50, tl70, tl80))
        restrained_low = (math.sqrt(aa30 * aa75) / (wall * al75))**1.5 * math.sqrt(al75 / tl75)
        restrained_high = 10 * math.sqrt(tl15 / al15) if shallow else None
        if not shallow and p["ax_area_10_mm2"] >= aa15 and p["ax_len_10_mm"] >= al15:
            restrained_high = (p["ax_area_10_mm2"] / (p["ax_len_10_mm"] * al75))**.75 * tl75 / al75
        quadrants[name] = (restrained_low, restrained_high, aa75, aa85, p["tr_area_75_mm2"],
                           al75, al85, tl75, tl85)
    if set(quadrants) != {"US-CW", "US-CCW", "DS-CW", "DS-CCW"}:
        raise ValueError("Supply one profile for each US/DS and CW/CCW quadrant.")
    peak = max(restraint)
    restrained_class = "shallow_restrained" if shallow else "deep_restrained"
    classes = {"unrestrained"} if peak < 15 else {restrained_class} if peak > 25 else {"unrestrained", restrained_class}
    estimates = defaultdict(list)
    for name, dent_class, pmin, pmax, cycles, log_a, b, lam_l, lam_h, source in _records(pressure_bins, DENT_SHAPE_LOADS, 1000):
        if dent_class not in classes or not source.strip():
            raise ValueError(f"{name}: supply the coefficient source and all applicable classes ({', '.join(sorted(classes))}).")
        pmin = number(pmin, "Minimum pressure fraction", minimum=0)
        pmax = number(pmax, "Maximum pressure fraction", positive=True)
        cycles = number(cycles, "Applied cycles", minimum=0)
        log_a, b = number(log_a, "Base-10 intercept"), number(b, "Shape-life exponent")
        restrained = dent_class == restrained_class
        lam_l = number(lam_l, "Annex G low-pressure scale", positive=True)
        lam_h = number(lam_h, "Annex G high-pressure scale", positive=True)
        if pmax > 1 or not .1 - 1e-12 <= pmax - pmin <= .8 + 1e-12 or b >= 0:
            raise ValueError(f"{name}: enter a qualified cycle spanning 10% to 80% PSMYS and a negative exponent.")
        weight = 1.5685 - 2.3053 * (.5 * (pmax**2 - pmin**2))**(1 / 3)
        material = (smys / 358)**(4 if restrained else 8)
        if restrained:
            material *= (diameter / wall)**.25
        if any(row[1] == dent_class for row in estimates[name]):
            raise ValueError(f"{name}: duplicate coefficient row for {dent_class}.")
        if estimates[name] and estimates[name][0][2:5] != [pmin, pmax, cycles]:
            raise ValueError(f"{name}: pressure fractions and cycle count must agree across the two classes.")
        for quadrant, (low, high, aa75, aa85, ta75, al75, al85, tl75, tl85) in quadrants.items():
            if restrained and high is None:
                raise ValueError(f"{quadrant}: deep restrained assessment requires the 10% axial area and length.")
            if not restrained:
                if min(aa85, ta75, al85, tl85) <= 0:
                    raise ValueError(f"{quadrant}: unrestrained assessment requires the additional 75% and 85% areas and lengths.")
                low = 1e4 * lam_l * (aa85 * aa75 / (diameter * wall**2 * al75))**1.2 * (al85 / tl85)**1.5
                high = 1e4 * lam_h * (aa75 * ta75 / (diameter * wall * al75 * tl75))**1.2 * (al75 / tl75)**1.5
            try:
                shape, life = _dent_shape_life(low, high, material, weight, log_a, b)
            except ValueError as error:
                raise ValueError(f"{name}/{quadrant}: {error}") from None
            estimates[name].append([name, dent_class, pmin, pmax, cycles, log_a, b, lam_l, lam_h, source, quadrant, peak,
                                    measured, low, high, weight, shape, life])
    result, total = [], 0.
    for name, group in estimates.items():
        if {row[1] for row in group} != classes:
            raise ValueError(f"{name}: the transition band requires coefficients and results for both dent classes.")
        life = min(row[-1] for row in group)
        damage = group[0][4] / life
        total += damage
        result.extend(row + [life, damage] for row in group)
    return [row + [total] for row in result]


FRONT_NODES = ("depth_mm", "half_length_mm", "k_depth_per_mpa", "k_surface_per_mpa", "reference_per_mpa")
FRONT_OUTPUT = (*GROWTH_COLUMNS, "cycles_applied", "initial_depth_mm", "initial_half_length_mm", "final_depth_mm",
                "final_half_length_mm", "delta_k_depth", "delta_k_surface", "final_lr", "final_kr", "status")


def fatigue_growing_front(blocks, geometry, depth, half_length, c_depth, c_surface, exponent, threshold,
                          yield_strength, toughness, cutoff):
    """Grow both crack dimensions with two qualified, size-dependent K solutions."""
    nodes = {}
    for row in _records(geometry, FRONT_NODES, 10000):
        a, c, *values = [number(value, name, positive=True) for value, name in zip(row, FRONT_NODES)]
        if (a, c) in nodes:
            raise ValueError("Use unique crack-front grid nodes.")
        nodes[a, c] = values
    grid = _CrackGrid(nodes)
    state = (number(depth, "Initial depth (mm)", positive=True), number(half_length, "Initial half-length (mm)", positive=True))
    maxima = grid.depths[-1], grid.lengths[-1]
    axes = grid.depths, grid.lengths
    constants = (1000 * number(c_depth, "Depth Paris coefficient (m/cycle)", positive=True),
                 1000 * number(c_surface, "Surface Paris coefficient (m/cycle)", positive=True))
    exponent = number(exponent, "Paris exponent", positive=True)
    threshold = number(threshold, "Threshold (MPa√m)", minimum=0)
    grid.sample(*state)
    rows = []
    for block, cycles, minimum, maximum in _named_rows(blocks, GROWTH_COLUMNS):
        cycles = number(cycles, "Applied cycles", minimum=0)
        minimum, maximum = number(minimum, "Minimum tensile stress", minimum=0), number(maximum, "Maximum tensile stress", minimum=0)
        if minimum > maximum:
            raise ValueError(f"{block}: minimum stress exceeds maximum stress.")
        stress_range = maximum - minimum

        def values(point):
            return grid.sample(*(min(x, bound) for x, bound in zip(point, maxima)))

        def rates(point):
            return tuple(coefficient * dk**exponent if dk >= threshold else 0.
                         for coefficient, dk in zip(constants, (item * stress_range for item in values(point)[:2])))

        def advance(point, duration):
            start_rate = rates(point)
            midpoint = tuple(x + .5 * duration * speed for x, speed in zip(point, start_rate))
            return tuple(x + duration * speed for x, speed in zip(point, rates(midpoint)))

        def check(point):
            ka, kc, reference = values(point)
            lr, kr, _, fad_status = fracture_fad(max(ka, kc) * maximum, 0, 1, reference * maximum,
                                                yield_strength, toughness, cutoff)
            outside = fad_status == "Outside FAD"
            edge = any(x >= bound for x, bound in zip(point, maxima))
            return ("FAD limit reached" if outside else "Qualified grid limit reached" if edge else ""), lr, kr

        initial, elapsed, step = state, 0., cycles
        status, _, _ = check(state)
        for _ in range(25000):
            if status or elapsed >= cycles:
                break
            step = min(step, cycles - elapsed)
            # Limit large trial steps before evaluating the clipped geometry.
            velocity = rates(state)
            step = min(step, *(0.02 * size / speed if speed else math.inf for size, speed in zip(state, velocity)))
            for size, speed, axis in zip(state, velocity, axes):
                if speed:
                    step = min(step, 1.25 * (axis[bisect_right(axis, size)] - size) / speed)
            full = advance(state, step)
            midpoint = advance(state, step / 2)
            half = advance(midpoint, step / 2)
            error = max(abs(x - y) / max(1., size) for x, y, size in zip(full, half, state))
            if error > 1e-8:
                step /= 2
                if elapsed + step == elapsed:
                    raise ValueError(f"{block}: crack growth integration cannot resolve a cycle increment.")
                continue
            at_midpoint = check(advance(advance(state, step / 4), step / 4))[0]
            status = at_midpoint or check(half)[0]
            if status:
                low, high = 0., step / 2 if at_midpoint else step
                for _ in range(40):
                    mid = (low + high) / 2
                    trial = advance(advance(state, mid / 2), mid / 2)
                    if check(trial)[0]:
                        high = mid
                    else:
                        low = mid
                status = check(advance(advance(state, high / 2), high / 2))[0]
                half = advance(advance(state, low / 2), low / 2)
                step = low
            state, elapsed = half, elapsed + step
            step *= 2
        else:
            raise ValueError(f"{block}: crack growth exceeded the integration budget.")
        ka, kc, _ = values(state)
        _, lr, kr = check(state)
        rows.append([block, cycles, minimum, maximum, elapsed, *initial, *state, stress_range * ka,
                     stress_range * kc, lr, kr, status or "Block complete"])
        if status:
            break
    return rows


MULTIMODE_BLOCKS = ("block", "mode", "current_m_s", "exposure_hours", "modal_fraction")
MODAL_CURVE = ("mode", *VIV_CURVE)
MULTIMODE_OUTPUT = (*MULTIMODE_BLOCKS, "station_fraction", "frequency_hz", "reduced_velocity", "antinode_amplitude_m",
                    "stress_range_mpa", "cycles", "allowable_cycles", "damage", "total_station_damage",
                    "governing_station_damage")
WAVE_BLOCKS = ("block", "period_s", "near_pipe_wave_velocity_m_s", "current_m_s", "hours", "water_density_kg_m3",
               "drag_coefficient", "inertia_coefficient", "modal_damping_ratio")
WAVE_OUTPUT = (*WAVE_BLOCKS, "station_fraction", "modes", "drag_harmonic_n_m", "inertia_harmonic_n_m",
               "displacement_amplitude_m", "stress_range_mpa", "cycles", "allowable_cycles", "damage",
               "total_station_damage", "governing_station_damage")
SPAN_MODAL_HISTORY = ("time_s", "mode", "signed_modal_displacement_m")
SPAN_MODAL_CYCLES = ("station_fraction", "range_mpa", "mean_mpa", "cycles", "allowable_cycles", "damage", "total_damage")


def _span_modes(length, diameter, wall, modulus, mass, compression, modes):
    model = free_span(length, diameter, wall, modulus, mass, 0, compression)
    if model[8] is None:
        raise ValueError("The beam model reaches its first Euler load.")
    length, ei = model[0], float(modulus) * 1e9 * model[2]
    values = {}
    for mode in modes:
        k = mode * math.pi / length
        values[mode] = k, math.sqrt((ei * k**4 - float(compression) * k**2) / float(mass))
    return values


def _span_fatigue(sn, cycles, stress):
    # Assign the lowest tabulated stress life to smaller nonzero ranges as a conservative bound.
    return _sn_damage(sn, cycles, max(stress, math.exp(sn[0][0])) if stress > 0 else 0)


def _station_totals(rows):
    totals = defaultdict(float)
    for station, row in rows:
        totals[station] += row[-1]
    governing = max(totals.values())
    return [row + [totals[station], governing] for station, row in rows]


def span_viv_multimode(blocks, response, sn, length, diameter, wall, modulus, mass, compression):
    """Evaluate Mode 1–9 in independently established, non-overlapping time fractions."""
    curves = defaultdict(list)
    for raw in _records(response, MODAL_CURVE):
        mode, reduced, amplitude = [number(value, name, minimum=0) for value, name in zip(raw, MODAL_CURVE)]
        if mode not in range(1, 10) or not reduced:
            raise ValueError("Use Mode 1–9 and positive reduced velocities.")
        curves[int(mode)].append((reduced, amplitude))
    for mode, points in curves.items():
        points.sort()
        if len(points) < 2 or any(a[0] == b[0] for a, b in zip(points, points[1:])):
            raise ValueError(f"Mode {mode} needs at least two distinct reduced velocity points.")
    dynamics = _span_modes(length, diameter, wall, modulus, mass, compression, curves)
    fatigue = _sn_curve(sn)
    diameter, modulus = float(diameter), float(modulus)
    seen, exposures, rows = set(), {}, []
    for name, *raw in _records(blocks, MULTIMODE_BLOCKS, 500):
        mode, speed, hours, fraction = [number(value, col, minimum=0) for value, col in zip(raw, MULTIMODE_BLOCKS[1:])]
        if mode not in dynamics or (name, mode) in seen or fraction > 1:
            raise ValueError(f"{name}: use a unique qualified mode and a time fraction between zero and one.")
        seen.add((name, mode))
        other_speed, other_hours, used = exposures.get(name, (speed, hours, 0.))
        if (speed, hours) != (other_speed, other_hours) or used + fraction > 1 + 1e-12:
            raise ValueError(f"{name}: repeated blocks need the same current and hours with time fractions summing to at most one.")
        exposures[name] = speed, hours, used + fraction
        k, omega = dynamics[mode]
        f = omega / math.tau
        reduced = speed / (f * diameter)
        amplitude = diameter * _interpolate(curves[mode], reduced) if speed and hours and fraction else 0.
        cycles = f * hours * 3600 * fraction if amplitude else 0.
        for station in (i / 180 for i in range(181)):
            stress = modulus * 1000 * diameter * amplitude * k**2 * abs(math.sin(mode * math.pi * station))
            stress = 0. if stress < 1e-10 else stress
            life, damage = _span_fatigue(fatigue, cycles, stress)
            rows.append((station, [name, int(mode), speed, hours, fraction, station, f, reduced, amplitude, stress, cycles, life, damage]))
    return _station_totals(rows)


def span_wave_response(blocks, sn, length, diameter, wall, modulus, mass, compression, maximum_mode):
    """Calculate in-line first-harmonic Morison response for regular waves and steady collinear current."""
    count = number(maximum_mode, "Highest mode", positive=True)
    if count not in range(1, 10):
        raise ValueError("Use a highest mode from 1 through 9.")
    modes = range(1, int(count) + 1, 2)
    dynamics = _span_modes(length, diameter, wall, modulus, mass, compression, modes)
    fatigue = _sn_curve(sn)
    diameter, modulus, mass = map(float, (diameter, modulus, mass))
    harmonics = [math.cos(math.tau * i / 256) for i in range(256)]
    rows = []
    for name, *raw in _named_rows(blocks, WAVE_BLOCKS, 500):
        period, velocity, current, hours, rho, cd, cm, damping = [number(value, col, minimum=0)
            for value, col in zip(raw, WAVE_BLOCKS[1:])]
        if min(period, rho, damping) <= 0 or damping >= 1:
            raise ValueError(f"{name}: use positive period, density and damping below one.")
        omega = math.tau / period
        relative = [current + velocity * x for x in harmonics]
        drag = rho * cd * diameter * math.fsum(v * abs(v) * x for v, x in zip(relative, harmonics)) / len(harmonics)
        inertia = rho * cm * (math.pi * diameter**2 / 4) * velocity * omega
        # u = U + V cos(wt); acceleration is represented by the imaginary part in Re(phasor*e**iwt).
        load = complex(drag, inertia)
        response = {mode: (4 * load / (mode * math.pi * mass)) /
                    complex(frequency**2 - omega**2, 2 * damping * frequency * omega)
                    for mode, (_, frequency) in dynamics.items()}
        cycles = hours * 3600 / period if velocity else 0.
        for station in (i / 180 for i in range(181)):
            displacement = {mode: amplitude * math.sin(mode * math.pi * station) for mode, amplitude in response.items()}
            curvature = sum(dynamics[mode][0]**2 * value for mode, value in displacement.items())
            stress = modulus * 1000 * diameter * abs(curvature)
            stress = 0. if stress < 1e-10 else stress
            life, damage = _span_fatigue(fatigue, cycles, stress)
            row = [name, period, velocity, current, hours, rho, cd, cm, damping, station, int(count), drag, inertia,
                   abs(sum(displacement.values())), stress, cycles, life, damage]
            rows.append((station, row))
    return _station_totals(rows)


def _rainflow_ranges(history):
    points = [history[0]]
    for value in history[1:]:
        if value != points[-1]:
            points.append(value)
    reversals = [points[0]]
    for a, b, c in zip(points, points[1:], points[2:]):
        if (b - a) * (c - b) < 0:
            reversals.append(b)
    if len(points) > 1:
        reversals.append(points[-1])
    stack = []
    for value in reversals:
        stack.append(value)
        while len(stack) >= 3:
            a, b, c = stack[-3:]
            old_range = abs(b - a)
            if abs(c - b) < old_range:
                break
            count = .5 if len(stack) == 3 else 1.
            yield old_range, (a + b) / 2, count
            if count == .5:
                stack.pop(0)
            else:
                del stack[-3:-1]
    for a, b in zip(stack, stack[1:]):
        yield abs(b-a), (a+b)/2, .5


def span_simultaneous_fatigue(modal_history, sn, length, diameter, modulus, station, repetitions):
    """Superpose concurrent signed modal histories in one plane and rainflow-count the local stress."""
    length = number(length, "Span length (m)", positive=True)
    diameter = number(diameter, "Pipe diameter (m)", positive=True)
    modulus = number(modulus, "Elastic modulus (GPa)", positive=True)
    station = number(station, "Station fraction", minimum=0)
    repeats = number(repetitions, "Number of representative repeats", positive=True)
    if station > 1 or repeats < 1:
        raise ValueError("Use a station fraction at most one and at least one repetition.")
    modes = defaultdict(dict)
    for raw in _records(modal_history, SPAN_MODAL_HISTORY, 24000):
        time, mode, amplitude = [number(value, field) for value, field in zip(raw, SPAN_MODAL_HISTORY)]
        if time < 0 or mode not in range(1, 10) or time in modes[mode]:
            raise ValueError("Use nonnegative time, Mode 1–9 and a single sample per time and mode.")
        modes[mode][time] = amplitude
    timestamps = sorted(next(iter(modes.values())))
    time_set = set(timestamps)
    if len(timestamps) < 3 or any(series.keys() != time_set for series in modes.values()):
        raise ValueError("Each included mode must cover the same three or more timestamps.")
    if repeats > 1 and any(not math.isclose(series[timestamps[0]], series[timestamps[-1]], abs_tol=1e-10)
                           for series in modes.values()):
        raise ValueError("Repeated modal records must start and end at the same displacement for every mode.")
    factors = {mode: modulus * 500 * diameter * (mode*math.pi/length)**2 * math.sin(mode*math.pi*station)
               for mode in modes}
    history = [math.fsum(factors[mode] * series[time] for mode, series in modes.items()) for time in timestamps]
    if max(history) - min(history) < 1e-10:
        return [[station, 0., history[0], 0., None, 0., 0.]]
    if repeats > 1:
        history = history[:-1]
        origin = history.index(max(history))
        history = history[origin:] + history[:origin+1]
    fatigue = _sn_curve(sn)
    rows = []
    for stress_range, mean, count in _rainflow_ranges(history):
        count *= repeats
        life, damage = _span_fatigue(fatigue, count, stress_range)
        rows.append([station, stress_range, mean, count, life, damage])
    total = math.fsum(row[-1] for row in rows)
    return [row + [total] for row in rows]


VIV_BENCHMARK = ("case", "quantity", "units", "measured", "predicted", "reference", "tolerance_percent")
VIV_BENCHMARK_OUTPUT = (*VIV_BENCHMARK, "signed_error_percent", "status")


def span_benchmark(cases):
    """Compare predicted response to a named experimental quantity on the same basis."""
    rows = []
    for name, quantity, units, measured, predicted, source, tolerance in _named_rows(cases, VIV_BENCHMARK):
        if not quantity.strip() or not units.strip() or not source.strip():
            raise ValueError(f"{name}: identify the measured quantity, units and source.")
        observed = number(measured, "Measured response", positive=True)
        modeled = number(predicted, "Predicted response", minimum=0)
        allowed = number(tolerance, "Comparison tolerance (percent)", minimum=0)
        error = 100 * (modeled - observed) / observed
        rows.append([name, quantity, units, observed, modeled, source, allowed, error,
                     "Within entered tolerance" if abs(error) <= allowed else "Outside entered tolerance"])
    return rows

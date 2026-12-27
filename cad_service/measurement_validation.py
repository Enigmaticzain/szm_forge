"""Small independent checks for CAD observations. All lengths in mm unless named SI."""
from __future__ import annotations

import math
from .bom_validation import (box_volume, equal, expanded_sources, number, positive, require,
                             source_density, validate_bom)


def vector(value, field):
    require(isinstance(value, list) and len(value) == 3 and all(map(number, value)), f"invalid {field}")
    return value


def close3(actual, reference, field, tol):
    for v, expected in zip(vector(actual, field), reference):
        equal(v, expected, field, absolute=tol)


def bounds(value, *, suffix="_mm", resolution=1e-4):
    require(isinstance(value, dict), "missing bounds")
    lo, hi = (vector(value.get(k + suffix), k) for k in ("min", "max"))
    require(all(a <= b for a, b in zip(lo, hi)), "inverted bounds")
    size = [b - a for a, b in zip(lo, hi)]
    require(number(math.hypot(*size)), "nonfinite box diagonal")
    # Endpoints and derived fields are rounded independently. Two endpoints
    # contribute one last-place unit plus half a unit for the reported size.
    if "size" + suffix in value:
        close3(value["size" + suffix], size, "size", 1.51 * resolution)
    if "center_mm" in value:
        close3(value["center_mm"], [a/2+b/2 for a, b in zip(lo, hi)], "center", 1.01 * resolution)
    if "diagonal_mm" in value:
        equal(value["diagonal_mm"], math.hypot(*size), "diagonal", absolute=2.24 * resolution)
    return lo, hi


def check_scalar(kind, value, document):
    """Only assert an analytic reference for box solids with declared dimensions."""
    spec = document["spec"]
    if spec.get("kind") == "box":
        parts = [{"spec": spec, "density_kg_m3": document.get("density_kg_m3")}]
    elif spec.get("kind") == "assembly":
        parts = expanded_sources(document)
    else:
        if kind == "mass":
            positive(document.get("density_kg_m3"), "source density")
        return
    require(document.get("unit", "mm") == "mm", "unsupported unit")
    densities = [source_density(item, document.get("density_kg_m3")) for item in parts]
    if kind == "mass":
        require(None not in densities, "mass requires all densities")
    if not all(item["spec"].get("kind") == "box" for item in parts):
        return
    volumes = [box_volume(item["spec"]) for item in parts]
    if kind == "volume":
        # Older single mesh observations stored only four fractional mm³ digits.
        tol = 5.01e-5 if spec["kind"] == "box" else len(parts)*5.01e-7
        equal(value["volume_mm3"], math.fsum(volumes), "analytic box volume", absolute=tol)
    else:
        mass = math.fsum(v * 1e-9 * d for v, d in zip(volumes, densities))
        tol = 5.01e-7 if spec["kind"] == "box" else math.fsum(densities)*5.01e-16
        equal(value["mass_kg"], mass, "density-derived box mass", absolute=tol)


def inertia(value):
    """Check a central tensor in kg m², including all principal triangle inequalities."""
    import numpy as np
    require(isinstance(value, list) and len(value) == 3, "invalid inertia tensor")
    matrix = np.array([vector(row, "inertia row") for row in value], dtype=float)
    magnitude = float(np.max(np.abs(matrix)))
    # Source tensors are rounded to 12 decimal places. A 3x3 perturbation
    # has spectral norm at most 3 times the per-entry rounding error.
    tol = 1.51e-12 + 1e-12 * magnitude
    require(np.allclose(matrix, matrix.T, atol=tol, rtol=0), "asymmetric inertia tensor")
    try:
        moments = np.linalg.eigvalsh(matrix)
    except np.linalg.LinAlgError as exc:
        raise ValueError("invalid inertia eigenvalues") from exc
    require(np.isfinite(moments).all() and moments[0] >= -tol and moments[2] > 0
            and moments[2] - moments[1] <= moments[0] + 3*tol, "inadmissible principal inertia")
    return matrix


def _mesh_component(value, mesh, density):
    """Compare the display observation to the actual local solid before reuse.

    A tessellated cylinder need not integrate to its ideal analytic volume.
    Compare like with like, allowing half a display increment plus floating
    point roundoff. Never use tolerances supplied by the producer itself.
    """
    import numpy as np
    require(mesh.is_volume and value.get("watertight") is True, "invalid mesh solid")
    require(type(value.get("triangles")) is int and value["triangles"] == len(mesh.faces),
            "inconsistent triangle count")
    props = mesh.mass_properties
    volume = positive(float(props["volume"]), "mesh volume")
    area = positive(float(mesh.area), "mesh area")
    half_step = 5.01e-5  # length, volume and area each have four decimal places
    equal(value.get("volume_mm3"), volume, "mesh volume", absolute=half_step)
    equal(value.get("surface_area_mm2"), area, "mesh area", absolute=half_step)
    close3(value.get("center_of_mass_mm"), props["center_mass"].tolist(), "mesh center", half_step)
    box = value.get("bounding_box_mm")
    lo, hi = mesh.bounds
    require(isinstance(box, dict), "missing mesh bounds")
    for key, reference in (("min", lo), ("max", hi), ("size", hi-lo)):
        close3(box.get(key), reference.tolist(), "mesh " + key, half_step)

    def tensor(key, expected, tolerance):
        rows = value.get(key)
        require(isinstance(rows, list) and len(rows) == 3, "invalid " + key)
        for row, ref in zip(rows, expected.tolist()):
            close3(row, ref, key, tolerance)

    geometric = np.asarray(props["inertia"]) / mesh.density
    tensor("inertia_tensor_mm5", geometric, 5.01e-3)
    if density is None:
        require(all(value.get(k) is None for k in ("mass_kg", "inertia_kg_m2",
                "inertia_kg_mm2", "principal_inertia_kg_mm2")), "mass evidence without density")
        return
    mass = positive(volume*1e-9*positive(density, "density"), "mesh mass")
    equal(value.get("mass_kg"), mass, "mesh mass", absolute=5.01e-7)
    require(value["mass_kg"] >= 0, "negative mesh mass")
    si = geometric*density*1e-15
    tensor("inertia_kg_m2", si, 5.01e-13)
    # For light parts the displayed mass or tensor can round to zero.
    # Check admissibility at working precision, never promote a rounded zero.
    inertia(si.tolist())
    kg_mm2 = geometric*density*1e-9
    tensor("inertia_kg_mm2", kg_mm2, 5.01e-4)
    close3(value.get("principal_inertia_kg_mm2"), np.linalg.eigvalsh(kg_mm2).tolist(),
           "mesh principal inertia", 5.01e-4)


def measurement(value, density, spec, *, summary=False, component_mesh=None):
    require(isinstance(value, dict), "missing measurement")
    exact = value.get("geometry_representation") == "exact_brep"
    method = ("opencascade", "exact_brep", "OpenCascade_GProp") if exact else (
        "manifold", "triangulated_solid", "mesh_integration")
    require((value.get("kernel"), value.get("geometry_representation"), value.get("measurement_method"))
            == method, "inconsistent measurement provenance")
    units = value.get("units")
    require(isinstance(units, dict) and all(units.get(k) == v for k, v in {
        "length": "mm", "area": "mm^2", "volume": "mm^3", "mass": "kg",
        "density": "kg/m^3", "inertia_kg_m2": "kg*m^2"}.items()), "incorrect measurement units")
    if not summary:
        require(value.get("exact") is exact and "density_kg_m3" in value
                and (density is None or number(value["density_kg_m3"]))
                and value["density_kg_m3"] == density,
                "representation or density mismatch")
        require(value.get("frame") == {"handedness": "right", "center_of_mass": "world",
                                       "inertia_origin": "center_of_mass", "inertia_axes": "world_xyz"},
                "unexpected measurement frame")
    if component_mesh is not None:
        require(not exact and not summary, "unexpected component representation")
        _mesh_component(value, component_mesh, density)
        return
    volume = positive(value.get("volume_mm3"), "volume")
    positive(value.get("surface_area_mm2"), "area")
    step = 1e-6 if exact else 1e-4
    lo, hi = bounds(value.get("bounding_box_mm"), suffix="", resolution=step)
    center = vector(value.get("center_of_mass_mm"), "center of mass")
    require(all(a-step <= v <= b+step for a, v, b in zip(lo, center, hi)), "centroid outside solid bounds")
    if spec.get("kind") == "box":
        equal(volume, box_volume(spec), "box volume", absolute=.501*step)
        close3(center, [0, 0, 0], "box centroid", step)
        edges = [spec[k] for k in ("length", "width", "height")]
        close3(lo, [-v/2 for v in edges], "box minimum", step)
        close3(hi, [v/2 for v in edges], "box maximum", step)
        a, b, c = edges
        equal(value["surface_area_mm2"], 2*(a*b + b*c + c*a), "box area", absolute=.501*step)
    if density is None:
        require(value.get("mass_kg") is None and value.get("inertia_kg_m2") is None,
                "no mass or inertia without density")
    else:
        mass = positive(value.get("mass_kg"), "mass")
        equal(mass, volume*1e-9*positive(density, "density"), "mass",
              absolute=.501*((1e-9 if exact else 1e-6) + step*1e-9*density))
    if summary:
        return
    if density is not None:
        if value.get("inertia_kg_m2") is None:
            require(bool(value.get("inertia_status")), "missing inertia status")
        else:
            matrix = inertia(value["inertia_kg_m2"])
            if spec.get("kind") == "box":
                edges = [spec[k]*1e-3 for k in ("length", "width", "height")]
                mass = box_volume(spec)*1e-9*density
                for i in range(3):
                    diag = mass*math.fsum(v*v for j,v in enumerate(edges) if j != i)/12
                    close3(matrix[i].tolist(), [diag if j == i else 0 for j in range(3)],
                           "box central inertia", 1.51e-12)


def assembly(report, document=None, *, occurrences=None):
    """Reconcile row membership, the system centroid and the parallel-axis sum."""
    import numpy as np
    from .bounds import WORLD_FRAME
    validate_bom(report, document)
    require(report.get("status") == "success" and report.get("frame") == WORLD_FRAME,
            "inconsistent assembly status or coordinate frame")
    if document is not None and occurrences is None:
        # Reconstruct placement metadata only, without rebuilding meshes.
        from .main import AssemblySpec, _expand_items, _item_placement
        try:
            occurrences = [{"item": it, "transform": _item_placement(it)}
                           for it in _expand_items(AssemblySpec.model_validate(document["spec"]))]
        except Exception as exc:
            raise ValueError("invalid assembly placements") from exc
    total, items, system = report["total"], report.get("items"), report.get("system")
    require(isinstance(items, list) and len(items) == total["count"] and isinstance(system, dict),
            "assembly membership mismatch")
    require(occurrences is None or len(occurrences) == len(items), "missing source occurrence")
    by_index = {i: row for row in report["bom"] for i in row["item_indices"]}
    require(report.get("item_to_bom_row") == {str(k): r["row_id"] for k, r in by_index.items()},
            "inconsistent item-to-row map")
    labels = {i: label for row in report["bom"] for i, label in zip(row["item_indices"], row["item_labels"])}
    identities = set()
    representations = set()
    boxes, centers, tensors = [], [], []
    for i, item in enumerate(items):
        require(isinstance(item, dict) and type(item.get("index")) is int and item["index"] == i,
                "invalid assembly index")
        representation = item.get("geometry_representation")
        method = item.get("measurement_method")
        require((representation, method) in (("exact_brep", "OpenCascade_GProp"),
                                              ("triangulated_solid", "mesh_integration")),
                "incorrect component representation or method")
        representations.add((representation, method))
        key = item.get("occurrence_id")
        require(isinstance(key, str) and key.strip() and key not in identities, "duplicate occurrence ID")
        identities.add(key)
        if occurrences is not None:
            source = occurrences[i]
            part = source["item"]
            require(key == (part.id or f"occurrence-{i}") and item.get("label") == (part.label or f"item-{i}")
                    and item.get("placement") == {k: getattr(part, k) for k in ("x", "y", "z", "rx", "ry", "rz")}
                    and item.get("world_matrix") == source["transform"].tolist(),
                    "assembly occurrence or transform differs from source")
            if "geometry_revision" in source:
                require(item.get("geometry_revision") == source["geometry_revision"], "wrong occurrence geometry")
        row = by_index[i]
        require(item.get("label") == labels[i] and item.get("bom_row_id") == row["row_id"]
                and all(item.get(k) == row[k] for k in ("geometry_revision", "density_kg_m3",
                                                        "material_id", "material_grade", "density_status")),
                "item contradicts BOM definition")
        equal(item.get("volume_mm3"), row["unit_volume_mm3"], "component volume")
        boxes.append(bounds(item.get("world_bounds")))
        centers.append(vector(item.get("center_of_mass_mm"), "item center"))
        if row["unit_mass_kg"] is None:
            require(item.get("mass_kg") is None and item.get("inertia_kg_m2") is None,
                    "unknown component has mass")
        else:
            equal(item.get("mass_kg"), row["unit_mass_kg"], "component mass")
        tensors.append(inertia(item["inertia_kg_m2"]) if item.get("inertia_kg_m2") is not None else None)
    expected_pair = next(iter(representations)) if len(representations) == 1 else ("mixed", "mixed")
    require((report.get("geometry_representation"), report.get("measurement_method")) == expected_pair,
            "inconsistent assembly measurement provenance")
    lo, hi = bounds(system.get("bounds"))
    for key, ref in (("min", [min(b[0][j] for b in boxes) for j in range(3)]),
                     ("max", [max(b[1][j] for b in boxes) for j in range(3)]),
                     ("size", [b-a for a,b in zip(lo, hi)])):
        close3(system["bounds"].get(key+"_mm"), ref, "system "+key, 1.51e-4)
        close3(system.get("bbox_"+key+"_mm"), ref, "bbox "+key, 1.51e-4)
    if not total["mass_complete"]:
        require(system.get("center_of_mass_mm") is None and system.get("inertia_kg_m2") is None,
                "partial mass has no system centroid or inertia")
        return
    center = [math.fsum(item["mass_kg"]*c[j] for item,c in zip(items, centers))/total["mass_kg"]
              for j in range(3)]
    close3(system.get("center_of_mass_mm"), center, "system center of mass", 1e-9)
    if any(t is None for t in tensors):
        require(system.get("inertia_kg_m2") is None, "incomplete inertia")
        return
    actual = inertia(system.get("inertia_kg_m2"))
    offsets = (np.asarray(centers) - np.asarray(center))*1e-3
    weighted = np.asarray([item["mass_kg"] for item in items])[:, None]*offsets
    second = offsets.T @ weighted
    expected = np.sum(tensors, axis=0) + np.trace(second)*np.eye(3) - second
    # Cancellation in trace(S) - Sii is proportional to the trace.
    tol = 2e-12 * max(abs(float(np.trace(second))), float(np.max(np.abs(expected))))
    require(np.isfinite(expected).all() and np.allclose(actual, expected, rtol=1e-12, atol=tol),
            "inconsistent parallel-axis sum")


def contact(value, document, *, allowed_mates=None):
    """A partial clash matrix can be displayed but cannot serve as completed evidence."""
    from . import contact_classification as classifier
    from .main import AssemblySpec, _expand_items, _item_placement, _resolve_mate_references
    try:
        assembly_spec = AssemblySpec.model_validate(document["spec"])
        items = _expand_items(assembly_spec, max_items=256)
    except Exception as exc:
        raise ValueError("invalid contact source") from exc
    if allowed_mates is None:
        # On registry replay derive exclusions from the authored rules again.
        resolved = _resolve_mate_references(assembly_spec, verify_brep=False, items=items)
        allowed_mates = [(rule.occurrence_a, rule.occurrence_b)
                         for rule, mate in zip(assembly_spec.mate_rules, resolved["mates"])
                         if mate["status"] in ("resolved", "legacy_valid")]
    exclusions = {frozenset(pair) for pair in allowed_mates}
    if value.get("document_id") is not None:
        require(value["document_id"] == document.get("id") and value.get("revision") == document.get("revision"),
                "wrong contact document or revision")
    count = len(items)
    ids = [it.id or f"occurrence-{i}" for i, it in enumerate(items)]
    transforms = [_item_placement(it).tolist() for it in items]
    require(len(set(ids)) == count, "ambiguous contact identity")
    require(value.get("complete", True) is True, "partial contact report")
    tolerance = positive(value.get("tolerance_mm"), "contact tolerance")
    search = positive(value.get("search_length_mm"), "contact search")
    require(tolerance <= classifier.MAX_TOLERANCE_MM and search <= classifier.MAX_SEARCH_LENGTH_MM,
            "contact parameters outside supported range")
    require(value.get("status") == "success" and value.get("errors") == []
            and type(value.get("items")) is int and value["items"] == count,
            "incomplete contact report")
    require(value.get("units") == {"length": "mm", "volume": "mm³"}, "wrong contact units")
    pairs = set()
    for key, classification in (("clashes", "intersecting"), ("contacts", "touching"),
                                ("mate_exclusions", "touching"), ("near_contacts", "separated")):
        require(isinstance(value.get(key), list), "missing contact group")
        for row in value[key]:
            require(isinstance(row, dict), "malformed contact pair")
            i, j = row.get("i"), row.get("j")
            require(type(i) is int and type(j) is int and 0 <= i < j < count and (i, j) not in pairs,
                    "invalid contact pair")
            pairs.add((i, j))
            require(row.get("classification") == classification and row.get("units") == value["units"],
                    "contact classification mismatch")
            for index, suffix in ((i, "i"), (j, "j")):
                require(row.get("occurrence_id_" + suffix) == ids[index]
                        and row.get("transform_" + suffix) == transforms[index],
                        "wrong contact occurrence or placement")
            if classification == "touching":
                permitted = frozenset((ids[i], ids[j])) in exclusions
                require(permitted == (key == "mate_exclusions")
                        and row.get("excluded_by_mate_rule", False) is permitted,
                        "contact exclusion contradicts resolved mate rules")
            require(row.get("revision") == value.get("revision"), "wrong contact revision")
            equal(row.get("tolerance_mm"), tolerance, "contact tolerance")
            responses = row.get("responses")
            require(isinstance(responses, dict) and isinstance(responses.get("exact"), dict),
                    "missing contact evidence")
            exact = responses["exact"].get("available")
            require(type(exact) is bool, "ambiguous contact representation")
            authority = responses["exact"] if exact else responses.get("mesh")
            method = classifier.METHOD_EXACT if exact else classifier.METHOD_MESH
            representation = classifier.REPRESENTATION_EXACT if exact else classifier.REPRESENTATION_MESH
            require(isinstance(authority, dict) and authority.get("available") is True
                    and authority.get("method") == method
                    and authority.get("representation") == row.get("geometry_representation") == representation
                    and authority.get("approximate") is row.get("approximate") is (not exact),
                    "wrong contact representation")
            gap, overlap = authority.get("distance_mm"), authority.get("overlap_volume_mm3")
            require(number(gap) and gap >= 0 and number(overlap) and overlap >= 0,
                    "invalid contact measurement")
            equal(row.get("distance_mm"), gap, "contact distance")
            require(classifier._state_of(authority, tolerance) == classification, "wrong contact state")
            if key == "clashes":
                equal(row.get("overlap_volume_mm3"), overlap, "overlap volume")
            else:
                distance = row.get("distance_mm")
                require(number(distance) and distance >= 0, "invalid clearance")
                if key == "near_contacts":
                    equal(row.get("clearance_mm"), distance, "clearance")
                    equal(row.get("min_gap_mm"), distance, "minimum gap")
    for key, expected in (("pairs_tested", len(pairs)), ("clash_count", len(value["clashes"]))):
        require(type(value.get(key)) is int and value[key] == expected, "inconsistent contact count")

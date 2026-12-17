"""Assignment 017 extension of the PR #19 SI part/port wire contract.

The CAD spec remains the editable authority in mm. These revision-bound records
are derived from it, not a second catalogue, and no mesh establishes a fit.
"""
from __future__ import annotations

import hashlib
import json
import math

from fastapi import HTTPException

if __package__:
    from . import standard_parts as parts
else:
    import standard_parts as parts  # uvicorn main:app inside cad_service/

SCHEMA = "szm.threaded-part/1"
SOURCE_KEY = "forge-cad-thread-data-v1"
PARTS_WITH_MATES = {"hex_bolt", "shcs", "hex_nut"}


def _quantity(value, unit, provenance, source=None):
    return {"value": value, "unit": unit, "provenance": provenance, "source": source}


def _mm(value, provenance, source=None):
    return _quantity(None if value is None else value * 0.001, "m", provenance, source)


def _size(size_m):
    # PR #19 uses signed SI deviations; zeros with declared=false are not limits.
    return {"nominal": size_m, "upper": 0.0, "lower": 0.0,
            "min": size_m, "max": size_m, "declared": False}


def describe_threaded_part(spec):
    if isinstance(spec, parts.ThreadSpec):
        part, profile = "threaded_rod", spec.profile
    elif isinstance(spec, parts.FastenerSpec) and spec.part != "washer":
        part, profile = spec.part, "iso"
    else:
        return None
    size = spec.size
    d, p = parts.thread_diameter_pitch(size)
    length = b = spec.length
    nut = part == "hex_nut"
    head = drive = None
    shank = None
    standard = "Forge thread display"
    head_source = None
    if part == "hex_bolt":
        s, k, standard = parts._hex_head_row(size)
        dims = (s, k)
        head_source = standard
        if not 8 <= length <= 400:
            raise HTTPException(422, "bolt length is outside its builder range")
        b = parts._coverage_length(part, d, length, spec.thread)
        head = {"kind": part, "acrossFlats": _mm(dims[0], "catalogue", standard),
                "height": _mm(dims[1], "catalogue", standard)}
        drive = {"kind": "external_hex", "acrossFlats": head["acrossFlats"]}
    elif part == "hex_nut":
        normalized = "".join(size.upper().split())
        base = parts.thread_base_designation(size)
        if base in parts.HEX_NUT:
            dims = parts.HEX_NUT[base]
            standard = "ISO 4032 / DIN 934 (typical values)"
        elif normalized in parts.HEX_NUT_IMPERIAL:
            dims = parts.HEX_NUT_IMPERIAL[normalized]
            standard = "ASME B18.2.2 finished hex nut"
        else:
            raise HTTPException(422, f"no nut dimensions for '{size}'")
        head_source = standard
        length = b = dims[1]
        head = {"kind": "nut_body", "acrossFlats": _mm(dims[0], "catalogue", standard),
                "height": _mm(dims[1], "catalogue", standard)}
        drive = {"kind": "external_hex", "acrossFlats": head["acrossFlats"]}
    elif part == "shcs":
        normalized = "".join(size.upper().split())
        base = parts.thread_base_designation(size)
        if base in parts.SHCS:
            dims = parts.SHCS[base]
            standard = "ISO 4762 / DIN 912"
        elif normalized in parts.SHCS_IMPERIAL:
            dims = parts.SHCS_IMPERIAL[normalized]
            standard = "ASME B18.3"
        else:
            raise HTTPException(422, f"no socket-head dimensions for '{size}'")
        head_source = standard
        if not 8 <= length <= 300:
            raise HTTPException(422, "SHCS length is outside its builder range")
        b = parts._coverage_length(part, d, length, spec.thread)
        head = {"kind": part, "diameter": _mm(dims[0], "catalogue", standard),
                "height": _mm(dims[1], "catalogue", standard)}
        drive = {"kind": "hex_socket", "acrossFlats": _mm(dims[2], "catalogue", standard)}
    elif part == "set_screw":
        normalized = "".join(size.upper().split())
        supported = (
            parts.thread_base_designation(size) in parts.SET_SCREW_METRIC_SIZES
            or normalized in parts.SET_SCREW_IMPERIAL_SIZES
        )
        if not 5 <= length <= 100 or not supported:
            raise HTTPException(422, "set screw requires a supported size and length 5..100 mm")
        standard = "DIN 913 / DIN 914 (display envelope)"
        drive = {"kind": None, "provenance": "unavailable"}
    if not nut:
        shank = {"length": _mm(length, "authored"),
                 "plainLength": _mm(length - b, "derived"), "coverage":
                     spec.thread if part in {"hex_bolt", "shcs"} else "full"}

    normalized = "".join(size.upper().split()).replace("×", "X")
    imperial = normalized in parts.IMPERIAL_THREAD
    known_pitch = (imperial or parts.METRIC_PITCH.get(f"M{d:g}") == p
                   or parts.FINE_PITCH.get(f"M{d:g}x{p:g}") == (d, p))
    family = {"trapezoidal": "trapezoidal_form_proxy", "acme": "acme_form_proxy"}.get(
        profile, "unified_60deg_proxy" if imperial else "iso_metric")
    designation = normalized if imperial else f"M{d:g} × {p:g}"
    pitch_source = "Forge unified size/TPI table" if imperial else "Forge ISO 261 coarse/fine tables"
    pitch_provenance = "catalogue" if known_pitch else "authored"
    pitch_source = pitch_source if known_pitch else None
    tolerance = spec.tolerance_class or None
    recognised = family == "iso_metric" and known_pitch and tolerance == ("6H" if nut else "6g")
    port_list = []
    if b:
        if not math.isfinite(p) or p <= 0 or b / p > 2000:
            raise HTTPException(422, "positive finite pitch and at most 2000 turns required")
        clearance = parts.NUT_DISPLAY_CLEARANCE_MM if nut else 0.0
        _, model_major, model_minor = parts._thread_profile(profile, d + 2 * clearance, p)
        iso = family == "iso_metric"
        # ISO 68-1 basic profile, not the bolt root or the nut display cutter.
        triangle = math.sqrt(3) / 2 * p
        usable_span = None if part == "set_screw" and spec.point != "flat" else b
        thread = {
            "family": family, "designation": designation, "profile": profile,
            "pitch": _mm(p, pitch_provenance, pitch_source), "lead": _mm(p * spec.starts, "derived", "pitch × starts"),
            "starts": spec.starts, "hand": "left" if spec.left_hand else "right",
            "flankAngle": _quantity(math.radians(parts.PROFILE_ANGLE_DEG[profile]), "rad", "derived", "Forge profile definition; included angle"),
            "majorDiameter": _mm(d, pitch_provenance, pitch_source),
            "pitchDiameter": _mm(d - 0.75 * triangle if iso else None,
                                 "derived" if iso else "unavailable", "ISO 68-1 basic profile" if iso else None),
            "minorDiameter": _mm(d - 1.25 * triangle if iso else None,
                                 "derived" if iso else "unavailable", "ISO 68-1 basic profile" if iso else None),
            "length": _mm(b, "catalogue" if nut else "derived", head_source if nut else "authored coverage and body length"),
            "usableSpan": _mm(usable_span, "derived" if usable_span is not None else "unavailable"),
            "tolerance": {"class": tolerance, "provenance": "authored" if tolerance else "unavailable",
                          "recognizedClass": recognised, "diameterLimits": None},
            "display": {"mode": spec.display, "representation": "triangulated proxy",
                        "radialAllowance": _mm(clearance, "estimated", "Forge display cutter only"),
                        "profileMajorDiameter": _mm(2 * model_major, "derived") if spec.display == "helical" else None,
                        "profileMinorDiameter": _mm(2 * model_minor, "derived") if spec.display == "helical" else None,
                        "smoothDiameter": _mm(2 * (model_minor if nut else model_major), "derived")
                        if spec.display == "simplified" else None},
        }
        port_list.append({
            "id": "thread", "kind": "thread", "gender": "female" if nut else "male",
            "frame": {"origin": [0, 0, 0], "axis": [0, 0, -1], "refDir": [1, 0, 0]},
            "size": _size(d * 0.001), "attributes": {"pitch_m": p * 0.001, "length_m": b * 0.001},
            "reference": designation, "thread": thread,
        })

    # Only effective inputs identify a revision; e.g. legacy nut length/property
    # class and a washer's thread defaults do not describe its body or grade.
    identity = {"part": part, "designation": designation, "profile": profile, "length_mm": length,
                "pitch_mm": p, "major_mm": d}
    authored = {**identity, "display": spec.display, "hand": spec.left_hand,
                "tolerance_class": tolerance, "coverage_length_mm": b,
                "point": spec.point if part == "set_screw" else None,
                "property_class": spec.prop_class if part == "hex_bolt" else None}

    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()[:24]

    return {"schema": SCHEMA, "unitSystem": "SI", "partId": f"CAD-{part}-{digest(identity)}",
            "name": f"{part.replace('_', ' ')} {designation}", "partType": part, "category": "fastener",
            "standard": standard, "sourceKey": SOURCE_KEY, "revision": f"{SOURCE_KEY}:{digest(authored)}",
            "parameters": {"length_m": length * 0.001}, "ports": port_list, "datums": [], "mass": None,
            "head": head, "shank": shank, "drive": drive,
            "material": {"id": None, "density": _quantity(None, "kg/m³", "unavailable"),
                         "propertyClass": _quantity(authored["property_class"], "1",
                                                    "authored" if authored["property_class"] else "unavailable",
                                                    "ISO 898-1 grade label" if authored["property_class"] else None)},
            "unsupported": ["measured thread geometry", "diameter tolerance limits", "physical fit verification",
                            "vendor material and mass", "runout and engagement under load"]}


def check_thread_compatibility(a, b):
    """Check the declared design pair, not assembly placement or manufactured fit."""
    result = {"verdict": "undetermined", "fitClass": "undetermined", "verifiedFit": False,
              "nominalMatch": None, "maxNominalOverlapM": None, "issues": [],
              "parts": [{k: rec[k] for k in ("partId", "revision")} if rec else None for rec in (a, b)],
              "notes": ["Nominal design comparison only; no physical fit, minimum engagement, or clearance is verified."]}

    def issue(code, parameter, detail, **values):
        result["issues"].append({"code": code, "parameter": parameter, "detail": detail, **values})

    if not all(rec and rec["ports"] for rec in (a, b)):
        issue("E_THREAD_PORT_MISSING", "port", "Both parts must have a thread port.")
        return result
    if {a["partType"], b["partType"]} not in ({"hex_bolt", "hex_nut"}, {"shcs", "hex_nut"}):
        issue("E_UNSUPPORTED_PAIR", "partType", "Select one bolt or socket screw and one hex nut.")
        return result
    x, y = (rec["ports"][0]["thread"] for rec in (a, b))
    for key, code in (("family", "FAMILY"), ("majorDiameter", "SIZE"), ("pitch", "PITCH"),
                      ("starts", "STARTS"), ("hand", "HAND"), ("flankAngle", "FLANK_ANGLE")):
        left, right = x[key], y[key]
        unit = None
        if isinstance(left, dict):
            unit = left["unit"]
            left, right = left["value"], right["value"]
            same = math.isclose(left, right, rel_tol=0, abs_tol=1e-9)
        else:
            same = left == right
        if not same:
            factor, label = (1000, " mm") if unit == "m" else (180 / math.pi, "°") if unit == "rad" else (None, "")
            def display(v):
                return f"{v * factor:g}{label}" if factor else str(v)

            issue(f"E_THREAD_{code}_MISMATCH", key, f"{key}: {display(left)} vs {display(right)}",
                  a=left, b=right, unit=unit)
    if result["issues"]:
        result.update(verdict="incompatible", nominalMatch=False)
        return result
    result.update(nominalMatch=True, maxNominalOverlapM=min(x["length"]["value"], y["length"]["value"]))
    if not (x["tolerance"]["recognizedClass"] and y["tolerance"]["recognizedClass"]):
        issue("E_THREAD_CLASS_UNVERIFIED", "toleranceClass",
              "A declared and supported external 6g / internal 6H pair is required for nominal acceptance.",
              a=x["tolerance"]["class"], b=y["tolerance"]["class"])
        return result
    result["verdict"] = "compatible"
    return result

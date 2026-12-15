"""Exact request bodies from PR #37, tested source SHA a9474cdccfae583483ab2ee634cef691738fd8b6.

Run the original control and missing-datum case with:
  cd /path/to/checkout-at-a9474cdccfae583483ab2ee634cef691738fd8b6
  python3 -B -m pytest -q tests/test_cad_plate_hole.py::test_deleted_support_blocks_every_product_until_repaired

This file is an evidence fixture, not a replacement CAD implementation.
"""

# Original centered-hole request, matching tests/test_cad_plate_hole.py:plate().
centered_hole_input = {
    "kind": "plate",
    "extrusion": {
        "kind": "sketch", "height": 6,
        "points": [[0, 0], [100, 0], [100, 60], [0, 60]],
    },
    "history": {
        "extrusion_id": "pad-7",
        # Consumer deliberately precedes its supporting datum in serialization.
        "features": [
            {"kind": "hole", "id": "bore-A", "inputs": ["pad-7", "mid-4"],
             "diameter_mm": 9, "extent": "through_all", "suppressed": False},
            {"kind": "center_datum", "id": "mid-4", "inputs": ["pad-7"]},
        ],
    },
}

# The failing replay is exactly the same input with the missing datum removed.
missing_datum_input = {
    **centered_hole_input,
    "history": {
        **centered_hole_input["history"],
        "features": [centered_hole_input["history"]["features"][0]],
    },
}

document_create_request = {
    "name": "Plate", "spec": centered_hole_input, "density_kg_m3": 7850,
}

expected_ready_feature_report = {
    "needs_repair": False,
    "features": [
        {"id": "pad-7", "kind": "extrusion", "inputs": [], "status": "ready"},
        {"id": "mid-4", "kind": "center_datum", "inputs": ["pad-7"], "status": "ready"},
        {"id": "bore-A", "kind": "hole", "inputs": ["pad-7", "mid-4"], "status": "ready"},
    ],
}

expected_missing_datum_feature_report = {
    "needs_repair": True,
    "features": [
        {"id": "pad-7", "kind": "extrusion", "inputs": [], "status": "ready"},
        {"id": "bore-A", "kind": "hole", "inputs": ["pad-7", "mid-4"],
         "status": "needs_repair", "blocked_by": ["mid-4"]},
    ],
}

# Requests exercised by test_deleted_support_blocks_every_product_until_repaired.
missing_datum_products = (
    ("POST", "/cad/documents/{id}/mesh?expected_revision=2"),
    ("POST", "/cad/documents/{id}/mass-properties?expected_revision=2"),
    ("POST", "/cad/export", {"format": "step"}),
    ("POST", "/cad/export", {"format": "stl"}),
    ("POST", "/cad/export", {"format": "obj"}),
    ("POST", "/cad/mass-properties"),
    ("POST", "/cad/section"),
)
expected_missing_datum_http = {
    "status": 422,
    "detail": {"code": "missing_feature_reference", **expected_missing_datum_feature_report},
}

# Exact feature-history suppression edit from test_edit_reopen_suppress_and_reselect.
suppressed_hole = {**centered_hole_input["history"]["features"][0], "suppressed": True}
expected_suppressed_status = "suppressed"
expected_suppressed_bore_measurement = None

# OpenCascade test oracle in millimetres: 100 x 60 x 6 rectangular extrusion,
# centered through bore D=9. Analytic material removed = pi*(9/2)^2*6.
expected_unsuppressed = {
    "feature_order": ["pad-7", "mid-4", "bore-A"],
    "bore_center_mm": [50, 30, 3],
    "bore_diameter_mm": 9,
    "bore_z_range_mm": [0, 6],
    "volume_mm3": 36000 - 3.141592653589793 * (9 / 2) ** 2 * 6,
    "bore_face_ref": "bore-A/wall",
}
expected_suppressed = {"volume_mm3": 36000, "bore": None, "status": "suppressed"}

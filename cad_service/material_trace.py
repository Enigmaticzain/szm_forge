"""Trace the existing knowledge-register values; do not assert upstream verification."""
import json
from pathlib import Path

REGISTER_REVISION = "01ec4673050d1b47bb5f8c9ba3a04b2523cbda41"
REGISTER_URL = f"https://github.com/Enigmaticzain/szm_forge/blob/{REGISTER_REVISION}/data/knowledge/materials.json"
REGISTER_PATH = Path(__file__).resolve().parents[1] / "data/knowledge/materials.json"


def material_snapshot(material_id, density=None):
    """Snapshot the chosen density; supplied numbers are explicit assumptions.

    An ID alone resolves to the register's unverified typical value. Unknown IDs
    and missing register values stay unknown, never substituted with steel.
    """
    entries = json.loads(REGISTER_PATH.read_text(encoding="utf-8"))["entries"]
    entry = next((item for item in entries if item["id"] == material_id), None)
    registered = entry.get("density_kg_m3") if entry else None
    if density is not None:
        status = "register_unverified" if registered == density else "assumption"
        value = density
    else:
        status = "register_unverified" if registered is not None else "unknown"
        value = registered
    return {
        "material_id": material_id, "name": entry.get("name") if entry else None,
        "density": {"value": value, "unit": "kg/m3", "status": status,
                    "source": entry.get("source") if entry and status == "register_unverified" else None,
                    "source_revision": None, "range": None, "temperature_range_C": None,
                    "rights": "unknown; review required" if entry else None},
        "register_url": REGISTER_URL if entry else None,
        "register_revision": REGISTER_REVISION if entry else None,
        "grade": None,
    }

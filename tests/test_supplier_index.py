import json
from pathlib import Path

import pytest

from ai_service.assets.supplier_index import SupplierIndex, load_manifests, parse_manifest

FIXTURES = Path(__file__).parent / "fixtures" / "supplier_index"


def test_owned_supplier_manifests_use_publisher_namespace_and_pin_revision():
    index = load_manifests([FIXTURES / "onrobot_2fg14.json", FIXTURES / "franka_hand.json"])
    assert len(index.packages) == 2
    assert index.find("onrobot", "onrobot_2fg14", "4f6b0c091d6e1e28296527c8bc1884c8c1ad875a")
    assert index.find("frankarobotics", "franka_hand", "89b84c2e10b49f2ed5b056e08164ece2cfe0fb94")
    assert index.find("another-publisher", "franka_hand", "89b84c2e10b49f2ed5b056e08164ece2cfe0fb94") is None


def test_identical_revision_changed_manifest_is_quarantined():
    index = SupplierIndex()
    a = parse_manifest({"version": "1", "references": []}, publisher="p", package_id="g", revision="abc")
    b = parse_manifest({"version": "1", "references": ["changed.usd"]}, publisher="p", package_id="g", revision="abc")
    assert index.add(a)
    assert not index.add(b)
    assert len(index.quarantined) == 1
    assert index.find("p", "g", "abc") == a


def test_unknown_articulation_data_stays_unknown_and_access_failure_is_explicit():
    package = parse_manifest({"version": "2", "display_name": "Shared", "license": "See provider"},
                             publisher="p", package_id="g", revision="r")
    assert package.stroke_mm is None and package.payload_kg is None
    assert not package.articulation_verified
    with pytest.raises(ValueError, match="unavailable"):
        parse_manifest({}, publisher="p", package_id="g", revision="r", access_status="denied")


def test_invalid_json_rejected():
    with pytest.raises(json.JSONDecodeError):
        parse_manifest("{", publisher="p", package_id="g", revision="r")

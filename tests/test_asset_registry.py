"""Reserved checks for 11.002 — one local catalogue query behind the scene adapters.

Runs from the product root with the project environment:

    python3 -B -m pytest -q tests/test_asset_registry.py

Fixture policy: every asset queried here is an owned fixture already committed
under ``tests/fixtures`` (authored in this repository). One extra owned SDF
model and its mesh are generated inside ``tmp_path`` so the staging/dedupe path
is exercised without adding third-party payloads. Live provider access is never
attempted; it is reported separately by its own assignment.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from pydantic import ValidationError

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_service.assets.registry import ApprovedProvenance, AssetRegistry, validate_exchange  # noqa: E402

FIXTURES = REPO_ROOT / "tests" / "fixtures"
USD_DIR = FIXTURES / "usd_scene"
SDF_ROOT = FIXTURES / "sdf_scene"
SDF_MODEL = SDF_ROOT / "owned_offset_scene" / "model.sdf"
MJCF_FIXTURE = FIXTURES / "mjcf_scene" / "two_link_arm.xml"
SIMREADY_MANIFEST = (
    FIXTURES / "simready_manifest" / "owned_bearing" / "com.nvidia.simready.packaging.json"
)
SUPPLIER_MANIFEST = FIXTURES / "supplier_index" / "franka_hand.json"
USDA_COMPLETE = USD_DIR / "engineering_scale_y_up.usda"

RIGHTS = {"view": "allowed", "redistribute": "allowed"}

ASCII_STL = """solid plate
facet normal 0 0 1
  outer loop
    vertex 0 0 0
    vertex 0.1 0 0
    vertex 0 0.1 0
  endloop
endsolid plate
"""

COMPLETE_SDF_XML = """<?xml version="1.0" ?>
<sdf version="1.6">
  <!-- Owned fixture authored by this test for 11.002 staging/dedupe. -->
  <model name="owned_box">
    <link name="box">
      <inertial>
        <pose>0 0 0.005 0 0 0</pose>
        <mass>1.5</mass>
        <inertia>
          <ixx>0.002</ixx><ixy>0</ixy><ixz>0</ixz>
          <iyy>0.002</iyy><iyz>0</iyz><izz>0.002</izz>
        </inertia>
      </inertial>
      <visual name="visual">
        <geometry><mesh><uri>model://owned_box/meshes/plate.stl</uri></mesh></geometry>
      </visual>
      <collision name="collision">
        <geometry><box><size>0.1 0.1 0.01</size></box></geometry>
      </collision>
    </link>
  </model>
</sdf>
"""


@pytest.fixture
def registry(tmp_path: Path) -> AssetRegistry:
    """One isolated content-addressed store per test."""
    return AssetRegistry(tmp_path / "store")


@pytest.fixture
def complete_sdf(tmp_path: Path) -> dict:
    """An owned, self-contained SDF model with a resolvable mesh dependency."""
    approved = tmp_path / "approved"
    model_dir = approved / "owned_box"
    meshes = model_dir / "meshes"
    meshes.mkdir(parents=True)
    stl = meshes / "plate.stl"
    stl.write_text(ASCII_STL, encoding="utf-8")
    model = model_dir / "model.sdf"
    model.write_text(COMPLETE_SDF_XML, encoding="utf-8")
    return {"approved": approved, "model": model, "stl": stl}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# [C1] Query owned USD, SDF and MJCF samples offline
# ---------------------------------------------------------------------------


def test_query_indexes_owned_usd_sdf_and_mjcf_samples_offline(registry: AssetRegistry):
    rows = registry.query(FIXTURES)
    by_provider: dict[str, list[dict]] = {}
    for row in rows:
        by_provider.setdefault(row["provider"], []).append(row)
        assert row["package_id"], row
        assert row["path"] and row["format"], row
        assert isinstance(row["bytes"], int) and row["bytes"] > 0, row
        assert isinstance(row["available"], bool), row
        assert row["detail"], row

    assert {"usd", "sdf", "mjcf"} <= set(by_provider)
    sdf_paths = {row["path"] for row in by_provider["sdf"]}
    assert "sdf_scene/owned_offset_scene/model.sdf" in sdf_paths
    mjcf_paths = {row["path"] for row in by_provider["mjcf"]}
    assert "mjcf_scene/two_link_arm.xml" in mjcf_paths
    usd_paths = {row["path"] for row in by_provider["usd"]}
    assert "usd_scene/engineering_scale_y_up.usda" in usd_paths

    # One FTS5 catalogue query finds the bearing by source text...
    hits = registry.query(FIXTURES, text="bearing")
    assert any(hit["provider"] == "simready" for hit in hits), hits
    assert any(hit["path"].endswith("payloads/bearing.usda") for hit in hits), hits
    # ...and the plan runs through the FTS5 virtual index (sqlite
    # fts5FilterMethod is the operator that executes this MATCH).
    plan = " ".join(registry.explain("bearing"))
    assert "VIRTUAL TABLE INDEX" in plan, plan
    # Text with no word tokens cannot match anything.
    assert registry.query(FIXTURES, text="@@@") == []
    # Provider filter narrows the same catalogue.
    only_sdf = registry.query(FIXTURES, providers=["sdf"])
    assert only_sdf and {row["provider"] for row in only_sdf} == {"sdf"}


def test_manifest_providers_compose_into_the_same_catalogue(registry: AssetRegistry):
    rows = registry.query(FIXTURES)
    simready_rows = [row for row in rows if row["provider"] == "simready"]
    supplier_rows = [row for row in rows if row["provider"] == "supplier"]
    assert any(row["package_id"].endswith("bearing_a01.r1") for row in simready_rows)
    assert {"franka_hand", "onrobot_2fg14"} <= {row["package_id"] for row in supplier_rows}

    info = {provider["name"]: provider for provider in registry.providers_info()}
    assert info["simready"]["stageable"] is False
    assert info["supplier"]["stageable"] is False
    assert info["sdf"]["available"] is True
    # Live provider access stays explicitly out of scope for the offline parser.
    assert "separately" in info["simready"]["detail"]


# ---------------------------------------------------------------------------
# Import preview: source revision, required bytes, availability,
# missing dependencies and restrictions
# ---------------------------------------------------------------------------


def test_inspect_usd_preview_reports_revision_bytes_availability_and_restrictions(
    registry: AssetRegistry,
):
    pytest.importorskip("pxr", reason="OpenUSD runtime (usd-core) is optional")
    declaration = {"view": "allowed", "redistribute": "unknown"}
    unverified = registry.inspect(USDA_COMPLETE, rights=declaration)
    assert unverified["restrictions"]["effective"]["view"] == "unknown"
    key = ("usd", unverified["package_id"], _sha(USDA_COMPLETE), _sha(USDA_COMPLETE))
    approved = AssetRegistry(registry.store.root, approved_roots={
        key: ApprovedProvenance("Forge tests", "tests/test_asset_registry.py",
                                "Owned USD fixture", declaration, declaration)
    })
    preview = approved.inspect(USDA_COMPLETE, rights=declaration)

    assert preview["status"] == "complete"
    # Source revision is the layer content digest and matches the file bytes.
    file_sha = _sha(USDA_COMPLETE)
    assert preview["revision"] == file_sha == preview["sha256"]
    # Required bytes: exactly the root layer, measured from disk.
    files = preview["required_bytes"]["files"]
    assert len(files) == 1 and files[0]["role"] == "root"
    assert files[0]["bytes"] == USDA_COMPLETE.stat().st_size
    assert preview["required_bytes"]["total_bytes"] == USDA_COMPLETE.stat().st_size
    assert files[0]["verified"] is True
    # Availability and missing dependencies.
    assert preview["availability"]["available"] is True
    assert "OpenUSD" in preview["availability"]["detail"]
    assert preview["missing_dependencies"] == []
    # Restrictions: view granted, unknown actions cannot proceed.
    restrictions = preview["restrictions"]
    assert restrictions["effective"]["view"] == "allowed"
    assert "redistribute" in restrictions["blocked_actions"]
    assert "modify" in restrictions["blocked_actions"]
    assert preview["eligible"]["preview"] is True
    assert preview["stageable"] is True
    assert preview["occurrence_count"] == 5


def test_inspect_sdf_preview_lists_missing_dependencies_and_restrictions(
    registry: AssetRegistry,
):
    preview = registry.inspect(SDF_MODEL, approved_root=SDF_ROOT, rights={"view": "allowed"})

    assert preview["status"] == "incomplete"
    missing = preview["missing_dependencies"]
    assert any("missing_collider.stl" in item for item in missing), missing
    assert any("missing_visual.stl" in item for item in missing), missing
    assert preview["stageable"] is False
    assert preview["stage_reason"]
    # Available bytes are still measured: model plus its resolved display mesh.
    labels = {entry["path"] for entry in preview["required_bytes"]["files"]}
    assert any(label.endswith("model.sdf") for label in labels)
    assert any("plate.stl" in label for label in labels)
    assert preview["required_bytes"]["total_bytes"] == sum(
        entry["bytes"] for entry in preview["required_bytes"]["files"]
    )
    assert preview["occurrence_count"] == 4
    # The invalid inertia stays visible as a diagnostic, not a silent pass.
    assert any("invalid_inertia" in str(item) for item in preview["diagnostics"])
    # Unknown dependency rights block every restricted action.
    assert preview["restrictions"]["blocked_actions"]


def test_inspect_mjcf_preview_reports_engine_availability(registry: AssetRegistry):
    pytest.importorskip("mujoco", reason="MuJoCo runtime is optional")
    preview = registry.inspect(MJCF_FIXTURE, rights={"view": "allowed"})
    assert preview["status"] == "complete"
    assert "MuJoCo" in preview["availability"]["detail"]
    # The adapter reports the source revision ("local") and the content digest.
    assert preview["revision"] == "local"
    assert preview["sha256"] == _sha(MJCF_FIXTURE)
    assert preview["occurrence_count"] == 4
    assert preview["missing_dependencies"] == []
    assert preview["required_bytes"]["total_bytes"] == MJCF_FIXTURE.stat().st_size
    assert preview["stageable"] is True


# ---------------------------------------------------------------------------
# [C1] Reimport deduplicates bytes while preserving separate occurrences
# ---------------------------------------------------------------------------


def test_reimport_deduplicates_bytes_and_preserves_separate_occurrences(
    registry: AssetRegistry, tmp_path: Path
):
    pytest.importorskip("pxr", reason="OpenUSD runtime (usd-core) is optional")
    first = registry.stage(USDA_COMPLETE, rights=RIGHTS)
    assert first.status == "complete"
    assert len(first.staged) == 1
    assert registry.store.has(first.staged[0])
    assert registry.stats() == {
        "store_root": str(registry.store.root),
        "blobs": 1,
        "receipts": 1,
    }

    second = registry.stage(USDA_COMPLETE, rights=RIGHTS)
    assert second.status == "complete"
    # One immutable receipt per import, but the bytes are stored once.
    assert second.receipt_id != first.receipt_id
    assert second.staged == first.staged
    assert second.deduplicated == first.staged
    assert registry.stats()["blobs"] == 1
    assert registry.stats()["receipts"] == 2

    # Separate occurrences survive on both receipts (deterministic IDs).
    assert len(first.occurrences) == 5 and len(second.occurrences) == 5
    assert [item["path"] for item in first.occurrences] == [
        item["path"] for item in second.occurrences
    ]
    assert [item.get("id") for item in first.occurrences] == [
        item.get("id") for item in second.occurrences
    ]

    # The same bytes under a new path dedupe again, with their own receipt.
    copy_path = tmp_path / "copy.usda"
    shutil.copy(USDA_COMPLETE, copy_path)
    third = registry.stage(copy_path, rights=RIGHTS)
    assert third.status == "complete"
    assert third.receipt_id not in {first.receipt_id, second.receipt_id}
    assert registry.stats()["blobs"] == 1
    stored_ids = {row["receipt_id"] for row in registry.receipts()}
    assert stored_ids == {first.receipt_id, second.receipt_id, third.receipt_id}


def test_stage_hashes_and_deduplicates_dependency_bytes(registry: AssetRegistry, complete_sdf: dict):
    first = registry.stage(
        complete_sdf["model"], approved_root=complete_sdf["approved"], rights=RIGHTS
    )
    assert first.status == "complete"
    # Root model plus resolved mesh dependency: two distinct digests.
    assert len(first.staged) == 2
    assert len(set(first.staged)) == 2
    assert registry.stats()["blobs"] == 2
    assert registry.store.has(_sha(complete_sdf["model"]))
    assert registry.store.has(_sha(complete_sdf["stl"]))

    second = registry.stage(
        complete_sdf["model"], approved_root=complete_sdf["approved"], rights=RIGHTS
    )
    assert second.status == "complete"
    assert set(second.deduplicated) == set(second.staged)
    assert registry.stats()["blobs"] == 2
    labels = {entry["path"] for entry in second.required_bytes}
    assert any("plate.stl" in label for label in labels)
    assert all(entry.get("verified") for entry in second.required_bytes)
    assert second.eligible["preview"] is True
    assert second.eligible["collision"] is True


# ---------------------------------------------------------------------------
# [C1] A missing sidecar or traversal target cannot reach the scene
# ---------------------------------------------------------------------------


def test_missing_usd_sidecar_never_reaches_the_store(registry: AssetRegistry):
    pytest.importorskip("pxr", reason="OpenUSD runtime (usd-core) is optional")
    receipt = registry.stage(USD_DIR / "missing_layer.usda")
    assert receipt.status == "incomplete"
    assert receipt.staged == ()
    assert receipt.occurrences == ()
    assert any("not_shipped" in item for item in receipt.missing_dependencies)
    assert receipt.stage_reason
    assert registry.stats()["blobs"] == 0


def test_missing_sdf_payloads_never_reach_the_store(registry: AssetRegistry):
    receipt = registry.stage(SDF_MODEL, approved_root=SDF_ROOT, rights={"view": "allowed"})
    assert receipt.status == "incomplete"
    assert receipt.staged == ()
    missing = receipt.missing_dependencies
    assert any("missing_collider.stl" in item for item in missing)
    assert any("missing_visual.stl" in item for item in missing)
    # The available root and mesh bytes are described but never staged for an
    # incomplete import: nothing can reach the scene from this verdict.
    assert registry.stats()["blobs"] == 0
    assert registry.store.has(_sha(SDF_MODEL)) is False


def test_sdf_traversal_target_never_reaches_the_store(registry: AssetRegistry, tmp_path: Path):
    approved = tmp_path / "approved"
    approved.mkdir()
    outside = tmp_path / "outside.stl"
    outside.write_text(ASCII_STL, encoding="utf-8")
    model = approved / "escape.sdf"
    model.write_text(
        '<?xml version="1.0" ?>\n'
        '<sdf version="1.6"><model name="escape"><link name="l">'
        '<visual name="v"><geometry><mesh><uri>../outside.stl</uri></mesh></geometry></visual>'
        "</link></model></sdf>\n",
        encoding="utf-8",
    )
    receipt = registry.stage(model, approved_root=approved, rights=RIGHTS)
    assert receipt.status == "blocked"
    assert receipt.staged == ()
    assert any("outside.stl" in reason for reason in receipt.reasons), receipt.reasons
    # The traversal payload's bytes are absent from the store.
    assert not registry.store.has(_sha(outside))
    assert registry.stats()["blobs"] == 0
    assert receipt.receipt_id  # the refusal itself is recorded, state intact


def test_mjcf_include_escape_is_blocked(registry: AssetRegistry, tmp_path: Path):
    pytest.importorskip("mujoco", reason="MuJoCo runtime is optional")
    mjcf_dir = tmp_path / "approved_mjcf"
    mjcf_dir.mkdir()
    (tmp_path / "outside.xml").write_text(
        "<mujoco model='outside'><worldbody/></mujoco>", encoding="utf-8"
    )
    escape = mjcf_dir / "escape.xml"
    escape.write_text(
        "<mujoco model='escape'><include file='../outside.xml'/><worldbody/></mujoco>",
        encoding="utf-8",
    )
    receipt = registry.stage(escape, approved_root=mjcf_dir)
    assert receipt.status == "blocked"
    assert receipt.staged == ()
    assert any("approved root" in reason for reason in receipt.reasons)
    assert registry.stats()["blobs"] == 0


def test_non_local_usd_reference_is_blocked(registry: AssetRegistry, tmp_path: Path):
    pytest.importorskip("pxr", reason="OpenUSD runtime (usd-core) is optional")
    remote = tmp_path / "remote.usda"
    remote.write_text(
        '#usda 1.0\n(\n    defaultPrim = "World"\n    metersPerUnit = 1\n'
        '    upAxis = "Z"\n)\ndef Xform "World"\n{\n'
        '    def Xform "Remote" (prepend references = @https://example.invalid/part.usda@</Part>) {}\n'
        "}\n",
        encoding="utf-8",
    )
    receipt = registry.stage(remote, rights=RIGHTS)
    assert receipt.status == "blocked"
    assert receipt.staged == ()
    assert any("example.invalid" in item for item in receipt.missing_dependencies)
    assert registry.stats()["blobs"] == 0


# ---------------------------------------------------------------------------
# [C1] An unavailable provider leaves the other formats usable
# ---------------------------------------------------------------------------


def test_unavailable_openusd_leaves_other_formats_usable(
    registry: AssetRegistry, complete_sdf: dict, monkeypatch: pytest.MonkeyPatch
):
    import builtins

    original_import = builtins.__import__
    before = {p["name"]: p["available"] for p in registry.providers_info()}

    def without_pxr(name, *args, **kwargs):
        if name == "pxr":
            raise ImportError("runtime intentionally hidden for control")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_pxr)

    info = {p["name"]: p for p in registry.providers_info()}
    assert info["usd"]["available"] is False
    assert "unavailable" in info["usd"]["detail"]
    # Other providers are untouched by the USD outage.
    assert info["sdf"]["available"] is True
    assert info["mjcf"]["available"] == before["mjcf"]

    # USD rows stay in the catalogue, flagged unavailable — never dropped.
    usd_rows = registry.query(FIXTURES, providers=["usd"])
    assert usd_rows and all(row["available"] is False for row in usd_rows)

    preview = registry.inspect(USDA_COMPLETE, rights=RIGHTS)
    assert preview["status"] == "unavailable"
    assert preview["availability"]["available"] is False
    # The verdict still measures the bytes on disk.
    assert preview["required_bytes"]["total_bytes"] == USDA_COMPLETE.stat().st_size

    receipt = registry.stage(USDA_COMPLETE, rights=RIGHTS)
    assert receipt.status == "unavailable"
    assert receipt.staged == ()
    assert registry.stats()["blobs"] == 0

    # The other formats keep working end to end.
    sdf_rows = registry.query(FIXTURES, providers=["sdf"])
    assert sdf_rows and all(row["available"] is True for row in sdf_rows)
    staged = registry.stage(
        complete_sdf["model"], approved_root=complete_sdf["approved"], rights=RIGHTS
    )
    assert staged.status == "complete"
    assert registry.stats()["blobs"] == 2


def test_unavailable_mujoco_leaves_other_formats_usable(
    registry: AssetRegistry, complete_sdf: dict, monkeypatch: pytest.MonkeyPatch
):
    import builtins

    original_import = builtins.__import__
    before = {p["name"]: p["available"] for p in registry.providers_info()}

    def without_mujoco(name, *args, **kwargs):
        if name == "mujoco":
            raise ImportError("runtime intentionally hidden for control")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_mujoco)

    info = {p["name"]: p for p in registry.providers_info()}
    assert info["mjcf"]["available"] is False
    assert "MuJoCo" in info["mjcf"]["detail"]
    assert info["usd"]["available"] == before["usd"]
    assert info["sdf"]["available"] is True

    preview = registry.inspect(MJCF_FIXTURE)
    assert preview["status"] == "unavailable"
    assert preview["availability"]["available"] is False
    receipt = registry.stage(MJCF_FIXTURE)
    assert receipt.status == "unavailable"
    assert receipt.staged == ()

    staged = registry.stage(
        complete_sdf["model"], approved_root=complete_sdf["approved"], rights=RIGHTS
    )
    assert staged.status == "complete"
    assert registry.stats()["blobs"] == 2


# ---------------------------------------------------------------------------
# [C3] / [negative] rejected input, last good state, another process
# ---------------------------------------------------------------------------


def test_rejected_input_keeps_the_last_good_state(
    registry: AssetRegistry, complete_sdf: dict, tmp_path: Path
):
    good = registry.stage(
        complete_sdf["model"], approved_root=complete_sdf["approved"], rights=RIGHTS
    )
    assert good.status == "complete"
    snapshot = registry.stats()
    assert snapshot["blobs"] == 2 and snapshot["receipts"] == 1

    # Conflicting package identity is refused before any byte moves.
    conflict = registry.stage(
        complete_sdf["model"],
        approved_root=complete_sdf["approved"],
        rights=RIGHTS,
        expected_package_id="some_other_package",
    )
    assert conflict.status == "rejected"
    assert "conflict" in (conflict.stage_reason or "")

    # An asset outside the approved root never reaches a provider.
    with pytest.raises(ValueError, match="outside the approved root"):
        registry.stage(
            complete_sdf["model"],
            approved_root=SDF_ROOT,
            rights=RIGHTS,
        )

    # Unknown formats are refused with a clear error.
    odd = tmp_path / "thing.txt"
    odd.write_text("nope", encoding="utf-8")
    with pytest.raises(ValueError, match="no registered provider"):
        registry.stage(odd)

    # Last good state intact: same blobs, same receipts, same bytes.
    after = registry.stats()
    assert after == snapshot
    stored = registry.receipts()
    assert len(stored) == 1
    assert stored[0]["receipt_id"] == good.receipt_id
    assert stored[0]["status"] == "complete"
    assert set(stored[0]["staged"]) == set(good.staged)
    assert registry.store.has(_sha(complete_sdf["model"]))
    assert registry.store.has(_sha(complete_sdf["stl"]))


def _valid_record() -> dict:
    return {
        "provider": "owned",
        "package_id": "box",
        "revision": "r1",
        "path": "part.usda",
        "sha256": "0" * 64,
        "dependencies": [],
        "source": {"metres_per_unit": 1.0, "up": "Z", "hand": "right"},
        "occurrences": [
            {
                "path": "/box",
                "prototype": "p1",
                "parent": None,
                "translation_m": [0.1, 0.0, 0.0],
                "rotation_xyzw": [0.0, 0.0, 0.0, 1.0],
                "scale": [1.0, 1.0, 1.0],
            }
        ],
        "properties": {},
        "rights": {"view": "allowed", "redistribute": "unknown"},
        "eligible": {"preview": True, "collision": False, "dynamics": False,
                     "manufacture": False},
        "diagnostics": [],
        "attribution": {"author": "unknown", "license": "unknown"},
    }


def test_contract_gate_rejects_missing_units_invalid_hashes_and_bad_rights():
    validated = validate_exchange(_valid_record())
    assert validated["source"]["metres_per_unit"] == 1.0
    assert validated["occurrences"][0]["translation_m"] == [0.1, 0.0, 0.0]

    missing_units = _valid_record()
    missing_units["source"] = {"up": "Z", "hand": "right"}
    with pytest.raises(ValidationError) as excinfo:
        validate_exchange(missing_units)
    assert excinfo.value.errors()[0]["loc"] == ("source", "metres_per_unit")

    zero_units = _valid_record()
    zero_units["source"] = {"metres_per_unit": 0.0, "up": "Z", "hand": "right"}
    with pytest.raises(ValidationError):
        validate_exchange(zero_units)

    bad_hash = _valid_record()
    bad_hash["sha256"] = "not-a-digest"
    with pytest.raises(ValidationError):
        validate_exchange(bad_hash)

    bad_rights = _valid_record()
    bad_rights["rights"] = {"view": "sometimes"}
    with pytest.raises(ValidationError):
        validate_exchange(bad_rights)

    empty_id = _valid_record()
    empty_id["package_id"] = ""
    with pytest.raises(ValidationError):
        validate_exchange(empty_id)

    non_unit_quat = _valid_record()
    non_unit_quat["occurrences"][0]["rotation_xyzw"] = [0.0, 0.0, 0.0, 2.0]
    with pytest.raises(ValueError, match="unit length"):
        validate_exchange(non_unit_quat)

    short_translation = _valid_record()
    short_translation["occurrences"][0]["translation_m"] = [0.0, 0.0]
    with pytest.raises(ValidationError):
        validate_exchange(short_translation)


def test_store_reopens_in_another_process_with_the_gaps_still_visible(
    registry: AssetRegistry,
):
    pytest.importorskip("pxr", reason="OpenUSD runtime (usd-core) is optional")
    registry.stage(USDA_COMPLETE, rights=RIGHTS)
    registry.stage(USD_DIR / "missing_layer.usda")
    in_process = registry.stats()
    in_missing = registry.inspect(USD_DIR / "missing_layer.usda")["missing_dependencies"]
    assert in_process["blobs"] == 1 and in_process["receipts"] == 2
    assert any("not_shipped" in item for item in in_missing)

    script = textwrap.dedent(
        """
        import builtins, json, sys
        from ai_service.assets.registry import AssetRegistry

        reg = AssetRegistry(sys.argv[1])
        out = {"stats": reg.stats()}
        out["missing"] = reg.inspect(sys.argv[2])["missing_dependencies"]
        out["bearing_hits"] = len(reg.query(sys.argv[3], text="bearing"))
        out["sdf_rows"] = len(reg.query(sys.argv[3], providers=["sdf"]))
        out["receipt_count"] = len(reg.receipts())

        original = builtins.__import__

        def hidden(name, *args, **kwargs):
            if name == "pxr":
                raise ImportError("runtime intentionally hidden for control")
            return original(name, *args, **kwargs)

        builtins.__import__ = hidden
        out["usd_status"] = reg.inspect(sys.argv[4])["status"]
        out["usd_available"] = [
            p["available"] for p in reg.providers_info() if p["name"] == "usd"
        ][0]
        builtins.__import__ = original
        print(json.dumps(out))
        """
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    proc = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            script,
            str(registry.store.root),
            str(USD_DIR / "missing_layer.usda"),
            str(FIXTURES),
            str(USDA_COMPLETE),
        ],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(REPO_ROOT),
        timeout=300,
    )
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout.strip().splitlines()[-1])

    # The reopened store reports the same persisted numbers...
    assert out["stats"] == in_process
    assert out["receipt_count"] == 2
    # ...the missing sidecar is still visible in the verdict...
    assert out["missing"] == list(in_missing)
    assert any("not_shipped" in item for item in out["missing"])
    # ...the catalogue still serves the other formats...
    assert out["bearing_hits"] >= 1
    assert out["sdf_rows"] >= 1
    # ...and an unavailable dependency stays visible in the verdict.
    assert out["usd_available"] is False
    assert out["usd_status"] == "unavailable"


def test_manifest_stage_is_not_stageable_and_writes_no_bytes(registry: AssetRegistry):
    simready = registry.stage(SIMREADY_MANIFEST)
    assert simready.status == "not_stageable"
    assert simready.staged == ()
    assert simready.stage_reason and "catalogue metadata" in simready.stage_reason
    assert simready.package_id.endswith("bearing_a01.r1")
    assert simready.required_bytes  # preview still measures the manifest bytes

    supplier = registry.stage(SUPPLIER_MANIFEST)
    assert supplier.status == "not_stageable"
    assert supplier.staged == ()
    assert supplier.revision.startswith("89b84c2e")
    assert supplier.attribution["author"] == "frankarobotics"
    assert supplier.restrictions.get("conditions")

    stats = registry.stats()
    assert stats["blobs"] == 0
    assert stats["receipts"] == 2


# ---------------------------------------------------------------------------
# Service entry point: one overlay exercises query, inspect and stage
# ---------------------------------------------------------------------------


def test_routes_exercise_query_inspect_and_stage_on_the_service_entry(
    registry: AssetRegistry, tmp_path: Path
):
    pytest.importorskip("pxr", reason="OpenUSD runtime (usd-core) is optional")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from ai_service.assets.routes import register_asset_routes

    app = FastAPI()
    # The same registration function the shared service entry point calls.
    register_asset_routes(app, registry=registry)
    registered = tuple(app.routes)
    register_asset_routes(app, registry=registry)  # idempotent
    assert tuple(app.routes) == registered
    asset_routes = [path for path in app.openapi()["paths"] if path.startswith("/api/assets/")]
    # 6 routes from 11.002/11B, qualification from 12.005, and the
    # receipt-authoritative project preview from 13.003 integration.
    assert len(asset_routes) == 8

    client = TestClient(app)

    providers = client.get("/api/assets/providers")
    assert providers.status_code == 200
    names = {row["name"] for row in providers.json()["providers"]}
    assert {"usd", "sdf", "mjcf", "simready", "supplier"} <= names

    query = client.post("/api/assets/query", json={"root": str(FIXTURES), "text": "bearing"})
    assert query.status_code == 200, query.text
    assert query.json()["count"] >= 1

    inspect = client.post(
        "/api/assets/inspect",
        json={"path": str(USDA_COMPLETE), "rights": {"view": "allowed"}},
    )
    assert inspect.status_code == 200, inspect.text
    preview = inspect.json()
    assert preview["status"] == "complete"
    assert preview["revision"] == _sha(USDA_COMPLETE)
    assert preview["required_bytes"]["total_bytes"] == USDA_COMPLETE.stat().st_size
    assert preview["availability"]["available"] is True
    assert preview["missing_dependencies"] == []
    assert preview["restrictions"]["blocked_actions"]

    staged = client.post(
        "/api/assets/stage",
        json={"path": str(USDA_COMPLETE), "rights": RIGHTS},
    )
    assert staged.status_code == 200, staged.text
    receipt = staged.json()
    assert receipt["status"] == "complete"
    assert receipt["staged"] and receipt["receipt_id"]
    store_after_stage = client.get("/api/assets/store").json()
    assert store_after_stage["blobs"] == 1

    # A traversal target is rejected with 422 and the store stays untouched.
    approved = tmp_path / "approved"
    approved.mkdir()
    outside = tmp_path / "outside.stl"
    outside.write_text(ASCII_STL, encoding="utf-8")
    escape = approved / "escape.sdf"
    escape.write_text(
        '<?xml version="1.0" ?>\n'
        '<sdf version="1.6"><model name="escape"><link name="l">'
        '<visual name="v"><geometry><mesh><uri>../outside.stl</uri></mesh></geometry></visual>'
        "</link></model></sdf>\n",
        encoding="utf-8",
    )
    blocked = client.post(
        "/api/assets/stage",
        json={"path": str(escape), "approved_root": str(approved), "rights": RIGHTS},
    )
    assert blocked.status_code == 422, blocked.text
    detail = blocked.json()["detail"]
    assert detail["status"] == "blocked"
    assert any("outside.stl" in reason for reason in detail["reasons"])

    # Paths outside the allowed workspace are refused with 403.
    outside_root = client.post("/api/assets/stage", json={"path": "/etc/passwd"})
    assert outside_root.status_code == 403

    # A missing file is a 404, not a server error.
    missing = client.post("/api/assets/stage", json={"path": str(tmp_path / "nope.usda")})
    assert missing.status_code == 404

    # An incomplete import is a verdict (200), never staged.
    incomplete = client.post(
        "/api/assets/stage", json={"path": str(USD_DIR / "missing_layer.usda")}
    )
    assert incomplete.status_code == 200, incomplete.text
    assert incomplete.json()["status"] == "incomplete"
    assert incomplete.json()["staged"] == []

    store_final = client.get("/api/assets/store").json()
    assert store_final["blobs"] == 1  # only the complete USD import staged
    assert store_final["receipts"] == 3  # complete + blocked + incomplete

    receipts = client.get("/api/assets/receipts").json()
    assert receipts["count"] == 3
    statuses = sorted(row["status"] for row in receipts["receipts"])
    assert statuses == ["blocked", "complete", "incomplete"]


if __name__ == "__main__":
    pytest.main([__file__, "-q"])

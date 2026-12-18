"""Offline contract tests for the pinned SimReady package manifest adapter."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from ai_service.assets import simready

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "simready_manifest"
PACKAGE = FIXTURES / "owned_bearing"
POLICY = json.loads((FIXTURES / "policy.json").read_text(encoding="utf-8"))
SUBMISSION = simready.Submission(**POLICY["submission"])
BEARING_LINE = (
    "https://huggingface.co/datasets/nvidia/simready-assets/resolve/"
    "653d91e182011f357cf1644013cc94ddf194d349/consumable_bearing_ball_a01/"
    "com.nvidia.simready.packaging.json"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def refresh_metadata_hash(package: Path, name: str) -> None:
    """Re-sign an owned mutation so a test reaches the intended validator."""
    manifest_path = package / simready.PACKAGING_FILENAME
    manifest = read_json(manifest_path)
    metadata_path = package / ".metadata" / name
    digest = sha256(metadata_path)
    for entry in manifest["metadata"]:
        if entry["name"] == name:
            entry["hash"]["sha256"] = digest
            break
    else:
        raise AssertionError(f"metadata entry not found: {name}")
    write_json(manifest_path, manifest)


def local_kwargs() -> dict:
    return {
        "package_rights": copy.deepcopy(POLICY["package_rights"]),
        "dependency_rights": copy.deepcopy(POLICY["dependency_rights"]),
        "source_frame": copy.deepcopy(POLICY["source_frame"]),
        "occurrences": copy.deepcopy(POLICY["occurrences"]),
        "attribution": copy.deepcopy(POLICY["attribution"]),
    }


def test_pinned_submission_line_preserves_exact_identity() -> None:
    submission = simready.parse_submission_line(BEARING_LINE)

    assert submission.repo_id == "nvidia/simready-assets"
    assert submission.revision == "653d91e182011f357cf1644013cc94ddf194d349"
    assert submission.asset_name == "consumable_bearing_ball_a01"
    assert submission.manifest_path == ("consumable_bearing_ball_a01/com.nvidia.simready.packaging.json")
    assert submission.url == BEARING_LINE
    assert submission.project_id == (
        "nvidia/simready-assets/consumable_bearing_ball_a01@653d91e182011f357cf1644013cc94ddf194d349"
    )
    assert simready.NVIDIA_BEARING_URL == BEARING_LINE


@pytest.mark.parametrize(
    "url",
    [
        BEARING_LINE.replace("https://", "http://", 1),
        BEARING_LINE.replace("653d91e182011f357cf1644013cc94ddf194d349", "main"),
        BEARING_LINE.replace("huggingface.co", "example.com"),
        BEARING_LINE + "?download=true",
        BEARING_LINE + "/extra",
        BEARING_LINE.replace("consumable_bearing_ball_a01", "%2e%2e"),
        BEARING_LINE.replace("https://", "https://user:secret@", 1),
        BEARING_LINE.replace("https://huggingface.co", "https://huggingface.co:bad"),
    ],
)
def test_submission_rejects_unpinned_or_ambiguous_urls(url: str) -> None:
    with pytest.raises(simready.SubmissionError):
        simready.parse_submission_line(url)


def test_manifest_validates_required_fields_and_conflicting_id() -> None:
    raw = (PACKAGE / simready.PACKAGING_FILENAME).read_bytes()
    manifest = simready.parse_packaging_manifest(raw)

    assert manifest.package_id == "simready.hf.owned.simready-fixtures.bearing_a01.r1"
    assert manifest.license == "LicenseRef-SZM-Forge-Owned-Fixture"
    assert manifest.format_version == "1.0"
    assert manifest.sha256 == hashlib.sha256(raw).hexdigest()
    assert {entry.path for entry in manifest.metadata} == {
        ".metadata/com.nvidia.simready.root_usds.json",
        ".metadata/com.nvidia.simready.packaging.bom.json",
    }

    with pytest.raises(simready.ManifestError, match="package_id"):
        simready.parse_packaging_manifest(raw, expected_package_id="some.other.package")


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("package_id", "", "package_id"),
        ("package_id", "bad id", "package_id"),
        ("license", "", "license"),
        ("license", "   ", "license"),
        ("format_version", "2.0", "format_version"),
        ("format_version", 1.0, "format_version"),
    ],
)
def test_manifest_rejects_invalid_required_fields(field: str, value: object, message: str) -> None:
    raw = read_json(PACKAGE / simready.PACKAGING_FILENAME)
    raw[field] = value
    with pytest.raises(simready.ManifestError, match=message):
        simready.parse_packaging_manifest(json.dumps(raw).encode("utf-8"))


def test_manifest_rejects_metadata_path_escape_and_bad_hash() -> None:
    raw = read_json(PACKAGE / simready.PACKAGING_FILENAME)
    raw["metadata"][0]["name"] = "../outside.json"
    with pytest.raises(simready.ManifestError, match="path"):
        simready.parse_packaging_manifest(json.dumps(raw).encode("utf-8"))

    raw = read_json(PACKAGE / simready.PACKAGING_FILENAME)
    raw["metadata"][0]["hash"]["sha256"] = "not-a-sha256"
    with pytest.raises(simready.ManifestError, match="sha256"):
        simready.parse_packaging_manifest(json.dumps(raw).encode("utf-8"))


def test_offline_owned_package_replay_preserves_hashes_url_frame_and_rights() -> None:
    result = simready.replay_local_package(PACKAGE, SUBMISSION, **local_kwargs())

    assert result["status"] == "resolved"
    assert result["manifest_status"] == "verified"
    assert result["provider"] == "owned"
    assert result["project_id"] == SUBMISSION.project_id
    assert result["package_id"] == "simready.hf.owned.simready-fixtures.bearing_a01.r1"
    assert result["revision"] == "r1"
    assert result["manifest_url"] == "fixture://owned/bearing_a01/r1"
    assert result["manifest_sha256"] == sha256(PACKAGE / simready.PACKAGING_FILENAME)
    assert result["path"] == "simready_usd/owned_bearing.usda"
    assert result["sha256"] == sha256(PACKAGE / result["path"])
    assert result["source"] == POLICY["source_frame"]
    assert result["occurrences"] == POLICY["occurrences"]
    assert result["occurrences"][0]["translation_m"] == [0.1, 0.0, 0.0]
    assert result["attribution"] == {
        "author": "SZM Forge fixture authors",
        "notice": "Owned synthetic test fixture; no third-party payload.",
        "license": "LicenseRef-SZM-Forge-Owned-Fixture",
        "source_url": "fixture://owned/bearing_a01/r1",
    }
    assert result["rights"] == POLICY["package_rights"]
    assert result["dependencies"] == [
        {
            "path": "simready_usd/payloads/bearing.usda",
            "size": (PACKAGE / "simready_usd/payloads/bearing.usda").stat().st_size,
            "sha256": sha256(PACKAGE / "simready_usd/payloads/bearing.usda"),
            "rights": POLICY["dependency_rights"]["simready_usd/payloads/bearing.usda"],
            "status": "verified",
        }
    ]
    assert result["eligible"] == {
        "preview": False,
        "collision": False,
        "dynamics": False,
        "manufacture": False,
        "redistribute": True,
    }
    assert "scene_adapter_required" in {item["code"] for item in result["diagnostics"]}
    simready.authorize(result, "redistribute")
    with pytest.raises(PermissionError):
        simready.authorize(result, "preview")


def test_missing_package_or_dependency_view_right_reads_no_payload(tmp_path: Path) -> None:
    calls: list[str] = []

    def resolver(path: str) -> bytes:
        calls.append(path)
        return (PACKAGE / path).read_bytes()

    kwargs = local_kwargs()
    kwargs["package_rights"]["view"] = "unknown"
    with pytest.raises(simready.RightsError, match="view"):
        simready.replay_local_package(PACKAGE, SUBMISSION, payload_resolver=resolver, **kwargs)
    assert calls == []

    kwargs = local_kwargs()
    kwargs["dependency_rights"]["simready_usd/payloads/bearing.usda"]["view"] = "denied"
    with pytest.raises(simready.RightsError, match="view"):
        simready.replay_local_package(PACKAGE, SUBMISSION, payload_resolver=resolver, **kwargs)
    assert calls == []


def test_unknown_redistribution_right_cannot_authorize_transfer() -> None:
    kwargs = local_kwargs()
    kwargs["dependency_rights"]["simready_usd/payloads/bearing.usda"]["redistribute"] = "unknown"
    result = simready.replay_local_package(PACKAGE, SUBMISSION, **kwargs)

    assert result["status"] == "resolved"
    assert result["eligible"]["redistribute"] is False
    with pytest.raises(PermissionError, match="redistribute"):
        simready.authorize(result, "redistribute")


def test_root_path_escape_is_rejected_even_with_refreshed_metadata_hash(tmp_path: Path) -> None:
    package = tmp_path / "package"
    import shutil

    shutil.copytree(PACKAGE, package)
    root_metadata = package / ".metadata" / simready.ROOT_USDS_FILENAME
    value = read_json(root_metadata)
    value["entries"] = ["../outside.usda"]
    write_json(root_metadata, value)
    refresh_metadata_hash(package, simready.ROOT_USDS_FILENAME)

    with pytest.raises(simready.ManifestError, match="path"):
        simready.replay_local_package(package, SUBMISSION, **local_kwargs())


def test_hash_mismatch_is_rejected_without_corrupting_prior_result(tmp_path: Path) -> None:
    import shutil

    prior = simready.replay_local_package(PACKAGE, SUBMISSION, **local_kwargs())
    prior_snapshot = copy.deepcopy(prior)
    package = tmp_path / "package"
    shutil.copytree(PACKAGE, package)
    payload = package / "simready_usd/payloads/bearing.usda"
    payload.write_bytes(payload.read_bytes() + b"\n# owned corruption\n")

    with pytest.raises(simready.IntegrityError, match="sha256"):
        simready.replay_local_package(package, SUBMISSION, **local_kwargs())

    assert prior == prior_snapshot
    assert simready.replay_local_package(PACKAGE, SUBMISSION, **local_kwargs()) == prior_snapshot


def test_missing_payload_returns_locked_metadata_with_unresolved_path(tmp_path: Path) -> None:
    import shutil

    package = tmp_path / "package"
    shutil.copytree(PACKAGE, package)
    missing = "simready_usd/payloads/bearing.usda"
    (package / missing).unlink()

    result = simready.replay_local_package(package, SUBMISSION, **local_kwargs())

    assert result["status"] == "locked"
    assert result["manifest_status"] == "verified"
    assert result["manifest_sha256"] == sha256(package / simready.PACKAGING_FILENAME)
    assert result["dependencies"][0]["status"] == "unavailable"
    assert result["dependencies"][0]["path"] == missing
    assert not any(result["eligible"].values())
    diagnostic = next(item for item in result["diagnostics"] if item["code"] == "payload_unavailable")
    assert diagnostic["path"] == missing


def test_declared_roots_require_explicit_unambiguous_selection(tmp_path: Path) -> None:
    import shutil

    package = tmp_path / "package"
    shutil.copytree(PACKAGE, package)
    root_metadata = package / ".metadata" / simready.ROOT_USDS_FILENAME
    value = read_json(root_metadata)
    value["entries"] = [
        "simready_usd/owned_bearing.usda",
        "simready_usd/payloads/bearing.usda",
    ]
    write_json(root_metadata, value)
    refresh_metadata_hash(package, simready.ROOT_USDS_FILENAME)
    (package / "simready_usd/unlisted.usda").write_text("#usda 1.0\n", encoding="utf-8")

    with pytest.raises(simready.RootSelectionError, match="root_path"):
        simready.replay_local_package(package, SUBMISSION, **local_kwargs())

    kwargs = local_kwargs()
    result = simready.replay_local_package(
        package,
        SUBMISSION,
        root_path="simready_usd/owned_bearing.usda",
        **kwargs,
    )
    assert result["path"] == "simready_usd/owned_bearing.usda"
    assert "simready_usd/unlisted.usda" not in {item["path"] for item in result["dependencies"]}


def test_missing_source_units_are_rejected_before_payload_read() -> None:
    calls: list[str] = []

    def resolver(path: str) -> bytes:
        calls.append(path)
        return (PACKAGE / path).read_bytes()

    kwargs = local_kwargs()
    del kwargs["source_frame"]["metres_per_unit"]
    with pytest.raises(simready.ManifestError, match="metres_per_unit"):
        simready.replay_local_package(PACKAGE, SUBMISSION, payload_resolver=resolver, **kwargs)
    assert calls == []


def test_missing_registered_metadata_reads_no_payload(tmp_path: Path) -> None:
    import shutil

    package = tmp_path / "package"
    shutil.copytree(PACKAGE, package)
    (package / ".metadata" / simready.BOM_FILENAME).unlink()
    calls: list[str] = []

    def resolver(path: str) -> bytes:
        calls.append(path)
        return (package / path).read_bytes()

    result = simready.replay_local_package(
        package,
        SUBMISSION,
        payload_resolver=resolver,
        **local_kwargs(),
    )

    assert result["status"] == "locked"
    assert calls == []
    assert "metadata_unavailable" in {item["code"] for item in result["diagnostics"]}
    assert not any(result["eligible"].values())


def test_asset_named_root_precedes_ambiguous_fallback_files(tmp_path: Path) -> None:
    (tmp_path / "bearing_a01.usda").write_text("#usda 1.0\n", encoding="utf-8")
    (tmp_path / "other_a.usda").write_text("#usda 1.0\n", encoding="utf-8")
    (tmp_path / "other_b.usda").write_text("#usda 1.0\n", encoding="utf-8")

    assert simready._discover_root(tmp_path, "bearing_a01", None) == "bearing_a01.usda"


def test_public_exports_and_manifest_input_type_are_explicit() -> None:
    assert all(hasattr(simready, name) for name in simready.__all__)
    with pytest.raises(simready.ManifestError, match="bytes"):
        simready.parse_packaging_manifest("not bytes")  # type: ignore[arg-type]


def test_remote_resolution_downloads_only_pinned_manifest_without_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HF_TOKEN", "must-not-be-captured")
    cache = tmp_path / "cache"
    cache.mkdir()
    manifest_path = cache / "snapshot" / SUBMISSION.manifest_path
    manifest_path.parent.mkdir(parents=True)
    raw = (PACKAGE / simready.PACKAGING_FILENAME).read_bytes()
    manifest_path.write_bytes(raw)
    bearing = simready.parse_submission_line(BEARING_LINE)
    remote_path = cache / "snapshot" / bearing.manifest_path
    remote_path.parent.mkdir(parents=True)
    remote_path.write_bytes(raw)
    calls: list[dict] = []

    def downloader(**kwargs: object) -> object:
        calls.append(kwargs)
        if kwargs["dry_run"]:
            return SimpleNamespace(
                commit_hash=bearing.revision,
                file_size=len(raw),
                filename=bearing.manifest_path,
                local_path=str(remote_path),
                is_cached=False,
                will_download=True,
            )
        return str(remote_path)

    result = simready.resolve_pinned_manifest(
        BEARING_LINE,
        cache_dir=cache,
        downloader=downloader,
        timeout=3.0,
        expected_package_id="simready.hf.owned.simready-fixtures.bearing_a01.r1",
    )

    assert len(calls) == 2
    assert [call["dry_run"] for call in calls] == [True, False]
    for call in calls:
        assert call["repo_id"] == "nvidia/simready-assets"
        assert call["filename"] == bearing.manifest_path
        assert call["repo_type"] == "dataset"
        assert call["revision"] == bearing.revision
        assert call["token"] is False
        assert call["endpoint"] == "https://huggingface.co"
        assert call["cache_dir"] == str(cache)
        assert call["etag_timeout"] == 3.0
        assert "headers" not in call
        assert "local_dir" not in call
    assert result["status"] == "locked"
    assert result["manifest_status"] == "verified"
    assert result["manifest_url"] == BEARING_LINE
    assert result["manifest_sha256"] == hashlib.sha256(raw).hexdigest()
    assert result["package_id"] == "simready.hf.owned.simready-fixtures.bearing_a01.r1"
    assert result["dependencies"] == []
    assert not any(result["eligible"].values())
    assert "must-not-be-captured" not in json.dumps(result)
    assert "payload_locked" in {item["code"] for item in result["diagnostics"]}


def test_remote_access_block_is_sanitized_and_locked(tmp_path: Path) -> None:
    class Denied(Exception):
        def __init__(self) -> None:
            self.response = SimpleNamespace(status_code=403)
            super().__init__("secret-token-must-not-leak")

    def downloader(**kwargs: object) -> object:
        raise Denied()

    result = simready.resolve_pinned_manifest(
        BEARING_LINE,
        cache_dir=tmp_path,
        downloader=downloader,
    )

    assert result["status"] == "locked"
    assert result["manifest_status"] == "unavailable"
    assert result["manifest_sha256"] is None
    assert result["manifest_url"] == BEARING_LINE
    assert result["diagnostics"][0]["code"] == "access_denied"
    assert "secret-token-must-not-leak" not in json.dumps(result)


def test_remote_revision_mismatch_stops_before_file_download(tmp_path: Path) -> None:
    bearing = simready.parse_submission_line(BEARING_LINE)
    calls: list[dict] = []

    def downloader(**kwargs: object) -> object:
        calls.append(kwargs)
        return SimpleNamespace(
            commit_hash="f" * 40,
            file_size=10,
            filename=bearing.manifest_path,
            local_path=str(tmp_path / "unused"),
            is_cached=False,
            will_download=True,
        )

    with pytest.raises(simready.IntegrityError, match="revision"):
        simready.resolve_pinned_manifest(BEARING_LINE, cache_dir=tmp_path, downloader=downloader)
    assert len(calls) == 1
    assert calls[0]["dry_run"] is True


def test_remote_dependency_unavailable_stays_visible(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def missing() -> object:
        raise ImportError("optional test double")

    monkeypatch.setattr(simready, "_load_downloader", missing)
    result = simready.resolve_pinned_manifest(BEARING_LINE, cache_dir=tmp_path)

    assert result["status"] == "locked"
    assert result["diagnostics"][0]["code"] == "dependency_unavailable"


def test_cancellation_propagates_without_a_success_shaped_result(tmp_path: Path) -> None:
    def cancelled(**kwargs: object) -> object:
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        simready.resolve_pinned_manifest(BEARING_LINE, cache_dir=tmp_path, downloader=cancelled)

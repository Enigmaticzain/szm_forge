from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "scripts" / "install_desktop_linux.sh"
SOURCE_SHA = "a" * 40

REQUIRED = (
    "SZM_Forge",
    "run-desktop.sh",
    "run-web.sh",
    "BUILD-IDENTITY.txt",
    "SHA256SUMS",
    "RUNTIME-FILES.txt",
    "ui/index.html",
    "ui/build-info.json",
    "webui/dist/index.html",
    "webui/backend/server.js",
    "webui/backend/ecsInspector.js",
    "cad_service/main.py",
    "cad_service/requirements.txt",
    "cad_kernel/__init__.py",
    "cad_kernel/sketch.py",
    "ai_service/main.py",
    "ai_service/requirements/base.txt",
    "assets/splash/szm_forge_logo.ppm",
    "machine_data/sample_cnc_mill.json",
    "machine_data/sample_cnc_mill_compact.json",
    "machine_data/sample_robot_arm.json",
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_bundle(tmp_path: Path, label: str, *, source_sha: str = SOURCE_SHA,
                source_dirty: str = "0", ui_payload: str | None = None) -> tuple[Path, Path]:
    stage_parent = tmp_path / f"stage-{label}"
    shutil.rmtree(stage_parent, ignore_errors=True)
    stage = stage_parent / "szm-forge"
    stage.mkdir(parents=True)
    ui = ui_payload if ui_payload is not None else f"workshop-html-{label}"
    (stage / "ui").mkdir()
    (stage / "webui/dist").mkdir(parents=True)
    (stage / "webui/backend").mkdir(parents=True)
    (stage / "cad_service").mkdir()
    (stage / "cad_kernel").mkdir()
    (stage / "ai_service/requirements").mkdir(parents=True)
    (stage / "machine_data").mkdir()

    ui_bytes = ui.encode()
    (stage / "ui/index.html").write_bytes(ui_bytes)
    (stage / "ui/build-info.json").write_text(json.dumps({
        "schema": "szm-forge-ui-build/1",
        "git_sha": source_sha,
        "dirty": False,
        "index_html_sha256": hashlib.sha256(ui_bytes).hexdigest(),
    }), encoding="utf-8")
    (stage / "webui/dist/index.html").write_text(f"dashboard-{label}", encoding="utf-8")

    executable = stage / "SZM_Forge"
    executable.write_text(
        "#!/bin/sh\n"
        "set -eu\n"
        "cd \"$(dirname -- \"$0\")\"\n"
        "if [ \"${1:-}\" = --verify-bundle ]; then\n"
        "  expected=\"${2:-}\"\n"
        "  native=$(sed -n 's/^native_git_sha=//p' BUILD-IDENTITY.txt)\n"
        "  ui_sha=$(sha256sum ui/index.html | cut -d ' ' -f1)\n"
        "  recorded_ui=$(sed -n 's/^ui_index_sha256=//p' BUILD-IDENTITY.txt)\n"
        "  [ \"$expected\" = \"$native\" ] && [ \"$ui_sha\" = \"$recorded_ui\" ]\n"
        "  exit $?\n"
        "fi\n"
        "sed -n 's/^native_git_sha=/native_git_sha=/p' BUILD-IDENTITY.txt\n"
        "",
        encoding="utf-8",
    )
    executable.chmod(0o755)
    for name in REQUIRED:
        path = stage / name
        if name in {"SZM_Forge", "ui/index.html", "ui/build-info.json", "webui/dist/index.html"}:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"fixture:{name}\n", encoding="utf-8")
    for name in ("run-desktop.sh", "run-web.sh"):
        script = stage / name
        script.write_text(
            "#!/bin/sh\n"
            "set -eu\n"
            "ROOT=$(CDPATH= cd -- \"$(dirname -- \"$0\")\" && pwd)\n"
            "cd \"$ROOT\"\n"
            "exec ./SZM_Forge \"$@\"\n",
            encoding="utf-8",
        )
        script.chmod(0o755)

    ui_sha = _sha(stage / "ui/index.html")
    dashboard_sha = _sha(stage / "webui/dist/index.html")
    (stage / "BUILD-IDENTITY.txt").write_text(
        f"source_git_sha={source_sha}\n"
        f"source_dirty={source_dirty}\n"
        f"native_git_sha={source_sha}\n"
        f"ui_git_sha={source_sha}\n"
        f"ui_index_sha256={ui_sha}\n"
        f"dashboard_index_sha256={dashboard_sha}\n"
        "packaged_at=2026-12-13T00:00:00Z\n",
        encoding="utf-8",
    )
    files = sorted(
        path.relative_to(stage).as_posix()
        for path in stage.rglob("*")
        if path.is_file() and path.name not in {"RUNTIME-FILES.txt", "SHA256SUMS"}
    )
    (stage / "RUNTIME-FILES.txt").write_text("\n".join(files) + "\n", encoding="utf-8")
    with (stage / "SHA256SUMS").open("w", encoding="utf-8") as sums:
        for relative in sorted(p for p in files + ["RUNTIME-FILES.txt"]):
            digest = _sha(stage / relative)
            sums.write(f"{digest}  ./{relative}\n")

    archive = tmp_path / f"{label}.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(stage, arcname="szm-forge")
    sidecar = Path(f"{archive}.sha256")
    sidecar.write_text(f"{_sha(archive)}  {archive.name}\n", encoding="utf-8")
    return archive, sidecar


def install(archive: Path, prefix: Path, home: Path, *, desktop: bool = False) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.update({
        "HOME": str(home),
        "XDG_DATA_HOME": str(home / ".local/share"),
        "TMPDIR": str(home / "tmp"),
    })
    Path(env["TMPDIR"]).mkdir(parents=True, exist_ok=True)
    args = ["bash", str(INSTALLER), str(archive), "--prefix", str(prefix)]
    if not desktop:
        args.append("--no-desktop-entry")
    return subprocess.run(args, cwd="/tmp", env=env, text=True, capture_output=True, check=False)


def test_installer_moved_checksum_identical_reinstall_and_same_commit_ui_update(tmp_path: Path):
    home, prefix = tmp_path / "home", tmp_path / "prefix"
    home.mkdir()
    original, sidecar = make_bundle(tmp_path, "A")
    moved = tmp_path / "transfer" / "renamed-candidate.tar.gz"
    moved.parent.mkdir()
    moved_sidecar = Path(f"{moved}.sha256")
    shutil.move(original, moved)
    shutil.move(sidecar, moved_sidecar)
    assert not original.exists()

    first = install(moved, prefix, home)
    assert first.returncode == 0, first.stderr
    release_a = (prefix / "current").resolve()
    first_count = len(list((prefix / "releases").iterdir()))

    identical = install(moved, prefix, home)
    assert identical.returncode == 0, identical.stderr
    assert (prefix / "current").resolve() == release_a
    assert len(list((prefix / "releases").iterdir())) == first_count

    bundle_b, _ = make_bundle(tmp_path, "B", ui_payload="workshop-html-B-with-reviewed-change")
    changed = install(bundle_b, prefix, home)
    assert changed.returncode == 0, changed.stderr
    release_b = (prefix / "current").resolve()
    assert release_b != release_a
    assert release_a.is_dir() and release_b.is_dir()
    assert (release_b / "ui/index.html").read_text() == "workshop-html-B-with-reviewed-change"


def test_installer_rejects_modified_archive_malformed_identity_and_corrupt_release_without_switch(tmp_path: Path):
    home, prefix = tmp_path / "home", tmp_path / "prefix"
    home.mkdir()
    archive_a, _ = make_bundle(tmp_path, "A")
    installed = install(archive_a, prefix, home)
    assert installed.returncode == 0, installed.stderr
    release_a = (prefix / "current").resolve()

    archive_b, _ = make_bundle(tmp_path, "B", ui_payload="valid-B")
    with archive_b.open("ab") as output:
        output.write(b"tamper")
    tampered = install(archive_b, prefix, home)
    assert tampered.returncode != 0
    assert "Checksum mismatch" in tampered.stderr
    assert (prefix / "current").resolve() == release_a

    dirty_archive, _ = make_bundle(tmp_path, "dirty", source_dirty="1")
    dirty_result = install(dirty_archive, prefix, home)
    assert dirty_result.returncode != 0
    assert "dirty" in dirty_result.stderr.lower()
    assert (prefix / "current").resolve() == release_a

    malformed_archive, _ = make_bundle(tmp_path, "malformed", source_sha="not-a-git-sha")
    malformed_result = install(malformed_archive, prefix, home)
    assert malformed_result.returncode != 0
    assert "malformed source git sha" in malformed_result.stderr.lower()
    assert (prefix / "current").resolve() == release_a

    malformed_sidecar_archive, sidecar = make_bundle(tmp_path, "malformed-sidecar")
    sidecar.write_text("sha256 not-a-valid-sidecar\n", encoding="utf-8")
    sidecar_result = install(malformed_sidecar_archive, prefix, home)
    assert sidecar_result.returncode != 0
    assert "malformed" in sidecar_result.stderr.lower()
    assert (prefix / "current").resolve() == release_a

    coverage_archive, _ = make_bundle(tmp_path, "coverage")
    unpacked = tmp_path / "coverage-unpacked"
    unpacked.mkdir()
    with tarfile.open(coverage_archive, "r:gz") as tar:
        tar.extractall(unpacked, filter="data")
    coverage_root = unpacked / "szm-forge"
    sums = coverage_root / "SHA256SUMS"
    checksum_lines = sums.read_text(encoding="utf-8").splitlines()
    sums.write_text("\n".join(line for line in checksum_lines if "ui/index.html" not in line) + "\n", encoding="utf-8")
    coverage_archive.unlink()
    with tarfile.open(coverage_archive, "w:gz") as tar:
        tar.add(coverage_root, arcname="szm-forge")
    Path(f"{coverage_archive}.sha256").write_text(
        f"{_sha(coverage_archive)}  {coverage_archive.name}\n", encoding="utf-8",
    )
    coverage_result = install(coverage_archive, prefix, home)
    assert coverage_result.returncode != 0
    assert "coverage mismatch" in coverage_result.stderr.lower()
    assert (prefix / "current").resolve() == release_a

    archive_b, _ = make_bundle(tmp_path, "B", ui_payload="valid-B")
    update = install(archive_b, prefix, home)
    assert update.returncode == 0, update.stderr
    release_b = (prefix / "current").resolve()
    (release_b / "ui/index.html").write_text("corrupted-installed-ui", encoding="utf-8")
    conflict = install(archive_b, prefix, home)
    assert conflict.returncode != 0
    assert "corrupted" in conflict.stderr.lower()
    assert (prefix / "current").resolve() == release_b

    # Explicit rollback uses the retained immutable A release and survives a
    # launch from an unrelated working directory without source availability.
    current_new = prefix / "current.rollback"
    current_new.symlink_to(release_a)
    current_new.replace(prefix / "current")
    restarted = subprocess.run(
        [str(prefix / "current/run-desktop.sh")],
        cwd="/tmp",
        env={**os.environ, "HOME": str(home)},
        text=True,
        capture_output=True,
        check=False,
    )
    assert restarted.returncode == 0, restarted.stderr
    assert SOURCE_SHA in restarted.stdout
    assert (prefix / "current").resolve() == release_a


def test_installer_desktop_entry_stays_in_isolated_xdg_data_home(tmp_path: Path):
    home, xdg, prefix = tmp_path / "home", tmp_path / "xdg-data", tmp_path / "prefix with spaces"
    home.mkdir()
    xdg.mkdir()
    unrelated_dir = xdg / "applications"
    unrelated_dir.mkdir()
    unrelated_entry = unrelated_dir / "szm-forge-release.desktop"
    unrelated_entry.write_text("unrelated launcher; must remain untouched\n", encoding="utf-8")
    archive, _ = make_bundle(tmp_path, "desktop")
    env = os.environ.copy()
    env.update({"HOME": str(home), "XDG_DATA_HOME": str(xdg), "TMPDIR": str(tmp_path)})
    result = subprocess.run(
        ["bash", str(INSTALLER), str(archive), "--prefix", str(prefix)],
        cwd="/tmp", env=env, text=True, capture_output=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    entries = list((xdg / "applications").glob("szm-forge-candidate-*.desktop"))
    assert len(entries) == 1
    entry = entries[0]
    contents = entry.read_text(encoding="utf-8")
    assert str(prefix / "current/run-desktop.sh") in contents
    assert f"X-SZM-Forge-Prefix={prefix.resolve()}" in contents
    assert unrelated_entry.read_text(encoding="utf-8") == "unrelated launcher; must remain untouched\n"
    assert not list((home / ".local/share/applications").glob("szm-forge-candidate-*.desktop"))


def test_installer_rejects_unsafe_archive_paths_before_prefix_switch(tmp_path: Path):
    home, prefix = tmp_path / "home", tmp_path / "prefix"
    home.mkdir()
    archive, sidecar = make_bundle(tmp_path, "unsafe")
    payload = tmp_path / "unsafe-extract"
    payload.mkdir()
    with tarfile.open(archive, "r:gz") as source:
        source.extractall(payload, filter="data")
    bad_archive = tmp_path / "unsafe-path.tar.gz"
    with tarfile.open(bad_archive, "w:gz") as output:
        output.add(payload / "szm-forge", arcname="szm-forge")
        info = tarfile.TarInfo("szm-forge/../escape")
        info.size = 4
        import io
        output.addfile(info, io.BytesIO(b"evil"))
    Path(f"{bad_archive}.sha256").write_text(f"{_sha(bad_archive)}  unsafe-path.tar.gz\n", encoding="utf-8")
    result = install(bad_archive, prefix, home)
    assert result.returncode != 0
    assert "unsafe" in result.stderr.lower() or "unexpected" in result.stderr.lower()
    assert not (prefix / "current").exists()


def test_downloaded_replay_with_moved_bundle(tmp_path: Path):
    archive, _ = make_bundle(tmp_path, "A")
    before = _sha(archive)
    script = ROOT / "scripts/smoke_downloaded_release.sh"
    replay = subprocess.run(
        ["bash", str(script), str(archive), SOURCE_SHA],
        cwd=tmp_path, text=True, capture_output=True, timeout=45,
        env={**os.environ, "TMPDIR": str(tmp_path)},
    )
    assert replay.returncode == 0, replay.stdout + replay.stderr
    assert "corruption refusal and rollback" in replay.stdout
    assert _sha(archive) == before
    assert not list(tmp_path.glob("szm-replay.*"))

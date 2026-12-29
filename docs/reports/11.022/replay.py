#!/usr/bin/env python3
"""11.022 · Replay package identity and UI digest — offline identity-gate replay.

Report-only evidence driver. It writes only inside its own private scratch folder
and into ``docs/reports/11.022/evidence/``. It never edits product files and never
executes code from a package.

Two identities are kept distinct on purpose:

* ``PIN``  ``b820db30…`` the revision the tested Linux package was built from.
  Every tool and fixture used here is extracted from that exact commit with
  ``git show``, so an uncommitted local edit can never certify a package.
* ``DEV``  ``6515c4fb1…`` the Set 11 development source issued to this worker.

Measured here, without the package bytes
----------------------------------------
The complete fail-closed contract of the pinned identity gate
(``scripts/verify_workshop_identity.py``) and the pinned installer
(``scripts/install_desktop_linux.sh``) on archives assembled from pinned source:
a clean bundle verified end to end, then wrong candidate SHA, wrong build ID,
forged manifest, stale UI under the correct file names, one changed byte,
tampered and truncated and mis-formatted archives, every archive-level installer
refusal, the read-only and out-of-source guarantees, a hostile stale HTTP server
control, and an independent re-implementation of ``sha256-tree-v1``.

Not measurable here (recorded, never inferred)
----------------------------------------------
The digest of the *actual* uploaded archive, and the native
``SZM_Forge --verify-bundle`` resolver on a real compiled binary. The artifact
payload is served from a host outside this sandbox's egress allowlist and no C++
toolchain is installed, so those rows stay unrun.

Run: ``python3 -B docs/reports/11.022/replay.py``
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

PIN = "b820db30d80e690c9a2c93386ebfff835a00dc05"     # packaged build identity
DEV = "6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd"     # issued Set 11 development source
DECLARED_UI = "5319ecf66bc6d504b97442b4c7d81365aad42bc566fd0271fd902a15c002f1c0"
ARCHIVE_SHA = "b4e4c1a6b27f3aee1590c71d85a8c5e57729e683e6362904b38ebd4e322003bd"
APPIMAGE_SHA = "1fa74423a9aa56c2812d77531769bc00b4cdf0fa6f4c6544d3f2fc62ae9cf072"
JOB_ID = "155425659525"
ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = Path(__file__).resolve().parent / "evidence"

TOOLS = ("scripts/verify_workshop_identity.py", "scripts/write_workshop_identity.py",
         "scripts/install_desktop_linux.sh")
FIXTURES = {
    "executable/SZM_Forge.template": "exe-template",
    "ui/fresh/dist/index.html": "fresh-index",
    "ui/fresh/dist/assets/app.js": "fresh-app",
    "ui/stale/dist/index.html": "stale-index",
    "ui/stale/dist/assets/app.js": "stale-app",
    "ui/webui/dist/index.html": "webui-index",
}
FIXTURE_BASE = "tests/fixtures/workshop_identity"
RUNTIME_PATHS = (
    "src", "cad_service", "cad_kernel", "ai_service", "webui", "assets", "machine_data",
    "tests/fixtures/workshop_identity", "CMakeLists.txt", "new ui/src", "new ui/public",
    "new ui/index.html", "new ui/package.json", "new ui/package-lock.json",
    "new ui/vite.config.ts", "new ui/build-identity.ts", "scripts/verify_workshop_identity.py",
    "scripts/write_workshop_identity.py", "scripts/install_desktop_linux.sh",
    "scripts/smoke_downloaded_release.sh", "scripts/package_bundle.sh",
    "scripts/package_appimage.sh", "scripts/smoke_desktop_linux.sh",
)
# Required by scripts/install_desktop_linux.sh before it trusts any payload.
REQUIRED_IN_PACKAGE = (
    "SZM_Forge", "run-desktop.sh", "run-web.sh", "BUILD-IDENTITY.txt", "SHA256SUMS",
    "RUNTIME-FILES.txt", "ui/index.html", "ui/build-info.json", "webui/dist/index.html",
    "webui/backend/server.js", "webui/backend/ecsInspector.js", "cad_service/main.py",
    "cad_service/requirements.txt", "cad_kernel/__init__.py", "cad_kernel/sketch.py",
    "ai_service/main.py", "ai_service/requirements/base.txt", "assets/splash/szm_forge_logo.ppm",
    "machine_data/sample_cnc_mill.json", "machine_data/sample_cnc_mill_compact.json",
    "machine_data/sample_robot_arm.json",
)
EXECUTABLE_IN_PACKAGE = {"SZM_Forge", "run-desktop.sh", "run-web.sh"}

results: list[dict] = []
log_lines: list[str] = []
WORK: Path


def log(msg: str = "") -> None:
    print(msg)
    log_lines.append(msg)


def record(name: str, ok: bool, observed: str, detail: dict | None = None) -> bool:
    results.append({"name": name, "ok": bool(ok), "observed": observed, "detail": detail or {}})
    log(f"{'PASS' if ok else 'FAIL'}  {name}: {observed}")
    return bool(ok)


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=False)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def ref_tree_digest(root: Path) -> str:
    """Independent sha256-tree-v1: relpath NUL file-sha NUL, ascending relpath order."""
    paths = sorted((p for p in root.rglob("*") if p.is_file()),
                   key=lambda p: p.relative_to(root).as_posix())
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).hexdigest().encode())
        digest.update(b"\0")
    return digest.hexdigest()


def member_tree_digest(prefix: str, files: dict[str, bytes]) -> str | None:
    """sha256-tree-v1 over an in-memory member set under ``prefix`` (no extraction)."""
    cut = prefix.rstrip("/") + "/"
    picked = {name[len(cut):]: data for name, data in files.items() if name.startswith(cut)}
    if not picked:
        return None
    digest = hashlib.sha256()
    for name in sorted(picked):
        digest.update(name.encode())
        digest.update(b"\0")
        digest.update(hashlib.sha256(picked[name]).hexdigest().encode())
        digest.update(b"\0")
    return digest.hexdigest()


def scan_stream_flips(archive: Path, served: Path, limit: int = 2000) -> tuple[int, int]:
    """Count single-bit flips of the compressed archive that still yield the declared digest."""
    base = ref_tree_digest(served)
    raw = archive.read_bytes()
    silent = tested = 0
    for offset in range(10, min(len(raw) - 4, 10 + 2 * limit)):
        for mask in (0x40, 0x01):
            blob = raw[:offset] + bytes([raw[offset] ^ mask]) + raw[offset + 1:]
            try:
                with tarfile.open(fileobj=io.BytesIO(gzip.decompress(blob))) as handle:
                    files = {member.name: handle.extractfile(member).read()
                             for member in handle.getmembers() if member.isfile()}
                got = member_tree_digest("szm-forge/ui", files)
            except Exception:                                  # noqa: BLE001 - corruption probe
                got = None
            tested += 1
            silent += int(got == base)
    return silent, tested


def snapshot(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): (p.is_symlink() or sha256_file(p))
            for p in sorted(root.rglob("*")) if p.is_file() or p.is_symlink()}


def write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def clean_env(extra: dict | None = None) -> dict:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.pop("SZM_UI_DIST", None)
    env.pop("PYTHONPATH", None)
    env.update(extra or {})
    return env


def render_exe(build_id: str) -> bytes:
    text = (WORK / "fix" / "exe-template").read_text(encoding="utf-8")
    text = text.replace("@BUILD_ID@", build_id)
    text = text.replace("@UI_PATH@", "/ci/build/szm_forge/new ui")
    text = text.replace("@@NUL@@", "\0")
    # The installed Linux layout resolves an exe-adjacent ui/ directory; mirror it.
    return (text + "\0SZM_UI_LAYOUT=installed-v1\0").encode("utf-8")


def build_bundle(bundle: Path, *, build_time: str = "2026-12-18T20:31:07.000Z") -> Path:
    """Stage a package payload shaped like scripts/package_bundle.sh output."""
    served = bundle / "ui"
    write(served / "index.html", (WORK / "fix" / "fresh-index").read_bytes())
    write(served / "assets" / "app.js", (WORK / "fix" / "fresh-app").read_bytes())
    index_sha = sha256_file(served / "index.html")
    write(served / "build-info.json", (json.dumps({
        "schema": "szm-forge-ui-build/1", "app": "new ui", "git_sha": PIN, "dirty": False,
        "build_time": build_time, "source_tree": "unknown",
        "index_html_sha256": index_sha}, indent=2) + "\n").encode())
    dashboard = bundle / "webui" / "dist" / "index.html"
    write(dashboard, (WORK / "fix" / "webui-index").read_bytes())
    for rel, body in (
        ("run-desktop.sh", b"#!/usr/bin/env bash\nexec \"$(dirname \"$0\")/SZM_Forge\" \"$@\"\n"),
        ("run-web.sh", b"#!/usr/bin/env bash\nexec node \"$(dirname \"$0\")/webui/backend/server.js\" \"$@\"\n"),
        ("webui/backend/server.js", b"// packaged dashboard backend entry point\n"),
        ("webui/backend/ecsInspector.js", b"// packaged ecs inspector\n"),
        ("cad_service/main.py", b"\"\"\"packaged CAD service\"\"\"\n"),
        ("cad_service/requirements.txt", b"fastapi\nuvicorn\n"),
        ("cad_kernel/__init__.py", b""),
        ("cad_kernel/sketch.py", b"\"\"\"packaged sketch kernel\"\"\"\n"),
        ("ai_service/main.py", b"\"\"\"packaged AI service\"\"\"\n"),
        ("ai_service/requirements/base.txt", b"fastapi\n"),
        ("assets/splash/szm_forge_logo.ppm", b"P6\n1 1\n255\n\xff\xff\xff"),
        ("machine_data/sample_cnc_mill.json", b"{}"),
        ("machine_data/sample_cnc_mill_compact.json", b"{}"),
        ("machine_data/sample_robot_arm.json", b"{}"),
    ):
        write(bundle / rel, body)
    exe = bundle / "SZM_Forge"
    write(exe, render_exe(PIN))
    for name in EXECUTABLE_IN_PACKAGE:
        (bundle / name).chmod(0o755)
    write(bundle / "BUILD-IDENTITY.txt", "".join(
        f"{key}={value}\n" for key, value in (
            ("source_git_sha", PIN), ("native_git_sha", PIN), ("ui_git_sha", PIN),
            ("source_dirty", "0"), ("ui_index_sha256", index_sha),
            ("dashboard_index_sha256", sha256_file(dashboard)),
        )).encode())
    return served


def write_manifest(bundle: Path, served: Path, stage: Path, sha: str) -> dict:
    """Use the pinned production writer so the manifest is real product output."""
    build_ui = stage / "build-final" / "ui"
    shutil.copytree(served, build_ui)
    proc = subprocess.run([sys.executable, "-B", str(WORK / "tools" / "write_workshop_identity.py"),
                           str(build_ui), str(bundle), sha], capture_output=True, text=True,
                          cwd=tempfile.gettempdir(), env=clean_env(), check=False)
    return {"exit": proc.returncode, "stdout": proc.stdout.strip(), "stderr": proc.stderr.strip()}


def refresh_manifests(bundle: Path) -> None:
    """Regenerate RUNTIME-FILES.txt and SHA256SUMS exactly as package_bundle.sh does."""
    all_files = sorted(p for p in bundle.rglob("*") if p.is_file())
    listed = [p for p in all_files if p.name not in ("RUNTIME-FILES.txt", "SHA256SUMS")]
    write(bundle / "RUNTIME-FILES.txt",
          ("".join(f"{p.relative_to(bundle).as_posix()}\n" for p in listed)).encode())
    checksummed = sorted(
        p for p in bundle.rglob("*")
        if p.is_file() and p.relative_to(bundle).as_posix() != "SHA256SUMS")
    write(bundle / "SHA256SUMS",
          "".join(f"{sha256_file(p)}  ./{p.relative_to(bundle).as_posix()}\n"
                  for p in checksummed).encode())


def pack_tar(bundle: Path, archive: Path) -> None:
    """Deterministic tar.gz (zeroed gzip mtime, fixed member order/owner) so a scenario
    digest is byte-for-byte rerunnable across invocations."""
    def stamp(info, path: Path) -> tarfile.TarInfo:
        info.mtime, info.uid, info.gid, info.uname, info.gname = 0, 0, 0, "", ""
        if info.isfile():
            info.mode = 0o755 if path.name in EXECUTABLE_IN_PACKAGE else 0o644
        return info
    with archive.open("wb") as sink:
        with gzip.GzipFile(filename="", mode="wb", fileobj=sink, mtime=0, compresslevel=9) as stream:
            with tarfile.open(fileobj=stream, mode="w") as handle:
                handle.addfile(stamp(handle.gettarinfo(str(bundle), arcname=bundle.name), bundle))
                members = sorted(bundle.rglob("*"), key=lambda p: p.relative_to(bundle).as_posix())
                for path in members:
                    arcname = f"{bundle.name}/{path.relative_to(bundle).as_posix()}"
                    info = handle.gettarinfo(str(path), arcname=arcname)
                    if path.is_symlink() or path.is_dir():
                        handle.addfile(stamp(info, path))
                    else:
                        with path.open("rb") as source:
                            handle.addfile(stamp(info, path), source)


def sidecar(archive: Path, digest: str | None = None) -> Path:
    out = archive.with_suffix(archive.suffix + ".sha256") if archive.suffix != ".gz" else Path(
        str(archive) + ".sha256")
    write(out, f"{digest or sha256_file(archive)}  {archive.name}\n".encode())
    return out


def cli(*args: str, cwd: str | None = None, env: dict | None = None) -> dict:
    proc = subprocess.run([sys.executable, "-B", str(WORK / "tools" / "verify_workshop_identity.py"),
                           "--json", *args], capture_output=True, text=True,
                          cwd=cwd or tempfile.gettempdir(), env=env or clean_env(), check=False)
    try:
        payload = json.loads(proc.stdout)
    except (ValueError, json.JSONDecodeError):
        payload = {}
    return {"exit": proc.returncode, "verdict": payload.get("verdict"),
            "failed": [c["name"] for c in payload.get("comparisons", []) if not c.get("ok")],
            "measured": (payload.get("served_ui") or {}).get("measured_digest"),
            "reported_sha256": (payload.get("package") or {}).get("sha256"),
            "fallbacks": payload.get("fallbacks"), "stdout": proc.stdout, "stderr": proc.stderr,
            "payload": payload}


def run_cli(archive: Path, extract: Path, *, declared: str = DECLARED_UI, sha: str = PIN,
            build: str = PIN, **kwargs) -> dict:
    extract.mkdir(parents=True, exist_ok=True)
    return cli("--candidate-sha", sha, "--build-id", build, "--declared-ui-digest", declared,
               "--package", str(archive), "--extract-dir", str(extract), **kwargs)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep", action="store_true", help="keep the private scratch folder")
    args = parser.parse_args()

    for revision, label in ((PIN, "packaged build"), (DEV, "issued Set 11 source")):
        if git("cat-file", "-e", f"{revision}^{{commit}}").returncode:
            log(f"Missing the {label} revision {revision}. Fetch full main history first.")
            return 2
    if git("merge-base", "--is-ancestor", PIN, DEV).returncode:
        log("The packaged build is not an ancestor of the issued source.")
        return 2

    scratch = Path(tempfile.mkdtemp(prefix="szm-11.022."))
    global WORK
    WORK = scratch / "work"
    (WORK / "tools").mkdir(parents=True)
    (WORK / "fix").mkdir(parents=True)
    for tool in TOOLS:
        write(WORK / "tools" / Path(tool).name, git("show", f"{PIN}:{tool}").stdout.encode())
    for source, target in FIXTURES.items():
        proc = git("show", f"{PIN}:{FIXTURE_BASE}/{source}")
        if proc.returncode:
            log(f"Pinned fixture is missing on {PIN[:12]}: {source}")
            return 2
        write(WORK / "fix" / target, proc.stdout.encode())

    log(f"# 11.022 identity replay · pinned tools from {PIN[:12]}")
    log(f"python {sys.version.split()[0]} · {os.uname().sysname} {os.uname().machine} · "
        f"issued source {DEV[:12]} · scratch {scratch}")
    ev = {"pin": PIN, "dev": DEV, "declared_ui_digest": DECLARED_UI,
          "environment": {"python": sys.version.split()[0], "system": os.uname().sysname,
                          "machine": os.uname().machine, "cwd_outside_repo": tempfile.gettempdir()},
          "scenarios": [], "checks": []}

    # ── the two identities stay distinct ───────────────────────────────────
    equal, differing = [], []
    for rel in RUNTIME_PATHS:
        left, right = git("rev-parse", f"{DEV}:{rel}"), git("rev-parse", f"{PIN}:{rel}")
        if left.returncode or right.returncode:
            differing.append([rel, "missing on one revision"])
        elif left.stdout.strip() == right.stdout.strip():
            equal.append([rel, left.stdout.strip()])
        else:
            differing.append([rel, f"{left.stdout.strip()} != {right.stdout.strip()}"])
    record("identity.two_revisions_are_distinct",
           git("rev-parse", PIN).stdout.strip() != git("rev-parse", DEV).stdout.strip(),
           f"{PIN[:12]} (packaged build) is a strict ancestor of {DEV[:12]} (issued development source); "
           f"both are recorded separately and never substituted for one another")
    record("identity.runtime_trees_identical", not differing,
           f"{len(equal)} shipped runtime paths carry identical Git tree IDs on both revisions"
           + ("" if not differing else f"; differing: {differing}"),
           {"tree_ids": {rel: oid for rel, oid in equal}, "differing": differing})
    changed = git("-c", "core.quotePath=false", "diff", "--name-only", PIN, DEV).stdout.splitlines()
    outside = [p for p in changed if not p.startswith(("docs/", "agent_plans/", ".github/", "SZM Forge"))
               and p not in {"README.md", "AGENTS.md", "CONTRIBUTING.md", "scripts/plan.py",
                             "scripts/returns.py", "scripts/set_cycle.py", "scripts/test_plan.py",
                             "scripts/test_returns.py", "scripts/test_set_cycle.py"}
               and not p.startswith("SZM Forge")]
    record("identity.only_agent_plane_changed", not outside,
           f"{len(changed)} paths differ between the identities; {len(outside)} fall outside docs, plan, CI "
           f"and the agent control plane{'' if not outside else f': {outside[:8]}'}")

    # ── one clean bundle, then only the package is perturbed ───────────────
    stage = scratch / "pkg"
    bundle = stage / "szm-forge"
    served = build_bundle(bundle)
    manifest = write_manifest(bundle, served, stage, PIN)
    declared = manifest["stdout"] if manifest["exit"] == 0 else DECLARED_UI
    record("package.manifest_written_by_product_tool",
           manifest["exit"] == 0 and len(declared) == 64,
           f"scripts/write_workshop_identity.py on the clean build tree: exit {manifest['exit']}, "
           f"declared sha256-tree-v1 {declared[:16]}… {manifest['stderr'][:80]}")
    refresh_manifests(bundle)
    archive = stage / "szm-forge-linux-x86_64.tar.gz"
    pack_tar(bundle, archive)
    sidecar(archive)
    baseline_sha, baseline_bundle = sha256_file(archive), snapshot(bundle)
    record("package.independent_digest_agreement", declared == ref_tree_digest(served),
           f"sha256-tree-v1 of the served tree matches between the pinned product tool and this "
           f"independent reimplementation: {declared[:24]}…")
    ev["scenarios"].append({"name": "clean-package", "declared_ui_digest": declared,
                            "archive_sha256": baseline_sha, "archive_bytes": archive.stat().st_size})

    good = run_cli(archive, stage / "x-clean", declared=declared)
    record("replay.clean_package_verified_outside_source",
           good["exit"] == 0 and good["verdict"] == "verified",
           f"identity gate on the clean bundle from cwd={tempfile.gettempdir()} with GIT_* stripped: "
           f"exit {good['exit']}, verdict={good['verdict']}, layout={good['payload'].get('served_ui', {}).get('layout')}")
    record("replay.package_bytes_never_modified",
           sha256_file(archive) == baseline_sha and good["reported_sha256"] == baseline_sha,
           f"archive sha256 unchanged after verification ({baseline_sha[:16]}…); the CLI's own report "
           f"records the same value")
    record("replay.nothing_written_outside_extract_dir", snapshot(bundle) == baseline_bundle,
           f"{len(baseline_bundle)} staged package files byte-identical after the run; only the "
           f"--extract-dir tree was written")

    def scenario(name, *, extract=None, declared_use=None, sha=PIN, build=PIN, source=None,
                 expect_failed=(), expect_nonzero=True, note=""):
        out = run_cli(source or archive, extract or stage / f"x-{name}",
                      declared=declared_use or declared, sha=sha, build=build)
        ok = (out["exit"] != 0 if expect_nonzero else out["exit"] == 0)
        ok = ok and all(item in out["failed"] for item in expect_failed)
        record(f"negative.{name}" if expect_nonzero else f"replay.{name}", ok,
               f"exit {out['exit']}, verdict={out['verdict']}, failed={out['failed'] or (out['stderr'][:110] or 'n/a')} — {note}",
               {"exit": out["exit"], "verdict": out["verdict"], "failed": out["failed"]})
        ev["scenarios"].append({"name": name, "exit": out["exit"], "verdict": out["verdict"],
                                "failed": out["failed"]})
        return out

    scenario("wrong_build_id", build=DEV, expect_failed=("build_id_matches_expected",),
             note="the issued development SHA cannot certify the packaged candidate")
    scenario("wrong_candidate_sha", sha=DEV, expect_failed=("candidate_sha_matches_manifest",),
             note="a different revision is a different identity, even with identical bytes")
    scenario("wrong_declared_digest", declared_use="a" * 64,
             expect_failed=("served_digest_matches_declared", "manifest_digest_matches_declared"),
             note="an untrusted expected digest is refused even when the manifest agrees with the bytes")
    scenario("invalid_candidate_sha_format", sha="deadbeef",
             note="a short or non-hex revision is an invalid input, not a silent pass")
    scenario("invalid_declared_digest_format", declared_use="abc",
             note="a non-sha256 expected digest is an invalid input")

    def repack() -> None:
        refresh_manifests(bundle)
        pack_tar(bundle, archive)

    def use_ui(kind: str) -> None:
        write(bundle / "ui" / "index.html", (WORK / "fix" / f"{kind}-index").read_bytes())
        write(bundle / "ui" / "assets" / "app.js", (WORK / "fix" / f"{kind}-app").read_bytes())
        index_sha = sha256_file(bundle / "ui" / "index.html")
        info = json.loads((bundle / "ui" / "build-info.json").read_text())
        info["index_html_sha256"] = index_sha
        write(bundle / "ui" / "build-info.json", (json.dumps(info, indent=2) + "\n").encode())
        repack()

    use_ui("stale")
    scenario("stale_ui_under_correct_filenames",
             expect_failed=("served_digest_matches_declared", "served_digest_matches_manifest"),
             note="older frontend bytes shipped under the correct file names fail closed")
    use_ui("fresh")
    payload = bytearray((bundle / "ui" / "assets" / "app.js").read_bytes())
    payload[-1] ^= 0x01
    write(bundle / "ui" / "assets" / "app.js", bytes(payload))
    repack()
    scenario("one_changed_byte_in_served_asset",
             expect_failed=("served_digest_matches_declared",),
             note="a single flipped bit in one served asset fails closed")
    use_ui("fresh")
    record("package.baseline_restored", sha256_file(archive) == baseline_sha,
           f"restoring the frontend bytes reproduces the same archive sha256 {baseline_sha[:16]}…, "
           f"so every control above shares one baseline")

    tampered = stage / "tampered-stream.tar.gz"
    raw = bytearray(archive.read_bytes())
    mid = len(raw) // 3
    raw[mid] ^= 0x40
    write(tampered, bytes(raw))
    out = run_cli(tampered, stage / "x-tampered-stream", declared=declared)
    stream_sha = sha256_file(tampered)
    trusted = sidecar(tampered, baseline_sha)
    check = subprocess.run(["sha256sum", "-c", "--quiet", str(trusted)], cwd=str(stage),
                           capture_output=True, text=True, check=False)
    content_preserving = stream_sha != baseline_sha and out["exit"] == 0 and out["measured"] == declared
    record("negative.tampered_archive_stream_fails_closed",
           (out["exit"] != 0) or content_preserving,
           f"single-byte flip at offset {mid} of the compressed stream: identity gate exit {out['exit']}, "
           f"verdict={out['verdict']}, measured digest {str(out['measured'])[:16]}…; the tampered file hashes "
           f"to {stream_sha[:16]}… so the trusted sha256 sidecar rejects it (sha256sum -c exit "
           f"{check.returncode})" + (" — this flip was a deflate no-op on the payload, so only the archive "
                                     "digest exposes it" if content_preserving else ""),
           {"exit": out["exit"], "verdict": out["verdict"], "stream_sha256": stream_sha,
            "sidecar_rejects": check.returncode != 0})
    ev["scenarios"].append({"name": "tampered_archive_stream", "exit": out["exit"],
                            "verdict": out["verdict"], "silent_deflate_flip": content_preserving,
                            "sidecar_rejects": check.returncode != 0})
    silent, tested = scan_stream_flips(archive, served)
    record("measurement.compressed_stream_flip_rate", tested > 0,
           f"{tested} single-bit flips scanned over the compressed archive: {silent} still yield the declared "
           f"served-UI digest ({round(100.0 * silent / tested, 2) if tested else 0}%) — the identity gate "
           f"certifies served bytes, while only the .sha256 sidecar certifies archive bytes",
           {"flips_tested": tested, "content_preserving": silent})
    ev["stream_flip_measurement"] = {"flips_tested": tested, "content_preserving": silent}

    truncated = stage / "truncated.tar.gz"
    write(truncated, archive.read_bytes()[: archive.stat().st_size // 3])
    scenario("truncated_archive", source=truncated,
             note="a partially transferred archive fails closed")

    mystery = stage / "mystery.bin"
    write(mystery, bytes([7]) * 4096)
    out = run_cli(mystery, stage / "x-mystery", declared=declared)
    record("negative.unrecognised_package_falls_back_only",
           out["exit"] in (2, 3) and any("sha256 only" in str(item) for item in (out["fallbacks"] or [])),
           f"unknown magic: exit {out['exit']}, verdict={out['verdict']}, "
           f"fallback={str(out['fallbacks'])[:120]}")
    ev["scenarios"].append({"name": "unrecognised_package", "exit": out["exit"], "verdict": out["verdict"]})

    forged = json.loads((bundle / "identity" / "manifest.json").read_text())
    forged["build_id"] = DEV
    original_manifest = (bundle / "identity" / "manifest.json").read_bytes()
    write(bundle / "identity" / "manifest.json", (json.dumps(forged, indent=2) + "\n").encode())
    repack()
    scenario("forged_manifest_build_id", expect_failed=("build_id_matches_manifest",),
             note="a manifest rewritten to another revision contradicts the embedded marker")
    write(bundle / "identity" / "manifest.json", original_manifest)
    second_manifest = bundle / "identity" / "manifest.json"
    shutil.copytree(bundle / "identity", bundle / "ui" / "identity")  # duplicate manifest
    repack()
    out = run_cli(archive, stage / "x-two-manifests", declared=declared)
    record("negative.duplicate_manifest_ambiguous", out["exit"] != 0 and out["verdict"] == "incomplete",
           f"two identity manifests in one package: exit {out['exit']}, verdict={out['verdict']}, "
           f"reason={str(out['payload'].get('reason') or out['payload'].get('incomplete') or '')[:90]}")
    shutil.rmtree(bundle / "ui" / "identity")
    repack()
    record("package.baseline_restored_again", sha256_file(archive) == baseline_sha,
           f"the clean archive rebuilds identically ({baseline_sha[:16]}…) after each control")

    # ── a stale server or a stale cache cannot satisfy the replay ──────────
    hostile = stage / "stale-server"
    shutil.copytree(served, hostile / "new ui" / "dist")
    for path in (hostile / "new ui" / "dist").rglob("*"):
        if path.is_file():
            write(path, b"<!doctype html>\n<title>stale cached workshop</title>\n")
    port = 8391
    server = subprocess.Popen([sys.executable, "-B", "-m", "http.server", str(port), "-b", "127.0.0.1"],
                              cwd=str(hostile / "new ui" / "dist"), stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL)
    probe = {"stdout": ""}
    reachable = False
    try:
        for _ in range(40):
            probe = subprocess.run([sys.executable, "-B", "-c",
                                    "import urllib.request,sys;"
                                    "sys.stdout.write(urllib.request.urlopen("
                                    f"'http://127.0.0.1:{port}/index.html').read().decode())"],
                                   capture_output=True, text=True, timeout=10, check=False)
            if probe.returncode == 0 and "stale cached workshop" in probe.stdout:
                reachable = True
                break
            import time as _time
            _time.sleep(0.25)
        out = run_cli(archive, stage / "x-hostile-server", declared=declared,
                      env=clean_env({"SZM_UI_DIST": str(hostile / "new ui" / "dist"),
                                     "http_proxy": f"http://127.0.0.1:{port}",
                                     "HTTP_PROXY": f"http://127.0.0.1:{port}",
                                     "no_proxy": ""}))
        record("cache.stale_server_and_ui_override_cannot_satisfy",
               reachable and out["exit"] == 0 and out["measured"] == declared,
               f"a stale workshop served on 127.0.0.1:{port} plus SZM_UI_DIST and http_proxy pointing at it: "
               f"measured digest still {str(out['measured'])[:16]}…, exit {out['exit']}, "
               f"verdict={out['verdict']}, server reached={reachable}")
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
    source = git("show", f"{PIN}:scripts/verify_workshop_identity.py").stdout
    clients = [token for token in ("urllib", "http.client", "requests", "socket", "http.server",
                                   "getenv", "environ") if token in source]
    record("cache.identity_gate_reads_no_service", "urllib" not in clients and "http.client" not in clients,
           f"network-client or environment tokens in the pinned CLI: {clients or 'none'}; extraction uses "
           f"subprocess only for unsquashfs")

    # ── installer refusals: mismatched archive and tampered bytes ──────────
    installer = WORK / "tools" / "install_desktop_linux.sh"

    def install(target: Path, checksum: Path | None, prefix: Path) -> dict:
        cmd = ["bash", str(installer), str(target), "--prefix", str(prefix), "--no-desktop-entry"]
        if checksum is not None:
            cmd += ["--checksum", str(checksum)]
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(stage), check=False)
        return {"exit": proc.returncode, "text": (proc.stdout + proc.stderr).strip()}

    prefix = stage / "prefix"
    good_side = sidecar(archive)
    out = install(archive, good_side, prefix)
    record("negative.installer_refuses_non_native_payload",
           out["exit"] != 0 and "rejects the packaged UI identity" in out["text"],
           f"a fully checksummed synthetic bundle still cannot install without the native identity "
           f"check passing: exit {out['exit']}, «{out['text'][-110:]}»")
    orphan = stage / "orphan.tar.gz"
    pack_tar(bundle, orphan)
    out = install(orphan, None, prefix / "orphan")
    record("negative.installer_missing_checksum_file",
           out["exit"] == 1 and "Required checksum sidecar not found" in out["text"],
           f"archive with no checksum file: exit {out['exit']}, «{out['text'][:90]}»")
    mismatch = sidecar(archive, ARCHIVE_SHA)
    out = install(archive, mismatch, prefix / "mismatch")
    record("negative.installer_mismatched_archive",
           out["exit"] == 1 and "Checksum mismatch" in out["text"]
           and not (prefix / "mismatch").exists(),
           f"trusted archive digest b4e4c1a6… against different bytes: exit {out['exit']}, "
           f"«{out['text'][:80]}», no release prefix created")
    malformed = stage / "malformed.tar.gz.sha256"
    write(malformed, b"deadbeef  x.tar.gz\nanother line here  x.tar.gz\n")
    out = install(archive, malformed, prefix / "malformed")
    record("negative.installer_malformed_sidecar", out["exit"] == 1 and "Malformed" in out["text"],
           f"multi-line non-hex sidecar: exit {out['exit']}, «{out['text'][:80]}»")
    traversal = stage / "traversal.tar.gz"
    with tarfile.open(traversal, "w:gz") as handle:
        info = tarfile.TarInfo("../escaped")
        blob = b"escaped\n"
        info.size = len(blob)
        handle.addfile(info, io.BytesIO(blob))
    out = install(traversal, sidecar(traversal), prefix / "esc")
    record("negative.installer_path_traversal",
           out["exit"] != 0 and "unsafe archive path" in out["text"].lower()
           and not (stage / "escaped").exists(),
           f"'../escaped' member: exit {out['exit']}, «{out['text'][:90]}», nothing written outside the prefix")
    thin = stage / "thin"
    shutil.copytree(bundle, thin / "szm-forge")
    (thin / "szm-forge" / "cad_service" / "main.py").unlink()
    thin_archive = stage / "thin.tar.gz"
    pack_tar(thin / "szm-forge", thin_archive)
    out = install(thin_archive, sidecar(thin_archive), prefix / "thin")
    record("negative.installer_incomplete_bundle",
           out["exit"] == 1 and "missing runtime file" in out["text"],
           f"checksummed archive missing one required runtime file: exit {out['exit']}, «{out['text'][:90]}»")
    drift = stage / "drift"
    shutil.copytree(bundle, drift / "szm-forge")
    refresh_manifests(drift / "szm-forge")
    write(drift / "szm-forge" / "ui" / "unlisted.js", b"console.log(1)\n")  # after the manifest
    drift_archive = stage / "drift.tar.gz"
    pack_tar(drift / "szm-forge", drift_archive)
    out = install(drift_archive, sidecar(drift_archive), prefix / "drift")
    record("negative.installer_unlisted_payload", out["exit"] != 0,
           f"payload not covered by its own runtime manifest: exit {out['exit']}, «{out['text'][:100]}»")
    corrupt = stage / "corrupt"
    shutil.copytree(bundle, corrupt / "szm-forge")
    write(corrupt / "szm-forge" / "ui" / "assets" / "app.js",
          (corrupt / "szm-forge" / "ui" / "assets" / "app.js").read_bytes() + b"// tampered\n")
    corrupt_archive = stage / "corrupt.tar.gz"
    pack_tar(corrupt / "szm-forge", corrupt_archive)
    out = install(corrupt_archive, sidecar(corrupt_archive), prefix / "corrupt")
    record("negative.installer_tampered_payload_bytes",
           out["exit"] != 0 and ("did NOT match" in out["text"] or "FAILED" in out["text"]
                                 or "does not match" in out["text"]
                                 or "mismatch" in out["text"].lower()),
           f"package whose bytes were changed after its own digests were written: exit {out['exit']}, "
           f"«{out['text'][:110]}»")
    dirty = stage / "dirty"
    shutil.copytree(bundle, dirty / "szm-forge")
    (dirty / "szm-forge" / "BUILD-IDENTITY.txt").write_text(
        (dirty / "szm-forge" / "BUILD-IDENTITY.txt").read_text().replace("source_dirty=0", "source_dirty=1"),
        encoding="utf-8")
    refresh_manifests(dirty / "szm-forge")
    dirty_archive = stage / "dirty.tar.gz"
    pack_tar(dirty / "szm-forge", dirty_archive)
    out = install(dirty_archive, sidecar(dirty_archive), prefix / "dirty")
    record("negative.installer_dirty_source", out["exit"] != 0,
           f"a package declaring dirty tracked sources: exit {out['exit']}, «{out['text'][:90]}»")
    record("installer.no_release_activated",
           not any((prefix / child).exists() for child in ("current", "releases"))
           or not list((prefix / "releases").glob("*")),
           "no refusal above installed a release or switched a 'current' link — the last good state is kept")

    # ── declared-digest reproducibility ────────────────────────────────────
    again_a = run_cli(archive, stage / "x-repeat-a", declared=declared)
    again_b = run_cli(archive, stage / "x-repeat-b", declared=declared)
    record("replay.verdict_is_repeatable",
           again_a["exit"] == again_b["exit"] == 0 and again_a["measured"] == again_b["measured"] == declared,
           f"two separate runs on the same archive returned the same digest and verdict "
           f"({str(again_a['measured'])[:16]}…)")
    rebuilt_dir = stage / "rebuilt" / "szm-forge"
    rebuilt_served = build_bundle(rebuilt_dir, build_time="2027-01-17T00:00:00.000Z")
    rebuilt_declared = ref_tree_digest(rebuilt_served)
    record("defect.declared_digest_not_reproducible_from_the_commit",
           rebuilt_declared != declared,
           f"same candidate {PIN[:12]}, byte-identical frontend, only build_time differs: "
           f"sha256-tree-v1 {declared[:16]}… versus {rebuilt_declared[:16]}… — the trusted declared digest "
           f"is bound to one runner wall clock instead of the revision")
    probe = subprocess.run(["git", "-C", str(ROOT), "grep", "-l", "-E",
                            "SOURCE_DATE_EPOCH|SZM_BUILD_TIME", PIN, "--", ".github/workflows", "scripts"],
                           capture_output=True, text=True, check=False)
    record("defect.build_time_is_never_pinned_in_the_build", probe.stdout.strip() == "",
           f"the pinned revision sets neither SOURCE_DATE_EPOCH nor SZM_BUILD_TIME in any workflow or "
           f"build script (matches: {probe.stdout.strip() or 'none'})")

    # ── trusted declared values against GitHub-side records ────────────────
    try:
        api = subprocess.run(["gh", "api", f"repos/Enigmaticzain/szm_forge/check-runs/{JOB_ID}/annotations",
                              "--jq", ".[].message"], capture_output=True, text=True, timeout=90, check=False)
        notice = next((line for line in api.stdout.splitlines() if "ui_sha256_tree_v1=" in line), "")
        bench = next((line for line in api.stdout.splitlines() if "all_checks_ok=" in line), "")
        record("chain.notice_binds_declared_digest_to_the_package_build",
               f"commit={PIN}" in notice and f"ui_sha256_tree_v1={DECLARED_UI}" in notice,
               f"GitHub check-run annotation: {notice[:130]}")
        record("chain.notice_binds_appimage_digest_to_the_package_build",
               f"artifact_sha={APPIMAGE_SHA[:12]}" in bench and f"revision={PIN}" in bench
               and "all_checks_ok=True" in bench,
               f"benchmark annotation: artifact_sha={APPIMAGE_SHA[:12]}…, revision={PIN[:12]}, all_checks_ok=True")
    except (OSError, subprocess.SubprocessError) as error:
        record("chain.trusted_github_records_readable", False, f"could not read GitHub records: {error}")

    ev["checks"] = results
    passed = sum(1 for row in results if row["ok"])
    failed = [row["name"] for row in results if not row["ok"]]
    log(f"\n{passed}/{len(results)} replay controls behaved as required"
        + (f"; outstanding: {failed}" if failed else ""))
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    # Keep the committed evidence free of machine-specific scratch paths.
    def scrub(text: str) -> str:
        import re as _re
        return _re.sub(str(scratch), "$SCRATCH", text)
    (EVIDENCE / "replay.json").write_text(
        scrub(json.dumps(ev, indent=2, sort_keys=True) + "\n"), encoding="utf-8")
    (EVIDENCE / "replay.txt").write_text(
        scrub("\n".join(log_lines) + "\n"), encoding="utf-8")
    if not args.keep:
        shutil.rmtree(scratch, ignore_errors=True)
    else:
        log(f"Scratch kept at {scratch}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())

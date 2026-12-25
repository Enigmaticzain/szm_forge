"""Reserved tests for scripts/verify_workshop_identity.py (job 10.023).

Run from the product root:

    python3 -B -m pytest -q scripts/test_workshop_identity.py

The suite builds synthetic packages in temp directories from
tests/fixtures/workshop_identity, exercises every required control
(stale UI under the correct file name, one changed byte, mismatched
candidate SHA), and asserts the read-only contract: package bytes are
never modified, nothing is written outside --extract-dir, and the CLI
runs with the checkout unavailable (cwd outside the repository, no GIT_*
environment).

The declared digest helper below is an independent reimplementation of
sha256-tree-v1 so a shared bug in the CLI cannot pass silently.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from typing import Optional

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "workshop_identity"
CLI = SCRIPTS_DIR / "verify_workshop_identity.py"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import verify_workshop_identity as vwi  # noqa: E402

CANDIDATE_SHA = "1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5"
OTHER_SHA = "0" * 39 + "1"
DEFAULT_BUILD_ID = f"50130655084.1.{CANDIDATE_SHA}"
NEW_UI_PATH = "/ci/build/szm_forge/new ui"
WEBUI_PATH = "/ci/build/szm_forge/webui"


def ref_tree_digest(root: Path) -> str:
    """Independent sha256-tree-v1 (kept separate from the CLI on purpose)."""
    digest = hashlib.sha256()
    paths = [p for p in root.rglob("*") if p.is_file()]
    paths.sort(key=lambda p: p.relative_to(root).as_posix())
    for path in paths:
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).hexdigest().encode())
        digest.update(b"\0")
    return digest.hexdigest()


def render_executable(
    frontend_path: str = NEW_UI_PATH,
    build_id: Optional[str] = DEFAULT_BUILD_ID,
    extra_frontend_path: Optional[str] = None,
) -> bytes:
    text = (FIXTURES / "executable" / "SZM_Forge.template").read_text(
        encoding="utf-8"
    )
    if build_id is None:
        text = "\n".join(
            line for line in text.splitlines() if "SZM_BUILD_ID=" not in line
        ) + "\n"
    else:
        text = text.replace("@BUILD_ID@", build_id)
    text = text.replace("@UI_PATH@", frontend_path)
    if extra_frontend_path:
        text += f"\x00{extra_frontend_path}\x00"
    return text.replace("@@NUL@@", "\x00").encode("utf-8")


def stage_bundle(
    stage: Path,
    *,
    ui: str = "fresh",
    declared_from: str = "fresh",
    frontend_path: str = NEW_UI_PATH,
    build_id: Optional[str] = DEFAULT_BUILD_ID,
    extra_frontend_path: Optional[str] = None,
) -> tuple[Path, str]:
    """Mirror package_bundle.sh layout. Returns (bundle_root, declared_digest)."""
    bundle = stage / "szm-forge"
    exe = bundle / "SZM_Forge"
    exe.parent.mkdir(parents=True, exist_ok=True)
    exe.write_bytes(
        render_executable(frontend_path, build_id, extra_frontend_path)
    )
    shutil.copytree(FIXTURES / "ui" / ui / "dist", bundle / "new ui" / "dist")
    shutil.copytree(
        FIXTURES / "ui" / "webui" / "dist", bundle / "webui" / "dist"
    )
    declared_root = stage / "_declared_source" / "dist"
    shutil.copytree(FIXTURES / "ui" / declared_from / "dist", declared_root)
    return bundle, ref_tree_digest(declared_root)


def write_manifest(
    bundle: Path,
    *,
    candidate_sha: str = CANDIDATE_SHA,
    build_id: str = DEFAULT_BUILD_ID,
    served_path: str = "new ui/dist",
    digest: str,
) -> Path:
    path = bundle / "identity" / "manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "schema": vwi.MANIFEST_SCHEMA,
                "candidate_sha": candidate_sha,
                "build_id": build_id,
                "served_ui": {
                    "path": served_path,
                    "algorithm": "sha256-tree-v1",
                    "digest": digest,
                },
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def pack_tar(bundle: Path, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(dest, "w:gz") as archive:
        archive.add(bundle, arcname=bundle.name)
    return dest


def pack_zip(bundle: Path, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(bundle.rglob("*")):
            archive.write(path, path.relative_to(bundle.parent).as_posix())
    return dest


def cli_args(
    package: Path,
    extract_dir: Path,
    declared: str,
    *,
    sha: str = CANDIDATE_SHA,
    build_id: Optional[str] = None,
) -> list[str]:
    args = [
        "--candidate-sha", sha,
        "--package", str(package),
        "--declared-ui-digest", declared,
        "--extract-dir", str(extract_dir),
    ]
    if build_id is not None:
        args += ["--build-id", build_id]
    return args


def run_cli(*args: str, cwd: Optional[str] = None) -> subprocess.CompletedProcess:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_")
    }
    return subprocess.run(
        [sys.executable, "-B", str(CLI), "--json", *args],
        capture_output=True,
        text=True,
        cwd=cwd or tempfile.gettempdir(),
        env=env,
        check=False,
    )


def failed_comparisons(report: dict) -> list[str]:
    return [c["name"] for c in report["comparisons"] if not c["ok"]]


class WorkshopIdentityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="szm-10.023-.")
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    # ── positive paths ──────────────────────────────────────────────────────

    def test_installed_layout_reads_actual_tree_and_rejects_stale_payload(self) -> None:
        from write_workshop_identity import write_identity

        for name, exe_rel, base_rel in (("tar", "SZM_Forge", "."),
                                        ("appdir", "usr/bin/SZM_Forge", "usr/share/szm_forge")):
            root = self.tmp / name
            stage = root / "szm-forge"
            executable = stage / exe_rel
            executable.parent.mkdir(parents=True)
            executable.write_bytes(b"SZM_UI_LAYOUT=installed-v1\x00SZM_BUILD_ID=" + CANDIDATE_SHA.encode() + b"\x00")
            build = root / "build"
            shutil.copytree(FIXTURES / "ui" / "fresh" / "dist", build)
            info = dict(git_sha=CANDIDATE_SHA, dirty=False,
                        index_html_sha256=hashlib.sha256((build / "index.html").read_bytes()).hexdigest())
            (build / "build-info.json").write_text(json.dumps(info))
            base = stage / base_rel
            shutil.copytree(build, base / "ui")
            shutil.copytree(FIXTURES / "ui" / "webui" / "dist", stage / "webui" / "dist")
            declared = write_identity(build, base, CANDIDATE_SHA)
            self.assertEqual(declared, ref_tree_digest(build))
            for stale in (False, True):
                if stale:
                    (base / "ui" / "assets" / "app.js").write_text("stale")
                    with self.assertRaises(ValueError):
                        write_identity(build, base, CANDIDATE_SHA)
                pkg = pack_tar(stage, root / f"bundle-{stale}.tar.gz")
                args = cli_args(pkg, root / f"extract-{stale}", declared)
                proc = run_cli(*args, cwd=str(self.tmp))
                self.assertEqual(proc.returncode, 1 if stale else 0, proc.stdout + proc.stderr)
                self.assertEqual(json.loads(proc.stdout)["served_ui"]["path"], "ui")

    def test_verified_bundle_from_outside_checkout(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared)
        package = pack_tar(bundle, self.tmp / "work" / "pkg.tar.gz")
        extract = self.tmp / "work" / "extract"
        # cwd is outside the repository: the checkout is unavailable
        proc = run_cli(*cli_args(package, extract, declared), cwd=str(self.tmp))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["verdict"], "verified")
        self.assertEqual(report["exit_code"], 0)
        self.assertEqual(report["executable"]["frontend"], "new ui")
        self.assertEqual(report["served_ui"]["path"], "new ui/dist")
        self.assertEqual(report["served_ui"]["package_path"],
                         "szm-forge/new ui/dist")
        self.assertEqual(report["served_ui"]["layout"], "bundle")
        self.assertEqual(
            report["served_ui"]["measured_digest"], declared,
            "measured served bytes must equal the declared digest",
        )
        self.assertEqual(
            report["served_ui"]["measured_digest"],
            ref_tree_digest(bundle / "new ui" / "dist"),
        )
        self.assertTrue(all(c["ok"] for c in report["comparisons"]))
        self.assertEqual(report["fallbacks"], [])
        self.assertEqual(report["comparisons"][0]["name"],
                         "candidate_sha_matches_manifest")

    def test_webui_is_the_served_frontend_when_wired(self) -> None:
        bundle, _ = stage_bundle(
            self.tmp / "stage", frontend_path=WEBUI_PATH
        )
        declared = ref_tree_digest(bundle / "webui" / "dist")
        write_manifest(bundle, served_path="webui/dist", digest=declared)
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = run_cli(
            *cli_args(package, self.tmp / "extract", declared)
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["executable"]["frontend"], "webui")
        self.assertEqual(report["served_ui"]["path"], "webui/dist")
        self.assertEqual(report["verdict"], "verified")

    def test_zip_package_is_supported(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared)
        package = pack_zip(bundle, self.tmp / "pkg.zip")
        proc = run_cli(*cli_args(package, self.tmp / "extract", declared))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["package"]["format"], "zip")
        self.assertEqual(report["verdict"], "verified")

    # ── required negative controls (the three prove cases) ──────────────────

    def test_stale_ui_under_correct_filename_fails(self) -> None:
        # Packaged bytes are the stale build; manifest and declaration say fresh.
        bundle, declared = stage_bundle(
            self.tmp / "stage", ui="stale", declared_from="fresh"
        )
        write_manifest(bundle, digest=declared)
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = run_cli(*cli_args(package, self.tmp / "extract", declared))
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["verdict"], "mismatch")
        self.assertEqual(
            failed_comparisons(report),
            ["served_digest_matches_manifest",
             "served_digest_matches_declared"],
        )
        # The file names are identical; only the bytes differ.
        self.assertEqual(
            report["served_ui"]["package_path"], "szm-forge/new ui/dist"
        )
        self.assertNotEqual(
            report["served_ui"]["measured_digest"], declared
        )

    def test_one_changed_byte_fails(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared)
        target = bundle / "new ui" / "dist" / "assets" / "app.js"
        original = target.read_bytes()
        mutated = bytearray(original)
        mutated[0] ^= 0x20  # flip one bit of one byte, same file name
        target.write_bytes(bytes(mutated))
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = run_cli(*cli_args(package, self.tmp / "extract", declared))
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["verdict"], "mismatch")
        self.assertIn(
            "served_digest_matches_manifest", failed_comparisons(report)
        )
        self.assertEqual(
            report["served_ui"]["file_count"], 2,
            "same file set, different bytes",
        )

    def test_mismatched_candidate_sha_fails(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared)
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = run_cli(
            *cli_args(package, self.tmp / "extract", declared, sha=OTHER_SHA)
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["verdict"], "mismatch")
        self.assertEqual(
            failed_comparisons(report), ["candidate_sha_matches_manifest"]
        )

    # ── build id and declared-digest comparisons ────────────────────────────

    def test_missing_manifest_is_incomplete(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = run_cli(*cli_args(package, self.tmp / "extract", declared))
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["verdict"], "incomplete")
        self.assertTrue(
            any("manifest" in note for note in report["incomplete"]),
            report["incomplete"],
        )
        # Partial measurements stay visible in the verdict.
        self.assertEqual(report["executable"]["frontend"], "new ui")
        self.assertEqual(
            report["served_ui"]["measured_digest"], declared
        )
        self.assertIsNone(report["manifest"])

    def test_missing_embedded_build_id_is_incomplete(self) -> None:
        bundle, declared = stage_bundle(
            self.tmp / "stage", build_id=None
        )
        write_manifest(bundle, digest=declared)
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = run_cli(*cli_args(package, self.tmp / "extract", declared))
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["verdict"], "incomplete")
        self.assertTrue(
            any("SZM_BUILD_ID" in note for note in report["incomplete"]),
            report["incomplete"],
        )

    def test_build_id_manifest_mismatch_fails(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared, build_id="other-build-id")
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = run_cli(*cli_args(package, self.tmp / "extract", declared))
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(
            failed_comparisons(report), ["build_id_matches_manifest"]
        )

    def test_expected_build_id_argument_is_compared(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared)
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = run_cli(
            *cli_args(
                package, self.tmp / "extract", declared,
                build_id="not-the-recorded-id",
            )
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(
            failed_comparisons(report), ["build_id_matches_expected"]
        )

    def test_declared_digest_mismatch_fails(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared)
        stale_declared = ref_tree_digest(
            FIXTURES / "ui" / "stale" / "dist"
        )
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = run_cli(
            *cli_args(package, self.tmp / "extract", stale_declared)
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(
            failed_comparisons(report),
            ["served_digest_matches_declared", "manifest_digest_matches_declared"],
        )

    # ── input and archive safety ────────────────────────────────────────────

    def test_invalid_candidate_sha_is_rejected(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared)
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = run_cli(
            *cli_args(package, self.tmp / "extract", declared, sha="not-a-sha")
        )
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["verdict"], "invalid_input")

    def test_invalid_declared_digest_is_rejected(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared)
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = run_cli(
            *cli_args(package, self.tmp / "extract", declared[:63])
        )
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["verdict"], "invalid_input")

    def test_nonempty_extract_dir_is_rejected(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared)
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        extract = self.tmp / "extract"
        extract.mkdir()
        (extract / "leftover.txt").write_text("previous work", encoding="utf-8")
        proc = run_cli(*cli_args(package, extract, declared))
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["verdict"], "invalid_input")
        self.assertEqual(
            (extract / "leftover.txt").read_text(encoding="utf-8"),
            "previous work",
            "refused input must not corrupt prior work",
        )

    def test_tar_path_traversal_is_rejected(self) -> None:
        evil = self.tmp / "evil.tar.gz"
        with tarfile.open(evil, "w:gz") as archive:
            info = tarfile.TarInfo("../escape.txt")
            payload = b"escaped"
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))
        proc = run_cli(
            *cli_args(evil, self.tmp / "extract", "0" * 64)
        )
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["verdict"], "invalid_input")
        self.assertFalse((self.tmp / "escape.txt").exists())

    def test_unsupported_format_reports_the_fallback(self) -> None:
        package = self.tmp / "not-a-package.bin"
        package.write_bytes(b"\x00\x01\x02\x03NOTAPACKAGE" * 16)
        proc = run_cli(*cli_args(package, self.tmp / "extract", "0" * 64))
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["verdict"], "incomplete")
        self.assertEqual(report["package"]["format"], "unsupported")
        self.assertTrue(report["package"]["sha256"], "package digest recorded")
        self.assertTrue(
            any("fallback" in entry for entry in report["fallbacks"]),
            report["fallbacks"],
        )

    @unittest.skipIf(
        shutil.which("unsquashfs") is not None,
        "unsquashfs present: live AppImage extraction belongs to the "
        "integration replay, this host exercises the unavailable-tool path",
    )
    def test_appimage_without_unsquashfs_is_incomplete(self) -> None:
        image = self.tmp / "SZM_Forge-x86_64.AppImage"
        header = b"\x7fELF\x02\x01\x01" + b"\x00" * 4089
        image.write_bytes(header + b"hsqs" + b"\x00" * 512)
        proc = run_cli(*cli_args(image, self.tmp / "extract", "0" * 64))
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["package"]["format"], "appimage")
        self.assertTrue(
            any("unsquashfs" in entry for entry in report["fallbacks"]),
            report["fallbacks"],
        )
        self.assertTrue(report["package"]["sha256"])

    # ── ambiguity, read-only contract, repeatability ────────────────────────

    def test_two_embedded_frontends_are_incomplete(self) -> None:
        bundle, declared = stage_bundle(
            self.tmp / "stage", extra_frontend_path=WEBUI_PATH
        )
        write_manifest(bundle, digest=declared)
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = run_cli(*cli_args(package, self.tmp / "extract", declared))
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["verdict"], "incomplete")
        self.assertTrue(
            any("more than one frontend" in note
                for note in report["incomplete"]),
            report["incomplete"],
        )

    def test_two_manifests_are_incomplete(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared)
        second = bundle / "webui" / "identity" / "manifest.json"
        second.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(bundle / "identity" / "manifest.json", second)
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = run_cli(*cli_args(package, self.tmp / "extract", declared))
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertTrue(
            any("ambiguous identity manifests" in note
                for note in report["incomplete"]),
            report["incomplete"],
        )

    def test_package_bytes_are_never_modified(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared)
        package = pack_tar(bundle, self.tmp / "work" / "pkg.tar.gz")
        before = hashlib.sha256(package.read_bytes()).hexdigest()
        work = self.tmp / "work"
        listing_before = set(os.listdir(work))
        proc = run_cli(
            *cli_args(package, work / "extract", declared),
            cwd=str(self.tmp),
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        after = hashlib.sha256(package.read_bytes()).hexdigest()
        self.assertEqual(before, after, "package must stay read-only")
        listing_after = set(os.listdir(work))
        self.assertEqual(
            listing_after - listing_before,
            {"extract"},
            "only the extraction directory may be created",
        )

    def test_second_process_repeats_the_same_verdict(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared)
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        first = run_cli(*cli_args(package, self.tmp / "extract1", declared))
        second = run_cli(*cli_args(package, self.tmp / "extract2", declared))
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        report_a = json.loads(first.stdout)
        report_b = json.loads(second.stdout)
        for key in ("verdict", "candidate_sha", "comparisons",
                    "served_ui", "executable", "manifest"):
            self.assertEqual(report_a[key], report_b[key], key)
        self.assertNotEqual(
            report_a["extract_dir"], report_b["extract_dir"]
        )

    def test_print_declared_digest_matches_independent_helper(self) -> None:
        dist = FIXTURES / "ui" / "fresh" / "dist"
        proc = subprocess.run(
            [sys.executable, "-B", str(CLI),
             "--print-declared-digest", str(dist)],
            capture_output=True, text=True, cwd=tempfile.gettempdir(),
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), ref_tree_digest(dist))
        self.assertIn("sha256-tree-v1", proc.stderr)

    def test_missing_contract_arguments_exits_two(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-B", str(CLI)],
            capture_output=True, text=True, cwd=tempfile.gettempdir(),
            check=False,
        )
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("four contract arguments", proc.stderr)

    def test_full_build_pins_reproducible_build_time(self) -> None:
        # 11B D4 / 11.022: the package build must pin SOURCE_DATE_EPOCH from
        # the commit so the declared UI digest is reproducible from the
        # revision instead of the runner wall clock.
        workflow = (REPO_ROOT / ".github/workflows/full-build-release.yml").read_text(encoding="utf-8")
        self.assertIn('echo "SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)"', workflow)
        self.assertLess(
            workflow.index("SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)"),
            workflow.index("Build and test new ui (Workshop 3D)"),
        )

    def test_human_output_without_json_flag(self) -> None:
        bundle, declared = stage_bundle(self.tmp / "stage")
        write_manifest(bundle, digest=declared)
        package = pack_tar(bundle, self.tmp / "pkg.tar.gz")
        proc = subprocess.run(
            [sys.executable, "-B", str(CLI),
             *cli_args(package, self.tmp / "extract", declared)],
            capture_output=True, text=True,
            cwd=tempfile.gettempdir(), check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("VERDICT: verified (exit 0)", proc.stdout)
        self.assertIn("served_ui:", proc.stdout)
        self.assertNotIn("{", proc.stdout.splitlines()[0])


if __name__ == "__main__":
    unittest.main()

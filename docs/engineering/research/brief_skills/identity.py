"""Owned, minimal Linux build. Never execute the target or inspect user files."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from scripts import test_workshop_identity as fixture

READER = Path(__file__).resolve().parents[4] / ".agents/skills/szm-feature-reconstruction/scripts/inventory.py"


def inventory(path, expected):
    process = subprocess.run(
        [sys.executable, "-IB", str(READER), "--owned", str(path), "--expect", expected],
        capture_output=True, text=True, timeout=18,
    )
    return process.returncode, json.loads(process.stdout)


def exercise():
    if not sys.platform.startswith("linux") or not shutil.which("cc") or not shutil.which("node"):
        raise RuntimeError("Partial. Need Linux, cc and trusted Node for inventory. Run the delivery fixture only.")
    with TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        bundle, declared = fixture.stage_bundle(work)
        fixture.write_manifest(bundle, digest=declared)
        # Two public manifest markers in an otherwise inert owned binary.
        source = f'''const char build[] = "SZM_BUILD_ID={fixture.DEFAULT_BUILD_ID}";
const char ui[] = "{fixture.NEW_UI_PATH}";
int main(void) {{return 0;}}
'''
        built = work / "fixture"
        subprocess.run(["cc", "-x", "c", "-", "-o", str(built)], input=source,
                       cwd=work, text=True, check=True, timeout=15)
        manifest = sha256(built.read_bytes()).hexdigest()
        target = bundle / "SZM_Forge"
        shutil.copyfile(built, target)
        code, record = inventory(target, manifest)
        if (code, record.get("status"), record.get("format"), record.get("comparison")) != (
                0, "observed", "elf", "match"):
            raise RuntimeError("Hold build. Static inventory failed.")
        code, bad = inventory(target, "0" * 64)
        if code != 1 or bad.get("comparison") != "mismatch":
            raise RuntimeError("Missed wrong digest")
        print(record["tool"], record["version"], record["format"], manifest, "match, wrong SHA refused")

        package = fixture.pack_tar(bundle, work / "sample.tar.gz")
        baseline = (fixture.CANDIDATE_SHA, fixture.DEFAULT_BUILD_ID, declared)
        # Public verifier inputs only. Predict equality independently from build
        # inputs, without using the verifier's parser, report or comparison code.
        for i, request in enumerate((baseline, (fixture.OTHER_SHA, *baseline[1:]),
                                     (baseline[0], "other", declared), (*baseline[:2], "0" * 64))):
            sha, build, digest = request
            args = fixture.cli_args(package, work / str(i), digest, sha=sha, build_id=build)
            process = fixture.run_cli(*args, cwd=tmp)
            result = json.loads(process.stdout)
            expected = int(request != baseline)
            if (process.returncode != expected or result["executable"]["build_id"] != baseline[1]
                    or result["served_ui"]["measured_digest"] != declared):
                raise AssertionError("Independent prediction or measured identity disagreed")
            print(("control", "candidate", "build", "UI digest")[i], expected,
                  process.returncode, fixture.failed_comparisons(result))

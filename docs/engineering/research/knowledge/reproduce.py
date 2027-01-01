"""Replay reviewed v4 product inputs from local Git without altering a checkout."""
import argparse
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

from .. import evidence, register as reg

RUNNER = """
import sys
sys.path.insert(0, '.')
from docs.engineering.research import register as r, evidence as ev
from docs.engineering.research.trials.revalidate import replay
saved = ev.select()
r.check(saved['product'] == sys.argv[1], 'wrong baseline')
actual = replay(ev.definitions())
r.check(not actual['carried'] and actual['inputs'] == saved['inputs'], 'fresh replay')
def stable(value):
    # The machine lab and the other suites name the traced allocation field differently.
    return {k: v for k, v in value.items() if k not in ('duration_ns', 'python_peak_bytes', 'peak_bytes')}
for k, row in actual['results'].items():
    if row['status'] != 'pass':
        raise ValueError((k,row))
    r.check(row['status']=='pass' and stable(row)==stable(saved['results'][k]), k + ' outcome changed')
print(saved['product'], len(actual['results']), 'matched', flush=True)
"""


def unpack(base, root, paths):
    raw = subprocess.check_output(["git", "archive", "--format=tar", base, "--", *sorted(paths)],
                                  cwd=reg.ROOT)
    with tarfile.open(fileobj=BytesIO(raw)) as archive:
        reg.check(all(entry.isfile() or entry.isdir() for entry in archive), "archive file type")
        archive.extractall(root, filter="data")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewed-product", required=True,
                        help="Full pin of the ONE product tree independently inspected before execution")
    pin = parser.parse_args().reviewed_product
    reg.check(reg.SHA.fullmatch(pin), "supply one full reviewed revision")
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    from ..trials.environment import snapshot
    reg.check(snapshot() == reg.read("trials/environment.json"), "reviewed environment")
    base = reg.catalog.git("rev-parse", "HEAD").strip()
    reg.check(not reg.catalog.git("status", "--porcelain", "--", reg.PREFIX), "commit research first")
    receipt = evidence.approved(pin)
    reg.check(receipt["product"] == pin and reg.SHA.fullmatch(pin), "unreviewed product")
    # Check each recorded product blob before importing anything from the tree.
    for path, digest in receipt["hashes"].items():
        if not path.startswith(reg.PREFIX + "/"):
            raw = reg.catalog.git_bytes("cat-file", "blob", pin + ":" + path)
            reg.check(sha256(raw).hexdigest() == digest, "product drift " + path)
    roots = {"cad_service", "cad_kernel", "ai_service", "tests/fixtures"}
    rest = {name for name in receipt["hashes"] if not name.startswith(reg.PREFIX + "/")
            and not any(name.startswith(root + "/") for root in roots)}
    with TemporaryDirectory() as folder:
        root = Path(folder)
        unpack(pin, root, roots | rest)
        unpack(base, root, {reg.PREFIX})
        env = dict(os.environ, SZM_CAD_DOCUMENT_DIR=str(root / "scratch-documents"),
                   OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
        subprocess.run([sys.executable, "-IB", "-c", RUNNER, pin], cwd=root,
                       env=env, check=True, timeout=180)


if __name__ == "__main__":
    main()

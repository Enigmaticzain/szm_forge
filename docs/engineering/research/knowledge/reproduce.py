"""Replay reviewed product inputs from local Git without altering a checkout."""
import argparse
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from .. import evidence, history, register as reg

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
    # git archive may prefetch unrelated blobs in partial clones. Limit reads
    # to ordinary files inside the reviewed product and research scopes.
    root = root.resolve(strict=True)
    entries = history.git("ls-tree", "-rz", base, "--", *sorted(paths))
    files = []
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        meta, name = entry.decode().split("\t", 1)
        mode, kind, blob = meta.split()
        dest = (root / name).resolve()
        reg.check(mode in ("100644", "100755") and kind == "blob"
                  and dest.is_relative_to(root), "unsafe path " + name)
        files.append((blob, dest))
    batch = "".join(blob + "\n" for blob, _ in files).encode()
    stream = BytesIO(history.git("cat-file", "--batch", data=batch))
    for blob, dest in files:
        header = stream.readline().decode().split()
        reg.check(header[:2] == [blob, "blob"], f"missing {base}:{dest.relative_to(root)}. "
                  "Fetch the reviewed product in a full clone before isolated replay.")
        data = stream.read(int(header[2]))
        reg.check(stream.read(1) == b"\n", "truncated object " + blob)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as output:
            output.write(data)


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
        if path.startswith(reg.PREFIX + "/"):
            reg.check(reg.fingerprint(reg.ROOT / path) == digest,
                      f"Runner mismatch for {pin} at {path}. Review the matching research revision "
                      "listed in trials/products/README.md before attempting isolated replay.")
        else:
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

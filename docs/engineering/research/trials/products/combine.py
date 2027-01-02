"""Reconstruct one reviewed comparison tree in Git. Never switch, commit or update a branch."""

from hashlib import sha256
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

MAIN = "ff73ca64526cb29b796ae9584efe8f7393f80638"
ARCH = "0b025df5bba1f5231579585f610ba5debab4b39b"
CORE = "a32664bf323eac3d0cce969742111b00a366c751"
TREE = "691965f599d3b6839b78db01a04bebcb4a583ca1"
PATH = "cad_service/main.py"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def resolve(raw):
    # The line ranges are meaningful only for this exact conflict. Refuse any other input.
    require(
        sha256(raw).hexdigest()
        == "aa360859a008b58237b96a14c2bbee2309ca87e2d167acee6e5c7c430d59d9b4",
        "conflict drift",
    )
    lines = raw.decode().splitlines(keepends=True)

    def part(first, last):
        return "".join(lines[first - 1 : last])

    # Keep main's plate imports, mate reports and classified occurrences. Preserve the
    # repair's validators, revision checks and incomplete classification status.
    contact = (
        part(3024, 3029)
        .replace("result", "report")
        .replace("**report,", '**report, "mate_references": mate_references,')
    )
    content = "".join(
        (
            part(1, 64),
            part(66, 66),
            part(68, 69),
            part(72, 2905),
            part(2917, 2919),
            part(2907, 2915),
            part(2921, 2923),
            part(2927, 2991),
            part(2993, 3008),
            part(3012, 3018),
            contact,
            part(3021, 3022),
            part(3033, len(lines)),
        )
    ).encode()
    require(
        sha256(content).hexdigest()
        == "46d6d084ff67d270f46e370d3313c78096a288f17e872afc3b6c94ccaf38b942",
        "resolution drift",
    )
    return content


def build():
    def git(*args, **kwargs):
        return subprocess.check_output(["git", *args], **kwargs).strip().decode()

    for pin in (MAIN, CORE):
        require(git("rev-parse", pin[:9]) == pin, "ambiguous revision")
    require(git("merge-base", ARCH, CORE) == ARCH, "architecture missing")
    proc = subprocess.run(
        ["git", "merge-tree", "--write-tree", MAIN[:9], CORE[:9]], stdout=subprocess.PIPE
    )
    require(proc.returncode == 1, "expected reviewed conflict")
    conflicted = proc.stdout.splitlines()[0].decode()
    raw = subprocess.check_output(["git", "show", conflicted + ":" + PATH])
    blob = git("hash-object", "-w", "--stdin", input=resolve(raw))
    with TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "scratch.index"))
        git("read-tree", conflicted, env=env)
        git("update-index", "--cacheinfo", "100644," + blob + "," + PATH, env=env)
        tree = git("write-tree", env=env)
    require(tree == TREE, "combined tree drift")
    return tree


if __name__ == "__main__":
    print(build())

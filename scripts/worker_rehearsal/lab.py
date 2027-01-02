"""Private Git objects, fixed time and an empty credential environment."""
import json
import os
from pathlib import Path
import subprocess
import sys

from scripts import annual, annual_runtime as runtime, returns

ROOT = Path(__file__).resolve().parents[2]


def environment(home, seconds=0):
    env = dict(PATH=os.environ["PATH"], HOME=str(home), LC_ALL="C.UTF-8",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ALLOW_PROTOCOL="none", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
               GIT_TERMINAL_PROMPT="0", SZM_OWNERSHIP_BACKEND="file",
               SZM_OWNERSHIP_FILE=str(home / "synthetic-ledger.json"))
    for role in ("AUTHOR", "COMMITTER"):
        env.update({f"GIT_{role}_NAME": "Synthetic rehearsal",
                    f"GIT_{role}_EMAIL": "offline@example.invalid",
                    f"GIT_{role}_DATE": f"@{1700000000 + seconds} +0000"})
    return env


def command(root, *args, data=None, seconds=0, timeout=120):
    proc = subprocess.run(args, cwd=root, env=environment(root / ".git", seconds),
                          input=data, capture_output=True, timeout=timeout)
    if proc.returncode:
        raise ValueError(f"{Path(args[0]).name} {args[1]} failed ({proc.returncode}): "
                         + proc.stderr.decode(errors="replace")[-400:])
    return proc.stdout


def git(root, *args, **options):
    return command(root, "git", *args, **options).decode().rstrip("\n")


def planner(root, *args):
    return command(root, sys.executable, "-B", "scripts/plan.py", *args).decode()


def commit(root, name, parents=(), seconds=0):
    return git(root, "commit-tree", git(root, "write-tree"),
               *(arg for p in parents for arg in ("-p", p)), "-m", "SYNTHETIC " + name,
               seconds=seconds)


def put(root, path, value):
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(runtime.encoded(value))
    git(root, "add", "--", str(path))


def example(group, row, base, tested, blob):
    key = row["id"]
    report = returns.template(key, base, tested)
    report.update(dict.fromkeys(returns.TEXT, "Synthetic lab only, no product evidence"))
    report.update(status="ready", owner="fixture-" + key)
    role = annual.tools.role(row)
    result = dict(mode="extend" if role == "implementation" else role,
                  technology="fixture", version="fixture-1", entry="synthetic path",
                  alternative="manual comparison", before="empty fixture",
                  after="synthetic match", rejection="synthetic mismatch",
                  artifact="sample.json", blob=blob)
    for tag, expected in runtime.criteria(group, row).items():
        observation = json.dumps(result) if tag == "[reuse]" else "Synthetic observation"
        report["checks"].append(dict(command="synthetic observation only",
                                     expected=f"{tag} {expected}", observed=observation, result="pass"))
    return report


def fixture(root, group):
    """Use real object IDs. Never update a branch, add a remote or make a claim."""
    git(root, "init", "-q")
    base = commit(root, "empty")
    pulls, entries = {}, []
    for number, row in enumerate(group, 1):
        key = row["id"]
        gate = row is group[-1]
        git(root, "read-tree", base)
        parents = [base]
        if gate:
            for worker in entries:
                name = "docs/reports/" + worker["id"]
                git(root, "read-tree", "--prefix=" + name + "/", worker["head"] + ":" + name)
                parents.append(worker["head"])
            pulls[key] = [returns.PullRequest(number, None, None)]
            bundle = runtime.bundle(group, base, pulls)
            put(root, runtime.bundle_path(key), bundle)
        artifact = returns.path(key).with_name("sample.json")
        put(root, artifact, {"synthetic": key})
        tested = commit(root, "tested " + key, parents)
        report = example(group, row, base, tested, git(root, "rev-parse", f"{tested}:{artifact}"))
        put(root, returns.path(key), report)
        head = commit(root, "reported " + key, [tested])
        pulls[key] = [returns.PullRequest(number, head, None)]
        entries.append(dict(id=key, number=number, branch="fixture/" + key, head=head,
                            environment=row["environment"], scope=row["scope"], inputs=row["inputs"],
                            writers=[report["owner"]], rights=True, checks=True,
                            review=dict(task=key, head=head, reviewer="fixture-reviewer",
                                        verdict="pass", replay="synthetic replay",
                                        negative="synthetic rejection", scope="synthetic paths")))
    snapshot = dict(schema="synthetic-rehearsal-v1", base=base, bundle=bundle, entries=entries)
    (root / ".git/snapshot.json").write_bytes(runtime.encoded(snapshot))
    return snapshot

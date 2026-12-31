"""Rebuild the recorded fixture branches in a new, local-only Git repository."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
EVIDENCE = json.loads((HERE / "evidence.json").read_text())
CASES = {"motor": "283.003", "gears": "160.013", "belt": "497.002"}
GUARD = '''    if unit != "rad/s":
        raise ValueError("expected rad/s")
'''


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(folder, *args, failure=None, epoch=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               LC_ALL="C.UTF-8", PYTHONPATH="", PYTHONNOUSERSITE="1")
    if epoch is not None:
        stamp = f"{epoch} +0000"
        env.update(GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
    proc = subprocess.run(args, cwd=folder, text=True, capture_output=True, env=env)
    if failure:
        require(proc.returncode == 1 and failure in proc.stderr,
                f"Expected failure {failure!r} from {args}: {proc}")
        return failure
    require(proc.returncode == 0, f"{args}: {proc.stdout} {proc.stderr}")
    return proc.stdout.strip()


def git(folder, *args):
    return run(folder, "git", *args)


def record(folder, info, *paths, merge=None):
    """Recreate a known commit and check its identity, including tree and parents."""
    if merge:
        command = ["merge", "--no-ff", "-qm", info["title"], merge]
    else:
        git(folder, "add", "--", *paths)
        command = ["commit", "-qm", info["title"]]
    run(folder, "git", *command, epoch=info["epoch"])
    head = git(folder, "rev-parse", "HEAD")
    require(head == info["sha"], f"{info['title']} replay differs at {head}")
    require(not git(folder, "status", "--porcelain"), "Unexpected fixture files")


def baseline(folder):
    git(folder, "init", "-q", "-b", "pilot", "--object-format=sha1")
    git(folder, "config", "user.name", "Disposable pilot")
    git(folder, "config", "user.email", "fixture@example.invalid")
    checker = (ROOT / "scripts/returns.py").read_bytes()
    if sha256(checker).hexdigest() != EVIDENCE["checker_sha256"]:
        # A later Forge may ship a different checker. Require the historical bytes.
        checker = (git(ROOT, "show", EVIDENCE["source"] + ":scripts/returns.py") + "\n").encode()
    require(sha256(checker).hexdigest() == EVIDENCE["checker_sha256"], "Wrong return checker")
    (folder / "returns.py").write_bytes(checker)
    for task in CASES.values():
        brief = EVIDENCE["previews"][task]
        source = ROOT / "agent_plans/annual/library" / (task.split(".")[0] + ".md")
        current = source.read_text().split(f"## {task} · ")[1].split("\n## ")[0]
        for field in ("Prove", "Challenge"):
            line = next(row for row in brief.splitlines() if row.startswith(f"**{field}** "))
            require(line in current.splitlines(), f"{task} {field} differs from pilot")
        (folder / (task + ".md")).write_text(brief)
    record(folder, EVIDENCE["base"], "returns.py", *(task + ".md" for task in CASES.values()))


def replay_checks(folder, module, report, blocked):
    # Use trusted arguments only. Never execute a command supplied in a report.
    methods = ["proof", "challenge"]
    if module == "motor" and not blocked:
        methods += ["stall", "suite"]
    for method, row in zip(methods, report["checks"], strict=True):
        args = ["-v", module] if method == "suite" else [f"{module}.{module.title()}.test_{method}"]
        command = ["python3", "-B", "-m", "unittest", *args]
        defect = blocked and method == "challenge"
        observed = run(folder, *command, failure="ValueError not raised" if defect else None)
        require(row["command"] == " ".join(command), f"Wrong command for {method}")
        require(row["result"] == ("fail" if defect else "pass"), f"Wrong result for {method}")
        if method in ("proof", "challenge"):
            require(row["observed"] == f"exit {int(defect)}, {observed}", f"Wrong {method} observation")
        print(f"{module} {method} {row['result']}" + (" (expected)" if defect else ""))


def worker(folder, module, *, blocked=False):
    entry = EVIDENCE["interrupted"] if blocked else EVIDENCE["returns"][module]
    report = entry["report"]
    ops = "ops-pilot-" + module
    code = (HERE / (module + ".py")).read_text()
    if blocked or module != "motor":
        git(folder, "switch", "-qc", ops, "pilot")
    if blocked:
        # Undo precisely the two changes in the recorded recovery.
        code = code.split("\n    def test_stall(")[0].replace(GUARD, "")
    (folder / (module + ".py")).write_text(code)
    record(folder, entry["code"], module + ".py")
    replay_checks(folder, module, report, blocked)
    path = Path("docs/reports") / ops / "return.json"
    (folder / path).parent.mkdir(parents=True, exist_ok=True)
    (folder / path).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    record(folder, entry["checkpoint"], path)
    print(run(folder, "python3", "-B", "returns.py", "check", ops))
    if blocked:
        instructions = (HERE / "handoff.md").read_text().format(
            base=report["base"], tested=report["tested"], head=entry["checkpoint"]["sha"])
        (folder / "HANDOFF.md").write_text(instructions)
        record(folder, entry["instructions"], "HANDOFF.md")
        require(not git(folder, "remote"), "Unexpected remote")


def integrate(folder):
    start = time.monotonic()
    git(folder, "switch", "-qc", "combined", "pilot")
    for module, info in zip(CASES, EVIDENCE["merges"], strict=True):
        record(folder, info, merge="ops-pilot-" + module)
    print(run(folder, "python3", "-B", "-m", "unittest", "-v", *CASES))
    test = (HERE / "combined.py").read_bytes()
    require(sha256(test).hexdigest() == EVIDENCE["combined_test_sha256"], "Changed combined check")
    observed = run(folder, "python3", "-B", "-c", test.decode())
    require(observed == EVIDENCE["combined_result"], "Changed drive result")
    for module in CASES:
        ops = "ops-pilot-" + module
        git(folder, "merge-base", "--is-ancestor", ops, "HEAD")
        changed = git(folder, "diff", "--name-only", ops, "HEAD", "--",
                      module + ".py", "docs/reports/" + ops)
        require(not changed, f"Merge modified {ops}")
    # A worker's ready return cannot serve as evidence for the combined revision.
    run(folder, "python3", "-B", "returns.py", "check", "ops-pilot-motor",
        failure="Code or evidence changed after testing")
    require(not git(folder, "status", "--porcelain"), "Dirty combined tree")
    print(observed)
    print(f"Replayed {git(folder, 'rev-parse', 'HEAD')} in {time.monotonic()-start:.3f} s "
          "(local integration replay only). Rejected stale report.")


def interrupt(folder):
    baseline(folder)
    worker(folder, "motor", blocked=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interrupt", action="store_true", help="Leave a fresh blocked repository")
    if parser.parse_args().interrupt:
        folder = Path(tempfile.mkdtemp(prefix="pilot-transfer-"))
        interrupt(folder)
        print(folder)
        return
    for stage, (start, end) in EVIDENCE["monotonic_ns"].items():
        require((end-start) / 1e9 == EVIDENCE["seconds"][stage], f"Elapsed time differs for {stage}")
    with tempfile.TemporaryDirectory(prefix="pilot-replay-") as temp:
        folder = Path(temp)
        interrupt(folder)
        for module in CASES:
            worker(folder, module)
        integrate(folder)


if __name__ == "__main__":
    main()

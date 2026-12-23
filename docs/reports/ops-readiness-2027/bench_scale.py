#!/usr/bin/env python3
"""Measure the real dispatch code against a synthetic plan and a real Git history.

Run from the repository root:  python3 -B docs/reports/ops-readiness-2027/bench_scale.py --jobs 10400
Nothing outside a temporary directory is written and GitHub is never contacted. check_jobs() is
excluded because it pins the exact set of source outcomes; that limit is reported separately.
"""
import argparse
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd()))
from scripts import dispatch, plan, returns, set_cycle as cycle  # noqa: E402

BRIEF = """# {key} · Synthetic assignment {key}

**Origin** S{key}
**Owner** Synthetic
**Inputs** {inputs}
**Scope** `docs/reports/{key}`

## Outcome

Measure one synthetic value.

**Prove** The value matches the reference.

## Independent acceptance checks

1. The computed value equals the reference.
2. A different reviewer repeats the proof on the combined SHA from clean state.
3. A rejected input leaves the previous value unchanged.
"""


def synthetic_plan(folder, total, width=cycle.MAX_PARALLEL):
    """Groups 1-9 stay historical and tiny; group 10 onward fills whole waves."""
    keys, group, number = [], 1, 0
    while len(keys) < total:
        number += 1
        if number > (1 if group < 10 else width):
            group, number = group + 1, 1
        keys.append((group, f"{group}.{number:03d}"))
    for group, key in keys:
        before = f"{group - 1}.001" if group > 1 else "baseline"
        file = folder / "sets" / str(group) / f"{key}.md"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(BRIEF.format(key=key, inputs=before), encoding="utf-8")
    return keys


def sample(key, base, tested):
    data = returns.template(key, base, tested)
    data.update(status="ready", checks=[dict(command="synthetic", expected="ok", observed="ok", result="pass")],
                **dict.fromkeys(returns.TEXT, "synthetic record"))
    return (json.dumps(data) + "\n").encode()


class History:
    """One git fast-import process; get-mark feeds each commit SHA into the next return."""

    def __init__(self, root):
        self.root, self.mark, self.tip = root, 0, None
        subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
        self.proc = subprocess.Popen(["git", "-C", str(root), "fast-import", "--quiet"],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def commit(self, message, files):
        self.mark += 1
        out = self.proc.stdin
        note = message.encode()
        out.write(f"commit refs/heads/main\nmark :{self.mark}\ncommitter b <b@example.org> 0 +0000\n".encode())
        out.write(f"data {len(note)}\n".encode() + note + b"\n")
        for name, raw in files.items():
            out.write(f"M 100644 inline {name}\ndata {len(raw)}\n".encode() + raw + b"\n")
        out.write(f"\nget-mark :{self.mark}\n".encode())
        out.flush()
        self.tip = self.proc.stdout.readline().decode().strip()
        return self.tip

    def close(self):
        self.proc.stdin.close()
        assert self.proc.wait() == 0
        subprocess.run(["git", "-C", str(self.root), "reset", "-q", "--hard", "main"], check=True)
        subprocess.run(["git", "-C", str(self.root), "update-ref", "refs/remotes/origin/main", "main"], check=True)


def timed(label, fn, results):
    calls = {"n": 0}
    real_run = subprocess.run

    def run(*args, **kwargs):
        calls["n"] += 1
        return real_run(*args, **kwargs)

    start = time.perf_counter()
    with patch.object(subprocess, "run", run):
        value = fn()
    results[label] = {"seconds": round(time.perf_counter() - start, 3), "subprocess_runs": calls["n"]}
    return value


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--jobs", type=int, default=10400)
    cli.add_argument("--open-prs", type=int, default=cycle.MAX_PARALLEL)
    args = cli.parse_args()
    results = {"assignments": args.jobs}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "repo"
        history = History(root)
        archive = history.commit("archive", {"README.md": b"synthetic\n"})
        source = history.commit("source", {"SOURCE": b"1\n"})
        folder = root / "plan-briefs"
        keys = synthetic_plan(folder, args.jobs)
        with patch.object(plan, "PLAN", folder):
            jobs = timed("read_jobs", plan.read_jobs, results)
        with patch.object(cycle, "TERMINAL_GROUPS", ()):
            batches = timed("schedule_cold", lambda: cycle.execution_batches(jobs), results)
            timed("schedule_cached_x100", lambda: [cycle.execution_batches(jobs) for _ in range(100)], results)
            results["batches"] = len(batches)
            previous = source
            last = max(batches)
            for n in range(dispatch.FIRST_BATCH, last):
                worker = history.commit(f"workers {n}", {str(returns.path(k)): sample(k, previous, previous)
                                                          for k in batches[n]})
                history.commit(f"integrate {n}", {str(returns.path(f"{n}B.001")): sample(f"{n}B.001", previous, worker)})
                previous = worker
            history.close()
            record = {"product": plan.PRODUCT, "approval": "synthetic", "baseline": {}, "accepted": {}, "closed": {}}
            # Skip current(): no synthetic owner decisions exist for groups below the active batch.
            with patch.object(plan, "ROOT", root), patch.object(dispatch, "SOURCE", source), \
                    patch.object(dispatch, "ARCHIVE", archive), patch.object(plan, "current", return_value=(1, plan.PRODUCT)):
                products = timed("working_products_published", lambda: plan.working_products(jobs), results)
                results["integrated_batches"] = len(products) - 1
                label, todo, _ = timed("next_stage_local", lambda: plan.next_stage(jobs, products, claims={}), results)
                results["next"] = label
                timed("prompts_for_active_batch",
                      lambda: [plan.prompt(k, jobs, record, products=products) for k in todo], results)
                with redirect_stdout(io.StringIO()):
                    pending = {k: [(i, "a" * 40, "url")] for i, k in enumerate(todo[:args.open_prs])}
                    with patch.object(returns, "pull_requests", return_value=pending), \
                            patch.object(dispatch, "remote_status", return_value="working"):
                        timed("next_stage_live_stubbed", lambda: plan.next_stage(jobs, products, live=True, claims={}), results)
                results["integration_receipts_check"] = "skipped: formal handoff.json files are not synthesised"
            with patch.object(plan, "current", return_value=(1, plan.PRODUCT)):
                text = timed("render_index", lambda: plan.render(jobs, record), results)
            results["index_bytes"] = len(text.encode())
    results["max_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()

"""Offline dispatch regression. Use PYTHONPATH=. with full Git history.

No network, stamp, acceptance, prompt generation or ref changes. Use the
repository's own synthetic unit-test records only in a temporary directory.
"""
import json
from pathlib import Path
import tempfile

from scripts import dispatch, plan, returns
from scripts.test_returns import sample


def replay():
    batches = plan.cycle.execution_batches(plan.read_jobs())
    head = returns.git("rev-parse", "HEAD")
    issued = returns.parse(returns.path("13B.001").read_bytes())["base"]
    published = returns.parse(returns.git("show", "origin/main:docs/reports/13.001/return.json"))
    assert returns.contains(issued, head)
    if hasattr(returns, "worker_input"):
        # #236 ties its exception to the task, the published bytes and
        # actual Git ancestry. A synthetic directory cannot prove these.
        gate = {"task": "13B.001", "base": issued, "tested": head}
        for task in batches[13]:
            row = returns.parse(returns.git("show", f"{head}:{returns.path(task)}"))
            assert row["task"] == task
            assert dispatch.base_accepted(issued, row["base"], task=task)
            returns.carried(gate, row)
            print(task, row["status"], "input and tested ancestry verified")
        for task in ("13.002", "13B.001"):
            assert not dispatch.base_accepted(issued, published["base"], task=task)
        print("Input checks only. No receipt, readiness or approval inferred.")
        return

    # Reproduce the original mismatch on pre-#236 controls.
    assert dispatch.base_accepted(issued, published["base"])
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)

        def write(task, data):
            path = root / returns.path(task)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data), encoding="utf-8")

        for number in (11, 12):
            for key in [*batches[number], f"{number}B.001"]:
                write(key, returns.parse(returns.path(key).read_bytes()))
        for key in batches[13]:
            write(key, sample(key, issued, head))
        lead = sample("13B.001", issued, head)
        write("13B.001", dict(lead, status="blocked"))
        assert max(dispatch.working(root, batches, plan.git_ok, published=False)) == 12
        write("13B.001", lead)
        products = dispatch.working(root, batches, plan.git_ok, published=False)
        assert products[13] == head
        label, _, _ = dispatch.next_work(root, batches, products, live=False, claims={})
        assert label == "14"
        print("Synthetic fixture only: blocked stays at 12, matching ready inputs select 14.")
        write("13.001", published)
        try:
            dispatch.working(root, batches, plan.git_ok, published=False)
        except ValueError as error:
            if "13.001 report does not use the batch input" not in str(error):
                raise
            print("Receiver discrepancy with the published #191 bytes:", error)
        else:
            print("Receiver accepted the published report-only descendant.")


if __name__ == "__main__":
    replay()

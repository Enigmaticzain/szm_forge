"""Measure revision-sensitive behavior on owned local fixtures. No production writes."""

from inspect import signature
import json
import math
from tempfile import TemporaryDirectory
import sys

from ai_service.solvers import FailureCode, JobManager, SolverError, create_default_registry
from cad_service.part_contract import PartContractError, box_mass_kg


def measure():
    # Always use a private, disposable spool. Change a single output after the writer exits.
    with TemporaryDirectory() as work:
        jobs = JobManager(create_default_registry(), work)
        try:
            ticket = jobs.submit(
                "mechanism.spring.linear",
                dict(stiffness=1000.0, displacement=0.01),
                source_revision="fixture-A",
            )
            jid = ticket["job_id"]
            if jobs.wait(jid, timeout=15)["state"] != "SUCCEEDED":
                raise AssertionError("spring job failed")
            path = jobs.jobs_dir / jid / "result.json"
            clean = jobs.get_result(jid, require_revision="fixture-A").outputs["force"]
        finally:
            jobs.shutdown()
        data = json.loads(path.read_text())
        data["outputs"]["force"] = 12.0
        path.write_text(json.dumps(data))
        before = path.read_bytes()
        reader = JobManager(create_default_registry(), work)
        try:
            changed = reader.get_result(jid, require_revision="fixture-A").outputs["force"]
        except SolverError as error:
            if error.code != FailureCode.OUTPUT_VALIDATION_FAILED:
                raise
            changed = "refused"
        finally:
            reader.shutdown()
        if path.read_bytes() != before:
            raise AssertionError("changed spool overwritten")
    box = dict(kind="box", length=100, width=20, height=10)
    mm = box_mass_kg(box, 7800.0)
    if "unit" in signature(box_mass_kg).parameters:
        m = box_mass_kg(dict(kind="box", length=0.1, width=0.02, height=0.01), 7800.0, unit="m")
        try:
            box_mass_kg(box, 7800.0, unit="inch")
        except PartContractError:
            pass
        else:
            raise AssertionError("unsupported unit")
    else:
        m = None
    return dict(clean_N=clean, changed_N=changed, box_mm=list(mm), box_m=list(m) if m else None)


def validate(record, mode):
    expected = [20000.0, 0.156]
    if record["clean_N"] != 10 or record["changed_N"] != ("refused" if mode == "repair" else 12):
        raise AssertionError(record)
    for result in [record["box_mm"], record["box_m"] if mode == "repair" else expected]:
        if not result or any(not math.isfinite(x) or abs(x - y) > 1e-10
                             for x, y in zip(result, expected, strict=True)):
            raise AssertionError(record)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode not in ("base", "repair"):
        raise SystemExit("expected base or repair")
    record = measure()
    validate(record, mode)
    print(json.dumps(record, indent=2, allow_nan=False))

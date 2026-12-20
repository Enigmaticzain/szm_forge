#!/usr/bin/env python3
"""Read-only replay and receipt export for the downloaded SZM Forge build.

Job 11.003 (STARTER-EXIT).  Seven-set workflow retest on the *downloaded*
build: prove the package identity, replay the real service-on starter, replay
the service-off recovery, inspect one edited assembly independently, and export
the ordered receipt **candidates** for every recovered task.

What this tool does (and refuses to do)
--------------------------------------
* It never promotes, accepts or closes a task.  It writes candidates with
  ``decision: "candidate"`` / ``promotion: "withheld"`` and names the reviewer
  who must reproduce them.  ``agent_plans/record.json`` is hashed before and
  after the run and is never written.
* Package identity is *not* re-implemented here.  Job 10.023's independent
  reader (``scripts/verify_workshop_identity.py``) extracts the archive and
  compares the candidate SHA, embedded build id and served-frontend digest
  with the in-package manifest.  This tool resolves the **job code** to the
  build digest from a pinned ledger *before* it reads any starter result, so a
  receipt can never be attached to the wrong build.
* A gate that cannot run is reported as ``unavailable`` (exit 3) and stays in
  the verdict.  A skipped mandatory step, a wrong build id, a fabricated
  solver success, a mass mismatch, a stale field after reload and a bad mate
  are all *failures* (exit 1); none of them can become a passing receipt.

Inputs
------
``--package``               downloaded archive (.tar.gz/.tar/.zip/.AppImage)
``--job-code``              ledger key for the artifact, e.g.
                            ``set10B/linux-x86_64/tar.gz``
``--build-ledger``          pinned job-code -> digest ledger
                            (``szm-forge-build-ledger/v1``)
``--candidate-sha``         full 40-hex SHA the caller expects
``--declared-ui-digest``    sha256-tree-v1 digest the build record declares
``--extract-dir``           scratch directory for extraction (absent or empty)
``--connected-evidence``    measurement JSON file *or* directory produced by
                            ``SZM_STARTER_STRICT=1`` (service on)
``--service-off-evidence``  measurement JSON file or directory produced by
                            ``SZM_STARTER_STRICT=1 SZM_STARTER_SERVICE_OFF=1``
``--assembly``              saved project file of one edited assembly
``--observations``          supplemental observation bundle supplied by the
                            tracks that own the non-starter checks (optional)
``--receipts-dir``          where the ordered receipt candidates are written
``--reviewer``              reviewer recorded on every candidate (required)

Optional execution (``--run-replay``) drives the real Playwright spec from
``new ui`` and writes its own evidence directory.  Without a browser or
``node_modules`` the gate reports ``unavailable`` with the exact command.

Exit codes: 0 verified (all gates passed, receipts exported) · 1 mismatch or
failed gate · 2 invalid input · 3 incomplete (a required dependency or
measurement is unavailable; never a pass).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional, Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import verify_workshop_identity as identity  # noqa: E402  (10.023 reader)

JOB = "11.003"
VERDICT_SCHEMA = "szm-forge-starter-package-verdict/v1"
RECEIPT_SCHEMA = "szm-forge-starter-receipt-candidate/v1"
RECEIPT_INDEX_SCHEMA = "szm-forge-starter-receipt-index/v1"
LEDGER_SCHEMA = "szm-forge-build-ledger/v1"
OBSERVATION_SCHEMA = "szm-forge-starter-observations/v1"

DECISION_RECORD = Path("agent_plans/record.json")
EXTRACT_MARKER = ".szm-starter-extract"
STARTER_SPEC = "engineering-starter"

EXIT_VERIFIED = 0
EXIT_FAILED = 1
EXIT_INVALID = 2
EXIT_INCOMPLETE = 3

_SHA40 = re.compile(r"^[0-9a-f]{40}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?")

# ── gate vocabulary ──────────────────────────────────────────────────────────


class GateError(Exception):
    """Base class for a gate that stops the run with a named exit code."""

    exit_code = EXIT_FAILED


class InvalidInput(GateError):
    exit_code = EXIT_INVALID


class Incomplete(GateError):
    """A required dependency, input or measurement is unavailable (exit 3)."""

    exit_code = EXIT_INCOMPLETE


# ── the seven-set workflow, as measured by 10.010's spec ─────────────────────

#: Steps the strict connected replay must record as ``pass``.  Taken from
#: ``new ui/tests/e2e/engineering-starter.spec.ts``; the earliest missing or
#: non-passing entry is the first failing step reported to the reviewer.
CONNECTED_REQUIRED_STEPS: tuple[tuple[str, str], ...] = (
    ("S0", "fresh browser context and build identity captured"),
    ("S1", "served entry digest and displayed build id"),
    ("S2", "Command Center CAD kernel row agrees with the service"),
    ("S3", "mixed-unit example opened through the File dialog"),
    ("S4", "100 mm block and 10 mm witness measured (10:1)"),
    ("S5", "AISI 1020 steel assigned and mass reconciled"),
    ("S5b", "10 mm steel primitive mass measured by the real kernel"),
    ("S6", "assistant answers the live part measurement locally"),
    ("S6b", "local assistant reply arrives"),
    ("S7", "100→200 mm edit changes mass and dimensions"),
    ("S8", "save, reopen in a fresh profile, values survive"),
    ("S9", "48→32 teeth comparison gives 240→360 RPM"),
    ("S9b", "gearbox study persisted 240 RPM"),
    ("S10", "M8 axial section measured at 1.25 mm pitch"),
    ("verdict", "strict release verdict recorded"),
    ("X1", "real CAD service solves the 10 mm cube (7.8 g)"),
    ("N1", "a hidden action makes the gate red"),
)

#: Degradation replay steps (service off).
SERVICE_OFF_REQUIRED_STEPS: tuple[tuple[str, str], ...] = (
    ("F0", "CAD service probed and unreachable"),
    ("F1", "CAD kernel row reports UNREACHABLE with a reason"),
    ("F2", "editing and saving stay intact with the service off"),
    ("F3", "assistant answers locally without inventing a result"),
)

#: Evidence files (by slug of the test title) each replay must produce.  A
#: skipped Playwright test writes no file, so a skip can never look like a pass.
CONNECTED_REQUIRED_TESTS: tuple[str, ...] = (
    "connected-release",
    "connected-reachable-controls",
    "connected-independent-check",
    "negative-control",
)
SERVICE_OFF_REQUIRED_TESTS: tuple[str, ...] = ("degradation",)

#: Tokens that turn a measurement into a simulation of a measurement.
FABRICATION_TOKENS = ("stub", "mock", "fake", "fixture-only", "injected", "simulated")

#: X1 rows must come from the live endpoint and name what solved them.
SOLVER_PROVENANCE_TOKENS = ("post", "/cad/", "method=", "kernel=")

#: Absolute/relative tolerances by recorded unit.  (kind, value, rationale)
UNIT_TOLERANCE: dict[str, tuple[str, float, str]] = {
    "mm": ("abs", 5e-2, "displayed 0.1 mm resolution"),
    "m": ("abs", 5e-5, "0.05 mm in metres"),
    "g": ("rel", 1e-3, "0.1 % of the analytic mass"),
    "kg": ("rel", 1e-3, "0.1 % of the analytic mass"),
    "rpm": ("rel", 1e-3, "integer speed"),
    ":1": ("rel", 1e-3, "ratio from measured widths"),
    "": ("rel", 1e-3, "unitless recorded value"),
}

#: Steps that must carry at least one measurement row.  A pass without a
#: measurement is the fabricated-success case the brief asks to fail.
STEPS_REQUIRING_MEASUREMENT = tuple(step for step, _ in CONNECTED_REQUIRED_STEPS
                                    if step not in {"S0", "verdict"}) + tuple(
    step for step, _ in SERVICE_OFF_REQUIRED_STEPS)


@dataclass(frozen=True)
class Observation:
    """One mandatory observation behind a receipt candidate."""

    vend: str
    description: str
    #: starter step id, ``package``, ``connected``, ``service_off``,
    #: ``assembly`` or ``supplemental``
    source: str
    #: which part of the gate must hold: ``status`` (default) or a named flag
    predicate: str = "status"


@dataclass(frozen=True)
class CheckSpec:
    check: str
    title: str
    tasks: tuple[str, ...]
    severity: str
    observations: tuple[Observation, ...]


CHECK_SPECS: tuple[CheckSpec, ...] = (
    CheckSpec(
        check="F18",
        title="Malformed STEP inputs are refused without losing the project",
        tasks=("10.011",),
        severity="high",
        observations=(
            Observation("R18-refusal", "malformed STEP refused with a bounded error", "supplemental"),
            Observation("R18-integrity", "editable project unchanged after the refusal", "assembly"),
            Observation("R18-valid-after", "a valid STEP import succeeds afterwards", "supplemental"),
        ),
    ),
    CheckSpec(
        check="F20",
        title="Assistant resolves units through the part resolver, not raw coordinates",
        tasks=("10.004",),
        severity="high",
        observations=(
            Observation("S6", "assistant answers the live part measurement", "starter"),
            Observation("R20-unit", "an unknown length unit is rejected, not answered", "supplemental"),
        ),
    ),
    CheckSpec(
        check="F21",
        title="Preview, accepted mate and reopened assembly share the authored hole",
        tasks=("10.005",),
        severity="high",
        observations=(
            Observation("R21-mate", "accepted mate follows the authored hole after a datum edit", "supplemental"),
            Observation("R21-wrong-hand", "a wrong-hand nut is rejected atomically", "supplemental"),
            Observation("R21-bounds", "placed world bounds enclose the mated parts", "assembly"),
        ),
    ),
    CheckSpec(
        check="F22",
        title="Non-finite placements are refused and world bounds stay live",
        tasks=("10.001", "10.006"),
        severity="high",
        observations=(
            Observation("R22-nonfinite", "non-finite placement refused before serialization", "supplemental"),
            Observation("R22-bounds", "installed workbench shows the service world bounds", "supplemental"),
            Observation("R22-envelope", "an independent envelope encloses every placed part", "assembly"),
        ),
    ),
    CheckSpec(
        check="F23",
        title="Mixed-unit example keeps its coordinate frame",
        tasks=("10.003",),
        severity="high",
        observations=(
            Observation("S4", "100 mm block and 10 mm witness measured through the inspector", "starter"),
            Observation("R23-offset", "a +150 mm edit stores +0.150 m and survives reopen", "supplemental"),
            Observation("R23-units", "every persisted part resolves to a known unit",
                        "assembly", predicate="units_known"),
        ),
    ),
    CheckSpec(
        check="F24",
        title="Exact STEP exchange has a traceable return",
        tasks=("10.011",),
        severity="evidence-gap",
        observations=(
            Observation("R24-two-pass", "two exports measured by an independent reader", "supplemental"),
            Observation("R24-refusal", "malformed input refused without losing the project", "supplemental"),
        ),
    ),
    CheckSpec(
        check="F25",
        title="Inspector agrees with the live service and labels estimates",
        tasks=("10.007",),
        severity="high",
        observations=(
            Observation("S2", "live service state captured from the product", "starter"),
            Observation("R25-live", "a rotated occurrence reconciles id, revision, bounds and mass", "supplemental"),
            Observation("R25-disconnect", "disconnect preserves editing and late values are discarded", "supplemental"),
        ),
    ),
    CheckSpec(
        check="F26",
        title="Document contract holds across invalidation and recovery",
        tasks=("10.009", "10.012"),
        severity="high",
        observations=(
            Observation("S8", "save and reopen in a fresh profile keeps edited values", "starter"),
            Observation("R26-migration", "a versioned fixture migrates and a future version is refused", "supplemental"),
            Observation("R26-stale", "a delayed solve after undo never replaces the current result", "supplemental"),
            Observation("R26-current", "no persisted result is stale for its part revision", "assembly"),
        ),
    ),
    CheckSpec(
        check="F27",
        title="The starter cannot pass while skipping the first complete workflow",
        tasks=("10.010",),
        severity="high",
        observations=(
            Observation("connected", "strict connected replay, zero failures and zero skips", "connected"),
            Observation("N1", "a hidden action turns the gate red", "starter"),
            Observation("service_off", "service-off recovery replay stays visible and measured", "service_off"),
        ),
    ),
    CheckSpec(
        check="F28",
        title="The integrated product matches the measured checks",
        tasks=("10.002", "10.023", "10.024"),
        severity="release-blocker",
        observations=(
            Observation("package", "package digest, candidate SHA, UI digest and build id agree", "package"),
            Observation("connected", "strict connected replay on this exact build", "connected"),
            Observation("service_off", "service-off replay on this exact build", "service_off"),
        ),
    ),
)


# ── small readers ────────────────────────────────────────────────────────────


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_json(path: Path, what: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise InvalidInput(f"{what} unreadable: {path} ({exc})") from exc
    except json.JSONDecodeError as exc:
        raise InvalidInput(f"{what} is not valid JSON: {path} ({exc})") from exc


def parse_number(text: Any) -> Optional[float]:
    """First number in a displayed string; ``None`` when there is none."""
    if isinstance(text, bool) or text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    match = _NUMBER.search(str(text).replace("\u2212", "-"))
    if not match:
        return None
    try:
        return float(match.group().replace(",", ""))
    except ValueError:  # pragma: no cover - regex keeps this unreachable
        return None


def within_tolerance(observed: float, expected: float, unit: str) -> tuple[bool, float, float]:
    kind, margin, _rationale = UNIT_TOLERANCE.get(unit, UNIT_TOLERANCE[""])
    if kind == "abs":
        return abs(observed - expected) <= margin, abs(observed - expected), margin
    if expected == 0:
        return observed == 0, abs(observed), margin
    error = abs(observed - expected) / abs(expected)
    return error <= margin, error, margin


# ── build ledger: job code -> build digest ───────────────────────────────────


def load_build_ledger(path: Path) -> dict[str, Any]:
    data = _read_json(path, "build ledger")
    if not isinstance(data, dict) or data.get("schema") != LEDGER_SCHEMA:
        raise InvalidInput(f"build ledger must declare schema {LEDGER_SCHEMA!r}")
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        raise InvalidInput("build ledger has no jobs")
    product = data.get("product") or {}
    product_sha = str(product.get("candidate_sha", "")).lower()
    if not _SHA40.match(product_sha):
        raise InvalidInput("build ledger product.candidate_sha must be a 40-hex SHA")
    for code, entry in jobs.items():
        if not isinstance(entry, dict):
            raise InvalidInput(f"build ledger entry {code!r} is not an object")
        sha = str(entry.get("candidate_sha", "")).lower()
        if not _SHA40.match(sha):
            raise InvalidInput(f"build ledger entry {code!r} needs a 40-hex candidate_sha")
        if sha != product_sha:
            raise InvalidInput(
                f"build ledger conflict: {code!r} is built from {sha} but the product "
                f"is {product_sha}; a receipt may not be attached to two builds"
            )
        for key in ("package_sha256", "ui_digest"):
            if not _SHA256.match(str(entry.get(key, "")).lower()):
                raise InvalidInput(f"build ledger entry {code!r} needs a 64-hex {key}")
        if not str(entry.get("build_id", "")).strip():
            raise InvalidInput(f"build ledger entry {code!r} needs a build_id")
    data["_product_sha"] = product_sha
    return data


def resolve_job_code(ledger: dict[str, Any], job_code: str) -> dict[str, Any]:
    """Resolve the artifact job code to its pinned build digest *first*."""
    jobs = ledger["jobs"]
    if job_code in jobs:
        entry = dict(jobs[job_code])
        entry["job_code"] = job_code
        return entry
    raise InvalidInput(
        f"unknown job code {job_code!r}; pinned ledger jobs: "
        + ", ".join(sorted(jobs))
    )


# ── starter evidence ─────────────────────────────────────────────────────────


@dataclass(frozen=True)
class EvidenceRun:
    """One measurement file produced by the starter spec."""

    path: str
    sha256: str
    slug: str
    mode: str
    strict: bool
    revision: str
    tally: dict[str, int]
    outcomes: dict[str, str]
    notes: dict[str, str]
    measurements: tuple[dict[str, Any], ...]

    def status(self, step: str) -> Optional[str]:
        return self.outcomes.get(step)


def _outcome_statuses(outcomes: Iterable[Any]) -> tuple[dict[str, str], dict[str, str], list[str]]:
    rank = {"pass": 0, "blocked": 1, "fail": 2}
    statuses: dict[str, str] = {}
    notes: dict[str, str] = {}
    conflicts: list[str] = []
    for entry in outcomes:
        if not isinstance(entry, dict):
            raise InvalidInput("evidence outcome must be an object")
        step = entry.get("step")
        status = entry.get("status")
        if not isinstance(step, str) or not step:
            raise InvalidInput("evidence outcome needs a step id")
        if status not in rank:
            raise InvalidInput(f"evidence outcome {step} has status {status!r}")
        if step in statuses and statuses[step] != status:
            conflicts.append(f"{step}: {statuses[step]} / {status}")
        if step not in statuses or rank[status] > rank[statuses[step]]:
            statuses[step] = status
            notes[step] = str(entry.get("note", ""))
    return statuses, notes, conflicts


def load_evidence_file(path: Path, slug: Optional[str] = None) -> EvidenceRun:
    data = _read_json(path, "starter evidence")
    if not isinstance(data, dict):
        raise InvalidInput(f"starter evidence is not an object: {path}")
    for key in ("strict", "serviceOff", "revision", "tally", "outcomes", "measurements"):
        if key not in data:
            raise InvalidInput(f"starter evidence {path} is missing {key!r}")
    outcomes = data["outcomes"]
    measurements = data["measurements"]
    if not isinstance(outcomes, list) or not isinstance(measurements, list):
        raise InvalidInput(f"starter evidence {path} has malformed lists")
    statuses, notes, conflicts = _outcome_statuses(outcomes)
    if conflicts:
        raise InvalidInput(
            f"starter evidence {path} records conflicting outcomes: " + "; ".join(conflicts)
        )
    declared = data["tally"]
    if not isinstance(declared, dict):
        raise InvalidInput(f"starter evidence {path} has a malformed tally")
    counted = {
        "passed": sum(1 for value in statuses.values() if value == "pass"),
        "failed": sum(1 for value in statuses.values() if value == "fail"),
        "blocked": sum(1 for value in statuses.values() if value == "blocked"),
    }
    for key, value in counted.items():
        if int(declared.get(key, -1)) != value:
            raise InvalidInput(
                f"starter evidence {path} tally does not match its outcomes: "
                f"{key} declared {declared.get(key)!r}, counted {value}"
            )
    mode = "service_off" if data["serviceOff"] else "connected"
    return EvidenceRun(
        path=str(path),
        sha256=sha256_file(path),
        slug=slug or path.stem,
        mode=mode,
        strict=bool(data["strict"]),
        revision=str(data["revision"]),
        tally=counted,
        outcomes=statuses,
        notes=notes,
        measurements=tuple(row for row in measurements if isinstance(row, dict)),
    )


def load_evidence(source: Path, mode: str) -> list[EvidenceRun]:
    """Load one measurement file or a directory of ``starter-measurements-*.json``."""
    source = source.expanduser().resolve()
    if source.is_dir():
        files = sorted(source.glob("starter-measurements-*.json"))
        if not files:
            raise Incomplete(
                f"no starter-measurements-*.json in {source}; the replay wrote no evidence"
            )
        runs = [load_evidence_file(path, slug=_slug_of(path)) for path in files]
    elif source.is_file():
        runs = [load_evidence_file(source, slug=_slug_of(source))]
    else:
        raise Incomplete(f"starter evidence not found: {source}")
    for run in runs:
        if run.mode != mode:
            raise InvalidInput(
                f"{run.path} declares mode {run.mode!r} but was supplied as {mode!r} evidence"
            )
    return runs


def _slug_of(path: Path) -> str:
    stem = path.stem
    for prefix in ("starter-measurements-", "measurements-"):
        if stem.startswith(prefix):
            stem = stem[len(prefix):]
    return stem


def aggregate_outcomes(runs: Sequence[EvidenceRun]) -> dict[str, str]:
    """Worst status per step across every file of one replay mode.

    Each Playwright test writes its own ledger, so a step can only be judged
    across the union.  ``fail`` beats ``blocked`` beats ``pass``.
    """
    rank = {"pass": 0, "blocked": 1, "fail": 2}
    merged: dict[str, str] = {}
    for run in runs:
        for step, status in run.outcomes.items():
            if step not in merged or rank[status] > rank[merged[step]]:
                merged[step] = status
    return merged


def _step_evidence(runs: Sequence[EvidenceRun], step: str) -> Optional[dict[str, Any]]:
    for run in runs:
        if step in run.outcomes:
            return {"step": step, "status": run.outcomes[step], "note": run.notes.get(step, ""),
                    "file": run.path, "sha256": run.sha256}
    return None


def _first_failed_step(outcomes: dict[str, str],
                       required: Sequence[tuple[str, str]]) -> Optional[str]:
    for step, description in required:
        if outcomes.get(step) != "pass":
            return f"{step} — {description} [{outcomes.get(step, 'missing')}]"
    return None


def _measurement_findings(runs: Sequence[EvidenceRun],
                          outcomes: dict[str, str]) -> list[dict[str, Any]]:
    """Every recorded value compared with its own independent expectation."""
    findings: list[dict[str, Any]] = []
    measured_steps = {str(row.get("step", "")) for run in runs for row in run.measurements}
    for step, description in list(CONNECTED_REQUIRED_STEPS) + list(SERVICE_OFF_REQUIRED_STEPS):
        if step not in STEPS_REQUIRING_MEASUREMENT:
            continue
        if outcomes.get(step) == "pass" and step not in measured_steps:
            findings.append({
                "kind": "pass-without-measurement",
                "step": step,
                "detail": f"{step} ({description}) is recorded as pass with no measurement row",
                "file": None,
            })
    for run in runs:
        for row in run.measurements:
            step = str(row.get("step", ""))
            name = str(row.get("name", ""))
            value_text = row.get("value")
            expected_text = row.get("expected")
            unit = str(row.get("unit", ""))
            observed = parse_number(value_text)
            expected = parse_number(expected_text)
            if expected is None:
                if observed is None and value_text in (None, ""):
                    findings.append({
                        "kind": "unmeasured",
                        "step": step,
                        "detail": f"{name!r} has neither a value nor an expectation",
                        "file": run.path,
                    })
                continue
            if observed is None:
                findings.append({
                    "kind": "unmeasured",
                    "step": step,
                    "detail": f"{name!r} expected {expected_text!r} but recorded no number "
                              f"(value={value_text!r})",
                    "file": run.path,
                })
                continue
            ok, error, margin = within_tolerance(observed, expected, unit)
            if not ok:
                kind, _margin, _rationale = UNIT_TOLERANCE.get(unit, UNIT_TOLERANCE[""])
                findings.append({
                    "kind": "measurement-mismatch",
                    "step": step,
                    "detail": f"{name!r}: observed {observed} {unit} vs expected "
                              f"{expected} {unit} (error {error:g} > {margin:g} "
                              f"{'abs' if kind == 'abs' else 'rel'})",
                    "file": run.path,
                })
            source = str(row.get("source", "")).lower()
            if step == "X1":
                missing = [token for token in SOLVER_PROVENANCE_TOKENS if token not in source]
                banned = [token for token in FABRICATION_TOKENS if token in source]
                if missing:
                    findings.append({
                        "kind": "fabricated-solver-success",
                        "step": step,
                        "detail": f"X1 row {name!r} does not name the live endpoint "
                                  f"(missing {missing}); source={row.get('source')!r}",
                        "file": run.path,
                    })
                if banned:
                    findings.append({
                        "kind": "fabricated-solver-success",
                        "step": step,
                        "detail": f"X1 row {name!r} cites a non-live source ({banned})",
                        "file": run.path,
                    })
    return findings


def evaluate_replay(
    runs: Sequence[EvidenceRun],
    *,
    mode: str,
    candidate_sha: str,
    build_id: str,
) -> dict[str, Any]:
    """Gate one replay mode (service on or service off) on its evidence."""
    required_steps = CONNECTED_REQUIRED_STEPS if mode == "connected" else SERVICE_OFF_REQUIRED_STEPS
    required_tests = CONNECTED_REQUIRED_TESTS if mode == "connected" else SERVICE_OFF_REQUIRED_TESTS
    reasons: list[str] = []
    gate: dict[str, Any] = {
        "gate": f"replay:{mode}",
        "mode": mode,
        "status": "pass",
        "files": [run.path for run in runs],
        "tests": [],
        "tally": {"passed": 0, "failed": 0, "blocked": 0},
        "first_failing_step": None,
        "outcomes": {},
        "findings": [],
    }
    if not runs:
        gate["status"] = "unavailable"
        gate["reasons"] = [f"no {mode} starter evidence was supplied"]
        return gate

    present_slugs = " ".join(run.slug for run in runs)
    for wanted in required_tests:
        if wanted not in present_slugs:
            reasons.append(
                f"no evidence file for the {wanted} test; a skipped test writes none "
                f"(files: {sorted(run.slug for run in runs)})"
            )
    for run in runs:
        gate["tests"].append({"slug": run.slug, "file": run.path, "sha256": run.sha256,
                              "tally": run.tally})
        for key in gate["tally"]:
            gate["tally"][key] += run.tally[key]
        if not run.strict:
            reasons.append(f"{run.path} was produced without SZM_STARTER_STRICT=1")
        if run.revision.lower() != candidate_sha.lower():
            reasons.append(
                f"{run.path} was recorded on revision {run.revision!r}, not the resolved "
                f"build {candidate_sha} (wrong build id)"
            )
        if run.tally["failed"]:
            failed = sorted(step for step, status in run.outcomes.items() if status == "fail")
            reasons.append(f"{run.path} counted failed steps: {failed}")

    outcomes = aggregate_outcomes(runs)
    gate["outcomes"] = outcomes
    first = _first_failed_step(outcomes, required_steps)
    if first:
        gate["first_failing_step"] = first
        reasons.append(f"first failing step: {first}")
    blocked = sorted(step for step, status in outcomes.items() if status == "blocked")
    if blocked:
        reasons.append(f"blocked steps are skips that cannot pass: {blocked}")

    findings = _measurement_findings(runs, outcomes)
    gate["findings"] = findings
    for finding in findings:
        if finding["kind"] == "measurement-mismatch":
            reasons.append(f"mass/dimension mismatch: {finding['detail']} ({finding['step']})")
        elif finding["kind"] == "fabricated-solver-success":
            reasons.append(f"fabricated solver success: {finding['detail']}")
        elif finding["kind"] == "pass-without-measurement":
            reasons.append(f"unmeasured pass: {finding['detail']}")
        elif finding["kind"] == "unmeasured":
            reasons.append(f"unmeasured row: {finding['detail']}")

    if reasons:
        gate["status"] = "fail"
    gate["reasons"] = reasons
    gate["build_id"] = build_id
    return gate


# ── independent assembly inspection ──────────────────────────────────────────

METRES_PER_UNIT = {"m": 1.0, "mm": 0.001}
LEGACY_PERSISTED_UNIT = "m"  # documented historical interpretation (partContract)
#: Catalogue densities used only when the document does not carry one.  The
#: document's own value always wins; an unknown part stays unknown.
CATALOGUE_DENSITY_KG_M3 = {"MAT-STEEL-STRUCT": 7850.0}

_MASS_TOLERANCE = 1e-3
_LENGTH_TOLERANCE_M = 5e-6
_BOUNDS_TOLERANCE_M = 1e-6


def _vec3(value: Any, what: str) -> tuple[float, float, float]:
    if not isinstance(value, dict):
        raise InvalidInput(f"{what} must be an object with x/y/z")
    axes = []
    for axis in ("x", "y", "z"):
        number = value.get(axis)
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number):
            raise InvalidInput(f"{what}.{axis} must be a finite number")
        axes.append(float(number))
    return tuple(axes)  # type: ignore[return-value]


def _rotation_matrix(rotation: Any) -> Optional[list[list[float]]]:
    if rotation is None:
        return None
    if not isinstance(rotation, dict):
        raise InvalidInput("rotation must be an object")
    axis = _vec3(rotation.get("axis"), "rotation.axis")
    angle = rotation.get("angleDeg")
    if isinstance(angle, bool) or not isinstance(angle, (int, float)) or not math.isfinite(angle):
        raise InvalidInput("rotation.angleDeg must be a finite number")
    norm = math.sqrt(sum(component * component for component in axis))
    if norm == 0:
        raise InvalidInput("rotation axis must not be the zero vector")
    x, y, z = (component / norm for component in axis)
    theta = math.radians(float(angle))
    c, s = math.cos(theta), math.sin(theta)
    one = 1.0 - c
    return [
        [c + x * x * one, x * y * one - z * s, x * z * one + y * s],
        [y * x * one + z * s, c + y * y * one, y * z * one - x * s],
        [z * x * one - y * s, z * y * one + x * s, c + z * z * one],
    ]


def _shape_volume_m3(spec: Any, unit: str) -> tuple[Optional[float], str]:
    """Volume of an authored definition, in m³, with the basis that produced it."""
    if spec is None:
        return None, "no authored spec: volume unknown"
    if not isinstance(spec, dict):
        raise InvalidInput("definition.spec must be an object")
    kind = spec.get("kind")
    numbers = {key: parse_number(spec.get(key)) for key in
               ("length", "width", "height", "diameter", "radius")}
    length, width, height = numbers["length"], numbers["width"], numbers["height"]
    if kind in {"box", "plate", "block"}:
        if None in (length, width, height):
            return None, f"{kind} spec omits length/width/height"
        scale = METRES_PER_UNIT[unit]
        return length * width * height * scale ** 3, f"{kind} length×width×height in {unit}"
    if kind == "cylinder":
        diameter = numbers["diameter"]
        radius = numbers["radius"]
        if height is None or (diameter is None and radius is None):
            return None, "cylinder spec omits height/diameter"
        r = (diameter / 2.0) if diameter is not None else radius
        scale = METRES_PER_UNIT[unit]
        return math.pi * (r * scale) ** 2 * (height * scale), f"cylinder π r² h in {unit}"
    return None, f"unsupported shape {kind!r}: volume unknown"


def _shape_half_extents(spec: Any, unit: str) -> Optional[list[float]]:
    """Half extents of an authored definition in metres, from its own spec."""
    if not isinstance(spec, dict):
        return None
    scale = METRES_PER_UNIT[unit]
    kind = spec.get("kind")
    numbers = {key: parse_number(spec.get(key)) for key in
               ("length", "width", "height", "diameter", "radius")}
    if kind in {"box", "plate", "block"}:
        if None in (numbers["length"], numbers["width"], numbers["height"]):
            return None
        return [0.5 * numbers[key] * scale for key in ("length", "width", "height")]
    if kind == "cylinder":
        radius = numbers["radius"]
        if radius is None and numbers["diameter"] is not None:
            radius = numbers["diameter"] / 2.0
        if radius is None or numbers["height"] is None:
            return None
        return [radius * scale, radius * scale, 0.5 * numbers["height"] * scale]
    return None


def _aabb(centre: Sequence[float], half: Sequence[float],
          rotation: Optional[list[list[float]]]) -> dict[str, float]:
    if rotation is None:
        extents = list(half)
    else:
        extents = [sum(abs(rotation[i][j]) * half[j] for j in range(3)) for i in range(3)]
    return {
        "min": [centre[i] - extents[i] for i in range(3)],
        "max": [centre[i] + extents[i] for i in range(3)],
    }


def _mate_problems(joint: dict[str, Any], orphans: Sequence[str]) -> list[str]:
    """Independent consistency of one bolted mate: parts, hardware, handedness."""
    problems: list[str] = []
    if orphans:
        problems.append(f"references missing parts {list(orphans)}")
    hardware = joint.get("hardware")
    if isinstance(hardware, dict):
        bolt = hardware.get("bolt") if isinstance(hardware.get("bolt"), dict) else {}
        nut = hardware.get("nut") if isinstance(hardware.get("nut"), dict) else {}
        washer = hardware.get("washer") if isinstance(hardware.get("washer"), dict) else {}
        designations = {value.get("designation") for value in (bolt, nut, washer)
                        if isinstance(value.get("designation"), str)}
        if len(designations) > 1:
            problems.append(f"mixed hardware designations {sorted(designations)}")
        bolt_hand, nut_hand = bolt.get("hand"), nut.get("hand")
        if bolt_hand and nut_hand and bolt_hand != nut_hand:
            problems.append(f"wrong hand: bolt is {bolt_hand}-hand but the nut is {nut_hand}-hand")
        bolt_pitch, nut_pitch = parse_number(bolt.get("pitchMm")), parse_number(nut.get("pitchMm"))
        if bolt_pitch is not None and nut_pitch is not None and abs(bolt_pitch - nut_pitch) > 1e-9:
            problems.append(f"mixed pitch: bolt {bolt_pitch} mm vs nut {nut_pitch} mm")
        for occurrence in joint.get("occurrences") or []:
            if not isinstance(occurrence, dict):
                continue
            part_id = str(occurrence.get("partId", ""))
            for hand in ("right", "left"):
                if f":{hand}:" in part_id:
                    declared = bolt_hand if occurrence.get("role") == "bolt" else nut_hand
                    if declared and declared != hand:
                        problems.append(
                            f"wrong hand: occurrence {part_id!r} is {hand}-hand but the "
                            f"{occurrence.get('role')} is declared {declared}-hand")
    return problems


def inspect_assembly(document: Any) -> dict[str, Any]:
    """Read one edited assembly with an independent reader.

    Geometry, units, transforms and masses are recomputed from the persisted
    numbers; nothing is taken from a displayed or cached row.  Unknown units,
    unknown densities and unsupported shapes stay ``unknown`` instead of
    becoming a plausible number.
    """
    if not isinstance(document, dict):
        raise InvalidInput("project file is not a JSON object")
    version = document.get("version")
    if not isinstance(version, int) or version < 1:
        raise InvalidInput("project file has no supported version")
    contract = document.get("partContract") or None
    if contract is not None and not isinstance(contract, dict):
        raise InvalidInput("partContract must be an object")

    densities: dict[str, float] = {}
    for material in document.get("customMaterials") or []:
        if not isinstance(material, dict):
            continue
        material_id = material.get("id")
        density = parse_number(material.get("density"))
        if isinstance(material_id, str) and density is not None and density > 0:
            densities[material_id] = density

    parts: list[dict[str, Any]] = []
    diagnostics: list[str] = []
    results: list[dict[str, Any]] = []

    if contract is not None:
        definitions: dict[str, dict[str, Any]] = {}
        for definition in contract.get("definitions") or []:
            if not isinstance(definition, dict):
                raise InvalidInput("partContract.definitions entry is not an object")
            definition_id = definition.get("definitionId")
            if not isinstance(definition_id, str) or not definition_id:
                raise InvalidInput("definition needs a definitionId")
            unit = definition.get("unit")
            if unit not in METRES_PER_UNIT:
                raise InvalidInput(f"definition {definition_id} has unit {unit!r}")
            definitions[definition_id] = definition
        for result in contract.get("results") or []:
            if isinstance(result, dict):
                results.append(result)
        for occurrence in contract.get("occurrences") or []:
            if not isinstance(occurrence, dict):
                raise InvalidInput("partContract.occurrences entry is not an object")
            instance_id = occurrence.get("instanceId")
            definition = definitions.get(occurrence.get("definitionId"))
            if definition is None:
                raise InvalidInput(
                    f"occurrence {instance_id!r} references a missing definition (bad mate/reference)"
                )
            placement = occurrence.get("placement") or {}
            unit = placement.get("unit", definition.get("unit"))
            if unit not in METRES_PER_UNIT:
                raise InvalidInput(f"occurrence {instance_id!r} has unit {unit!r}")
            authored = _vec3(placement.get("translation"), f"{instance_id}.translation")
            placement_scale = METRES_PER_UNIT[unit]
            translation = tuple(component * placement_scale for component in authored)
            rotation = _rotation_matrix(placement.get("rotation"))
            volumes = _shape_volume_m3(definition.get("spec"), unit)
            volume_m3, basis = volumes
            material = definition.get("material") or {}
            density = parse_number(material.get("densityKgM3"))
            density_source = "definition.material.densityKgM3"
            material_id = material.get("materialId")
            if density is None and isinstance(material_id, str) and material_id in densities:
                density = densities[material_id]
                density_source = "customMaterials"
            if density is None and isinstance(material_id, str) and material_id in CATALOGUE_DENSITY_KG_M3:
                density = CATALOGUE_DENSITY_KG_M3[material_id]
                density_source = "catalogue default"
            half = _shape_half_extents(definition.get("spec"), unit)
            mass_kg = None
            mass_status = "unknown"
            if volume_m3 is not None and density is not None:
                mass_kg = volume_m3 * density
                mass_status = "calculated"
            part = {
                "id": instance_id,
                "definition": definition.get("definitionId"),
                "name": occurrence.get("name") or definition.get("name"),
                "revision": occurrence.get("revision"),
                "unit": unit,
                "position_m": list(translation),
                "volume_m3": volume_m3,
                "volume_basis": basis,
                "density_kg_m3": density,
                "density_source": density_source if density is not None else None,
                "mass_kg": mass_kg,
                "mass_status": mass_status,
                "bounds_m": _aabb(translation, half, rotation) if half else None,
            }
            parts.append(part)
    else:
        for part in document.get("bodyParts") or []:
            if not isinstance(part, dict):
                raise InvalidInput("bodyParts entry is not an object")
            part_id = part.get("id")
            declared_unit = part.get("lengthUnit")
            if declared_unit in METRES_PER_UNIT:
                unit, unit_known = declared_unit, True
            else:
                unit, unit_known = LEGACY_PERSISTED_UNIT, False
                diagnostics.append(
                    f"part {part_id!r} carries no length unit: historical {unit} interpretation "
                    "recorded as unknown, not rewritten"
                )
            scale = METRES_PER_UNIT[unit]
            position = _vec3(part.get("position"), f"{part_id}.position")
            size = _vec3(part.get("size"), f"{part_id}.size")
            shape = part.get("type")
            volume_m3: Optional[float]
            if shape in {"box", "plate"} or shape is None:
                volume_m3 = size[0] * size[1] * size[2] * scale ** 3
                basis = f"{shape or 'box'} size product in {unit}"
            elif shape == "cylinder":
                radius = min(size[0], size[1]) / 2.0
                volume_m3 = math.pi * (radius * scale) ** 2 * (size[2] * scale)
                basis = f"cylinder from the smaller of x/y in {unit}"
            else:
                volume_m3 = None
                basis = f"custom geometry ({shape}): volume unknown from the record"
            material_id = part.get("materialId")
            density = densities.get(material_id) if isinstance(material_id, str) else None
            density_source = "customMaterials" if density is not None else None
            if density is None and isinstance(material_id, str) and material_id in CATALOGUE_DENSITY_KG_M3:
                density = CATALOGUE_DENSITY_KG_M3[material_id]
                density_source = "catalogue default"
            mass_kg = volume_m3 * density if volume_m3 is not None and density is not None else None
            parts.append({
                "id": part_id,
                "definition": None,
                "name": part.get("name"),
                "revision": None,
                "unit": unit,
                "unit_known": unit_known,
                "position_m": [position[0] * scale, position[1] * scale, position[2] * scale],
                "size_m": [size[0] * scale, size[1] * scale, size[2] * scale],
                "volume_m3": volume_m3,
                "volume_basis": basis,
                "density_kg_m3": density,
                "density_source": density_source,
                "mass_kg": mass_kg,
                "mass_status": "calculated" if mass_kg is not None else "unknown",
                "bounds_m": {
                    "min": [position[i] * scale - (size[i] * scale) / 2 for i in range(3)],
                    "max": [position[i] * scale + (size[i] * scale) / 2 for i in range(3)],
                },
            })

    known_ids = {part["id"] for part in parts}
    joints = []
    for joint in document.get("bodyJoints") or []:
        if not isinstance(joint, dict):
            continue
        endpoints = [joint.get("partAId"), joint.get("partBId")]
        orphans = [endpoint for endpoint in endpoints if endpoint not in known_ids]
        problems = _mate_problems(joint, orphans)
        joints.append({
            "id": joint.get("id"),
            "type": joint.get("type"),
            "endpoints": endpoints,
            "orphans": orphans,
            "problems": problems,
            "ok": not problems,
        })

    stale_results = []
    if contract is not None:
        definitions = {d.get("definitionId"): d for d in contract.get("definitions") or []
                       if isinstance(d, dict)}
        for result in results:
            key = result.get("key") or {}
            definition = definitions.get(key.get("definitionId"))
            if definition is None:
                stale_results.append({"result": result.get("resultId"),
                                      "reason": "result references a missing definition"})
                continue
            material = definition.get("material") or {}
            problems = []
            if key.get("shapeRevision") != definition.get("shapeRevision"):
                problems.append(
                    f"shapeRevision {key.get('shapeRevision')} != current {definition.get('shapeRevision')}")
            if key.get("materialId") != material.get("materialId"):
                problems.append(f"materialId {key.get('materialId')!r} != current {material.get('materialId')!r}")
            if key.get("materialRevision") != material.get("revision"):
                problems.append(
                    f"materialRevision {key.get('materialRevision')} != current {material.get('revision')}")
            if key.get("unit") != definition.get("unit"):
                problems.append(f"unit {key.get('unit')!r} != current {definition.get('unit')!r}")
            if key.get("frame") and contract.get("worldFrame") and key.get("frame") != definition.get("frame"):
                problems.append(f"frame {key.get('frame')!r} != definition frame {definition.get('frame')!r}")
            if problems:
                stale_results.append({"result": result.get("resultId"), "reason": "; ".join(problems)})

    known_mass = [part["mass_kg"] for part in parts if part["mass_kg"] is not None]
    unknown_mass = [part["id"] for part in parts if part["mass_kg"] is None]
    bounds = [part["bounds_m"] for part in parts if part["bounds_m"] is not None]
    envelope = None
    if bounds:
        envelope = {
            "min": [min(entry["min"][i] for entry in bounds) for i in range(3)],
            "max": [max(entry["max"][i] for entry in bounds) for i in range(3)],
        }
        envelope["size_m"] = [envelope["max"][i] - envelope["min"][i] for i in range(3)]
    return {
        "schema_version": version,
        "saved_at": document.get("savedAt"),
        "unit_source": "partContract" if contract is not None else "bodyParts",
        "parts": parts,
        "joints": joints,
        "results": results,
        "stale_results": stale_results,
        "total_mass_kg": sum(known_mass) if known_mass else None,
        "unknown_mass_parts": unknown_mass,
        "envelope_m": envelope,
        "diagnostics": diagnostics,
    }


def evaluate_assembly(
    document: Any,
    *,
    expected_total_mass_kg: Optional[float] = None,
    expected_separation_m: Optional[float] = None,
    expected_bounds_m: Optional[float] = None,
    separation_pair: Optional[Sequence[str]] = None,
) -> dict[str, Any]:
    """Gate one edited assembly: masses, mates, units, staleness, envelope."""
    report = inspect_assembly(document)
    reasons: list[str] = []
    for joint in report["joints"]:
        for problem in joint["problems"]:
            reasons.append(f"bad mate: joint {joint['id']!r} {problem}")
    for entry in report["stale_results"]:
        reasons.append(f"stale field after reload: result {entry['result']!r} — {entry['reason']}")
    unknown_units = [part["id"] for part in report["parts"]
                     if part.get("unit_known") is False]
    if unknown_units:
        report["diagnostics"].append(
            "legacy rows without a length unit (historical metre interpretation, "
            f"not rewritten): {unknown_units}")
    known = [part for part in report["parts"] if part["mass_kg"] is not None]
    for part in report["parts"]:
        if part["mass_kg"] is not None and part["mass_kg"] <= 0:
            reasons.append(f"mass mismatch: part {part['id']!r} has non-positive mass")
    if expected_total_mass_kg is not None:
        if report["total_mass_kg"] is None:
            reasons.append("mass mismatch: the assembly has no recomputable total mass")
        else:
            ok, error, margin = within_tolerance(report["total_mass_kg"], expected_total_mass_kg, "kg")
            if not ok:
                reasons.append(
                    f"mass mismatch: independent total {report['total_mass_kg']:.9g} kg vs stated "
                    f"{expected_total_mass_kg:.9g} kg (error {error:g} > {margin:g} rel)")
            if report["unknown_mass_parts"]:
                reasons.append(
                    "mass mismatch: total excludes parts with unknown mass "
                    f"{report['unknown_mass_parts']}")
    if expected_separation_m is not None:
        by_id = {part["id"]: part for part in report["parts"]}
        pair = tuple(separation_pair or ())
        if len(pair) != 2 or any(identifier not in by_id for identifier in pair):
            reasons.append(
                "separation: --separation-pair must name two placed parts "
                f"(have {sorted(by_id)})")
        else:
            first, second = (by_id[identifier] for identifier in pair)
            separation = abs(first["position_m"][0] - second["position_m"][0])
            if abs(separation - expected_separation_m) > _LENGTH_TOLERANCE_M:
                reasons.append(
                    f"separation: measured {separation:.6g} m between {pair[0]} and {pair[1]} "
                    f"vs stated {expected_separation_m:.6g} m (±{_LENGTH_TOLERANCE_M:g} m)")
    if expected_bounds_m is not None:
        envelope = report["envelope_m"]
        if envelope is None:
            reasons.append("bounds: no placed part carries a recomputable extent")
        else:
            for axis in range(3):
                if abs(envelope["size_m"][axis] - expected_bounds_m[axis]) > _BOUNDS_TOLERANCE_M:
                    reasons.append(
                        f"bounds: axis {'xyz'[axis]} spans {envelope['size_m'][axis]:.6g} m vs stated "
                        f"{expected_bounds_m[axis]:.6g} m")
    return {
        "gate": "assembly",
        "status": "fail" if reasons else "pass",
        "reasons": reasons,
        "units_known": not unknown_units,
        "masses_known": bool(known),
        "unknown_unit_parts": unknown_units,
        "report": report,
    }


# ── supplemental observations from the other tracks ──────────────────────────


def load_observations(path: Path, candidate_sha: str) -> dict[str, dict[str, Any]]:
    data = _read_json(path, "supplemental observations")
    if not isinstance(data, dict) or data.get("schema") != OBSERVATION_SCHEMA:
        raise InvalidInput(f"observations must declare schema {OBSERVATION_SCHEMA!r}")
    sha = str(data.get("candidate_sha", "")).lower()
    if not _SHA40.match(sha):
        raise InvalidInput("observations need a 40-hex candidate_sha")
    if sha != candidate_sha.lower():
        raise InvalidInput(
            f"observations were recorded on {sha}, not the resolved build {candidate_sha}")
    observations: dict[str, dict[str, Any]] = {}
    for entry in data.get("observations") or []:
        if not isinstance(entry, dict):
            raise InvalidInput("observation entry is not an object")
        step = entry.get("step")
        status = entry.get("status")
        if not isinstance(step, str) or not step:
            raise InvalidInput("observation needs a step id")
        if status not in {"pass", "fail", "blocked"}:
            raise InvalidInput(f"observation {step} has status {status!r}")
        if step in observations:
            raise InvalidInput(f"duplicate observation {step}")
        observations[step] = {
            "step": step,
            "status": status,
            "detail": str(entry.get("detail", "")),
            "evidence": entry.get("evidence"),
            "recorded_by": entry.get("recorded_by"),
        }
    return observations


# ── package identity gate (reuses the 10.023 reader) ─────────────────────────


def verify_package(
    *,
    package: Path,
    candidate_sha: str,
    declared_ui_digest: str,
    extract_dir: Path,
    entry: dict[str, Any],
    manifest: Optional[Path] = None,
) -> dict[str, Any]:
    """Resolve the job code, then prove the package identity, with no checkout."""
    package = package.expanduser().resolve()
    if not package.is_file():
        raise Incomplete(f"downloaded package not found: {package}")
    extract_dir = extract_dir.expanduser().resolve()
    marker = extract_dir.parent / f"{extract_dir.name}{EXTRACT_MARKER}"
    if extract_dir.exists() and extract_dir.is_dir() and any(extract_dir.iterdir()):
        if not marker.is_file():
            raise InvalidInput(
                f"extract directory must be absent or empty: {extract_dir} "
                "(this tool only clears a scratch directory it created)")
        shutil.rmtree(extract_dir)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(str(package) + "\n", encoding="utf-8")
    measured_package = sha256_file(package)
    ledger_package = entry["package_sha256"].lower()
    args = argparse.Namespace(
        candidate_sha=candidate_sha.lower(),
        package=str(package),
        declared_ui_digest=declared_ui_digest.lower(),
        extract_dir=str(extract_dir),
        manifest=str(manifest) if manifest else None,
        build_id=entry["build_id"],
    )
    report = identity.new_report()
    report["job"] = JOB
    report["ledger"] = {
        "job_code": entry.get("job_code"),
        "candidate_sha": entry["candidate_sha"],
        "package_sha256": entry["package_sha256"],
        "ui_digest": entry["ui_digest"],
        "build_id": entry["build_id"],
        "artifact_url": entry.get("artifact_url"),
        "built_from": entry.get("built_from"),
    }
    try:
        exit_code = identity.verify(args, report)
    except (identity.InvalidInput, identity.Incomplete) as exc:
        raise (InvalidInput(str(exc)) if isinstance(exc, identity.InvalidInput)
               else Incomplete(str(exc))) from exc

    reasons: list[str] = list(report.get("reasons") or [])
    if measured_package != ledger_package:
        reasons.append(
            f"package digest {measured_package} does not match the pinned job code digest "
            f"{ledger_package} (tampered or substituted archive)")
    report["ledger_package_sha256"] = ledger_package
    report["measured_package_sha256"] = measured_package
    ui = report.get("served_ui") or {}
    if ui and str(ui.get("measured_digest")) != entry["ui_digest"].lower():
        reasons.append(
            f"served UI digest {ui.get('measured_digest')} does not match the pinned digest "
            f"{entry['ui_digest']} (stale UI under a correct filename)")
    report["reasons"] = reasons
    if exit_code not in (identity.EXIT_VERIFIED,) or reasons:
        report["verdict"] = "mismatch"
        report["exit_code"] = EXIT_FAILED
        report["status"] = "fail"
    else:
        report["verdict"] = "verified"
        report["exit_code"] = EXIT_VERIFIED
        report["status"] = "pass"
    return report


# ── optional execution of the real replay ────────────────────────────────────


def replay_command(ui_root: Path, service_off: bool, strict: bool) -> list[str]:
    binary = ui_root / "node_modules" / ".bin" / "playwright"
    command = [str(binary), "test", STARTER_SPEC, "--reporter=line", "--retries=0"]
    return command


def run_replay(
    *,
    ui_root: Path,
    evidence_dir: Path,
    service_off: bool,
    strict: bool = True,
    candidate_sha: str,
    cad_service_url: Optional[str] = None,
    chromium: Optional[str] = None,
    timeout: int = 1800,
) -> dict[str, Any]:
    """Drive the real Playwright spec when the runtime is actually available."""
    ui_root = ui_root.expanduser().resolve()
    binary = ui_root / "node_modules" / ".bin" / "playwright"
    if not binary.is_file():
        raise Incomplete(
            f"Playwright is not installed in {ui_root}: no node_modules/.bin/playwright. "
            "Run `npm ci` in 'new ui' and install the Chromium browser; the replay did not run. "
            f"Command that would run: {' '.join(replay_command(ui_root, service_off, strict))}"
        )
    evidence_dir = evidence_dir.expanduser().resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    environment = dict(os.environ)
    environment.update({
        "SZM_STARTER_STRICT": "1" if strict else "0",
        "SZM_STARTER_SERVICE_OFF": "1" if service_off else "0",
        "SZM_STARTER_EVIDENCE_DIR": str(evidence_dir),
        "SZM_STARTER_REVISION": candidate_sha,
    })
    if cad_service_url:
        environment["SZM_CAD_SERVICE_URL"] = cad_service_url
    if chromium:
        environment["SZM_CHROMIUM_PATH"] = chromium
    command = replay_command(ui_root, service_off, strict)
    proc = subprocess.run(command, cwd=ui_root, env=environment, capture_output=True,
                          text=True, timeout=timeout, check=False)
    return {
        "command": command,
        "cwd": str(ui_root),
        "exit_code": proc.returncode,
        "stdout_tail": proc.stdout[-4000:],
        "stderr_tail": proc.stderr[-4000:],
        "evidence_dir": str(evidence_dir),
    }


# ── receipt candidates ───────────────────────────────────────────────────────


def _gate_status(gates: dict[str, Any], name: str) -> str:
    gate = gates.get(name)
    if gate is None:
        return "unavailable"
    return str(gate.get("status", "unavailable"))


def build_receipts(
    *,
    gates: dict[str, Any],
    observations: dict[str, dict[str, Any]],
    evidence_runs: dict[str, Sequence[EvidenceRun]],
    reviewer: str,
    build: dict[str, Any],
    evidence_links: Sequence[str] = (),
) -> list[dict[str, Any]]:
    """Ordered receipt candidates.  None of them is a decision."""
    receipts: list[dict[str, Any]] = []
    for order, spec in enumerate(CHECK_SPECS, start=1):
        satisfied: list[dict[str, Any]] = []
        unevidenced: list[str] = []
        failures: list[str] = []
        links: list[str] = [link for link in evidence_links if link]
        for observation in spec.observations:
            record: dict[str, Any] = {
                "id": observation.vend,
                "description": observation.description,
                "source": observation.source,
            }
            ok = False
            if observation.source == "starter":
                detail = _step_evidence(evidence_runs.get("connected", ()), observation.vend)
                if detail is None:
                    unevidenced.append(f"{observation.vend}: no connected evidence row")
                else:
                    record.update(detail)
                    ok = detail["status"] == "pass"
                    if not ok:
                        failures.append(
                            f"{observation.vend}: starter step recorded {detail['status']}")
            elif observation.source in {"connected", "service_off"}:
                gate = gates.get(observation.source) or {}
                record.update({"gate": observation.source, "status": gate.get("status")})
                ok = gate.get("status") == "pass"
                if not ok:
                    for reason in gate.get("reasons", []):
                        failures.append(f"{observation.source}: {reason}")
            elif observation.source == "package":
                gate = gates.get("package") or {}
                record.update({
                    "gate": "package",
                    "status": gate.get("status"),
                    "candidate_sha": gate.get("candidate_sha"),
                    "package_sha256": (gate.get("package") or {}).get("sha256"),
                    "served_ui_digest": (gate.get("served_ui") or {}).get("measured_digest"),
                    "build_id": (gate.get("executable") or {}).get("build_id"),
                })
                ok = gate.get("status") == "pass"
                if not ok:
                    for reason in gate.get("reasons", []):
                        failures.append(f"package: {reason}")
            elif observation.source == "assembly":
                gate = gates.get("assembly") or {}
                record.update({"gate": "assembly", "status": gate.get("status")})
                ok = gate.get("status") == "pass"
                if observation.predicate != "status":
                    ok = ok and bool(gate.get(observation.predicate))
                    record[observation.predicate] = gate.get(observation.predicate)
                if not ok:
                    for reason in gate.get("reasons", []):
                        failures.append(f"assembly: {reason}")
            elif observation.source == "supplemental":
                entry = observations.get(observation.vend)
                if entry is None:
                    unevidenced.append(f"{observation.vend}: not supplied by another track")
                else:
                    record.update({
                        "status": entry["status"],
                        "detail": entry["detail"],
                        "evidence": entry.get("evidence"),
                        "recorded_by": entry.get("recorded_by"),
                    })
                    ok = entry["status"] == "pass"
                    if not ok:
                        failures.append(f"{observation.vend}: recorded {entry['status']}")
                    if entry.get("evidence"):
                        links.append(str(entry["evidence"]))
            record["satisfied"] = ok
            satisfied.append(record)
        status = "closed-candidate" if all(entry["satisfied"] for entry in satisfied) else "withheld"
        receipts.append({
            "schema": RECEIPT_SCHEMA,
            "job": JOB,
            "order": order,
            "check": spec.check,
            "title": spec.title,
            "severity": spec.severity,
            "receiving_tasks": list(spec.tasks),
            "build": build,
            "observations": satisfied,
            "unevidenced": unevidenced,
            "failures": failures,
            "evidence_links": sorted(set(links)),
            "reviewer": reviewer,
            "decision": "candidate",
            "promotion": "withheld",
            "self_approved": False,
            "status": status,
            "note": ("candidate only: an independent reviewer must reproduce every observation "
                     "and the release owner decides promotion"),
        })
    return receipts


def write_receipts(receipts: Sequence[dict[str, Any]], out_dir: Path) -> dict[str, Any]:
    out_dir = out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for receipt in receipts:
        name = f"{receipt['order']:02d}-{receipt['check']}.json"
        path = out_dir / name
        body = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
        path.write_text(body, encoding="utf-8")
        entries.append({
            "order": receipt["order"],
            "check": receipt["check"],
            "status": receipt["status"],
            "file": name,
            "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        })
    index = {
        "schema": RECEIPT_INDEX_SCHEMA,
        "job": JOB,
        "decision": "candidate-only",
        "promotion": "withheld",
        "count": len(entries),
        "closed_candidates": sum(1 for entry in entries if entry["status"] == "closed-candidate"),
        "withheld": sum(1 for entry in entries if entry["status"] == "withheld"),
        "receipts": entries,
        "decision_record": str(DECISION_RECORD),
        "decision_record_written": False,
    }
    index_path = out_dir / "receipts-index.json"
    body = json.dumps(index, indent=2, sort_keys=True) + "\n"
    index_path.write_text(body, encoding="utf-8")
    index["path"] = str(index_path)
    index["sha256"] = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return index


# ── orchestration ────────────────────────────────────────────────────────────


def _record_digest(root: Path) -> Optional[str]:
    path = (root / DECISION_RECORD) if root else DECISION_RECORD
    try:
        return sha256_file(path)
    except OSError:
        return None


def run(args: argparse.Namespace, report: dict[str, Any]) -> int:
    job_code = args.job_code
    ledger = load_build_ledger(Path(args.build_ledger))
    entry = resolve_job_code(ledger, job_code)
    candidate_sha = (args.candidate_sha or entry["candidate_sha"]).lower()
    if not _SHA40.match(candidate_sha):
        raise InvalidInput("--candidate-sha must be a full 40-hex commit SHA")
    if candidate_sha != entry["candidate_sha"].lower():
        raise InvalidInput(
            f"job code {job_code!r} resolves to build {entry['candidate_sha']}, not the requested "
            f"{candidate_sha}; starter results cannot be attached to another build")
    if not str(args.reviewer).strip():
        raise InvalidInput("--reviewer is required: a receipt names who must reproduce it")

    build = {
        "job_code": job_code,
        "candidate_sha": candidate_sha,
        "build_id": entry["build_id"],
        "package_sha256": entry["package_sha256"],
        "ui_digest": entry["ui_digest"],
        "artifact_url": entry.get("artifact_url"),
        "built_from": entry.get("built_from"),
        "ledger": str(Path(args.build_ledger).resolve()),
    }
    report["build"] = build
    report.setdefault("limitations", []).extend([
        f"resolved from job code {job_code!r} before any starter result was read",
        "receipt candidates never promote a task; the release owner decides",
    ])

    gates: dict[str, Any] = {}

    # 1 · package identity (independent 10.023 reader, checkout unavailable)
    if args.package:
        gate = verify_package(
            package=Path(args.package),
            candidate_sha=candidate_sha,
            declared_ui_digest=args.declared_ui_digest or entry["ui_digest"],
            extract_dir=Path(args.extract_dir),
            entry=entry,
            manifest=Path(args.manifest) if args.manifest else None,
        )
        gates["package"] = gate
    else:
        gates["package"] = {
            "gate": "package",
            "status": "unavailable",
            "reasons": ["no --package was supplied: the downloaded build was not inspected"],
        }

    # 2 · replays
    evidence_runs: dict[str, list[EvidenceRun]] = {"connected": [], "service_off": []}
    for mode, value in (("connected", args.connected_evidence),
                        ("service_off", args.service_off_evidence)):
        if value:
            evidence_runs[mode] = load_evidence(Path(value), mode)
    if args.run_replay:
        ui_root = Path(args.ui_root)
        for mode in ("connected", "service_off"):
            outcome = run_replay(
                ui_root=ui_root,
                evidence_dir=Path(args.replay_evidence_dir) / mode,
                service_off=(mode == "service_off"),
                candidate_sha=candidate_sha,
                cad_service_url=args.cad_service_url,
                chromium=args.chromium,
                timeout=args.replay_timeout,
            )
            report.setdefault("replay_runs", []).append({**outcome, "mode": mode})
            evidence_runs[mode] = load_evidence(Path(outcome["evidence_dir"]), mode)

    for mode in ("connected", "service_off"):
        if evidence_runs[mode]:
            gates[mode] = evaluate_replay(
                evidence_runs[mode], mode=mode, candidate_sha=candidate_sha,
                build_id=entry["build_id"])
        else:
            gates[mode] = {
                "gate": f"replay:{mode}",
                "status": "unavailable",
                "reasons": [
                    f"no {mode} starter evidence was supplied; the "
                    f"{'service-on' if mode == 'connected' else 'service-off'} replay did not run"
                ],
            }

    # 3 · one edited assembly, read independently
    if args.assembly:
        document = _read_json(Path(args.assembly), "project file")
        gates["assembly"] = evaluate_assembly(
            document,
            expected_total_mass_kg=args.expected_total_mass_kg,
            expected_separation_m=args.expected_separation_m,
            expected_bounds_m=args.expected_bounds_axis_m,
            separation_pair=args.separation_pair,
        )
        gates["assembly"]["source"] = str(Path(args.assembly).resolve())
        gates["assembly"]["sha256"] = sha256_file(Path(args.assembly))
    else:
        gates["assembly"] = {
            "gate": "assembly",
            "status": "unavailable",
            "reasons": ["no --assembly was supplied: no edited assembly was inspected"],
        }

    # 4 · supplemental observations from the tracks that own the other checks
    observations: dict[str, dict[str, Any]] = {}
    if args.observations:
        observations = load_observations(Path(args.observations), candidate_sha)
    report["observations"] = {"path": args.observations, "count": len(observations)}

    report["gates"] = gates

    links = list(args.evidence_link or [])
    for run_ in evidence_runs["connected"] + evidence_runs["service_off"]:
        links.append(run_.path)
    if args.assembly:
        links.append(str(Path(args.assembly).resolve()))
    receipts = build_receipts(
        gates=gates, observations=observations, evidence_runs=evidence_runs,
        reviewer=args.reviewer, build=build, evidence_links=links,
    )
    report["receipts"] = write_receipts(receipts, Path(args.receipts_dir))

    # 5 · verdict.  Mandatory gates unavailable ⇒ incomplete, never a pass.
    failures: list[str] = []
    unavailable: list[str] = []
    for name, gate in gates.items():
        if gate.get("status") == "fail":
            failures.extend(f"{name}: {reason}" for reason in gate.get("reasons", []))
        elif gate.get("status") == "unavailable":
            unavailable.extend(f"{name}: {reason}" for reason in gate.get("reasons", [f"{name} did not run"]))
    report["failures"] = failures
    report["unavailable"] = unavailable
    if failures:
        report["verdict"] = "mismatch"
        return EXIT_FAILED
    if unavailable:
        report["verdict"] = "incomplete"
        return EXIT_INCOMPLETE
    report["verdict"] = "verified"
    return EXIT_VERIFIED


REASON_LABELS = {
    "F25": "F25 · Inspector and live agreement",
}


def new_report() -> dict[str, Any]:
    return {
        "job": JOB,
        "schema": VERDICT_SCHEMA,
        "verdict": "incomplete",
        "exit_code": EXIT_INCOMPLETE,
        "build": None,
        "gates": {},
        "failures": [],
        "unavailable": [],
        "receipts": None,
        "observations": None,
        "limitations": [
            "static read-only inspection of an owned package; the package is never executed",
            "a receipt candidate is evidence for dispatch, not an acceptance",
            "supplied evidence files are hashed and bound to the resolved build digest",
        ],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="verify_starter_package.py",
        description=(
            "Prove the downloaded build identity, gate the strict service-on and "
            "service-off starter evidence, inspect one edited assembly and export "
            "the ordered receipt candidates. Never promotes or approves."
        ),
    )
    parser.add_argument("--build-ledger", required=True,
                        help=f"pinned job-code ledger ({LEDGER_SCHEMA})")
    parser.add_argument("--job-code", required=True,
                        help="ledger key of the downloaded artifact")
    parser.add_argument("--candidate-sha", default=None,
                        help="full 40-hex SHA the caller expects (must equal the ledger)")
    parser.add_argument("--declared-ui-digest", default=None,
                        help="sha256-tree-v1 digest the build record declares")
    parser.add_argument("--package", default=None, help="downloaded package archive")
    parser.add_argument("--manifest", default=None, help="explicit identity manifest")
    parser.add_argument("--extract-dir", default=None,
                        help="scratch directory for extraction (absent or empty)")
    parser.add_argument("--connected-evidence", default=None,
                        help="strict service-on measurement file or directory")
    parser.add_argument("--service-off-evidence", default=None,
                        help="strict service-off measurement file or directory")
    parser.add_argument("--assembly", default=None,
                        help="saved project file of one edited assembly")
    parser.add_argument("--expected-total-mass-kg", type=float, default=None,
                        help="independent stated total mass for the assembly")
    parser.add_argument("--expected-separation-m", type=float, default=None,
                        help="independent stated separation between the outer parts")
    parser.add_argument("--separation-pair", nargs=2, default=None,
                        metavar=("ID_A", "ID_B"),
                        help="the two placed parts --expected-separation-m refers to")
    parser.add_argument("--expected-bounds-axis-m", type=float, nargs=3, default=None,
                        metavar=("X", "Y", "Z"),
                        help="independent stated envelope size in metres")
    parser.add_argument("--observations", default=None,
                        help=f"supplemental observation bundle ({OBSERVATION_SCHEMA})")
    parser.add_argument("--evidence-link", action="append", default=[],
                        help="evidence URL recorded on the receipts (repeatable)")
    parser.add_argument("--reviewer", required=True,
                        help="independent reviewer who must reproduce the candidates")
    parser.add_argument("--receipts-dir", required=True,
                        help="directory for the ordered receipt candidates")
    parser.add_argument("--run-replay", action="store_true",
                        help="drive the real Playwright starter spec from --ui-root")
    parser.add_argument("--ui-root", default="new ui", help="product UI with node_modules")
    parser.add_argument("--replay-evidence-dir", default=None,
                        help="evidence directory the replay writes into")
    parser.add_argument("--cad-service-url", default=None, help="loopback CAD service URL")
    parser.add_argument("--chromium", default=None, help="Chromium executable for the replay")
    parser.add_argument("--replay-timeout", type=int, default=1800)
    parser.add_argument("--root", default=".", help="product root (decision record location)")
    parser.add_argument("--json-out", default=None, help="write the verdict JSON here")
    return parser


def _human(report: dict[str, Any]) -> str:
    lines = [f"VERDICT: {report['verdict']} (exit {report['exit_code']})"]
    build = report.get("build") or {}
    if build:
        lines.append(
            f"build: {build.get('job_code')} sha={build.get('candidate_sha')} "
            f"package={build.get('package_sha256')} ui={build.get('ui_digest')} "
            f"build_id={build.get('build_id')!r}"
        )
    for name, gate in (report.get("gates") or {}).items():
        lines.append(f"gate {name}: {gate.get('status')}")
        for reason in gate.get("reasons", [])[:6]:
            lines.append(f"  - {reason}")
    for failure in report.get("failures") or []:
        lines.append(f"FAIL {failure}")
    for note in report.get("unavailable") or []:
        lines.append(f"UNAVAILABLE {note}")
    receipts = report.get("receipts") or {}
    if receipts:
        lines.append(
            f"receipts: {receipts.get('count')} candidates "
            f"({receipts.get('closed_candidates')} closed-candidate, "
            f"{receipts.get('withheld')} withheld) -> {receipts.get('path')}"
        )
    decision = report.get("decision_record") or {}
    if decision:
        lines.append(
            f"decision record: {decision.get('path')} untouched={decision.get('untouched')}"
        )
    for note in report.get("limitations") or []:
        lines.append(f"limitation: {note}")
    return "\n".join(lines)


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    if not args.extract_dir:
        args.extract_dir = str(Path(args.receipts_dir or ".") / "extracted")
    if not args.replay_evidence_dir:
        args.replay_evidence_dir = str(Path(args.receipts_dir or ".") / "replay")
    report = new_report()
    before = _record_digest(Path(args.root) if args.root else Path("."))
    report["decision_record"] = {"path": str(DECISION_RECORD), "sha256_before": before}
    try:
        code = run(args, report)
    except GateError as exc:
        code = exc.exit_code
        report["verdict"] = {
            EXIT_INVALID: "invalid",
            EXIT_INCOMPLETE: "incomplete",
        }.get(code, "mismatch")
        report.setdefault("failures", []).append(str(exc))
        if code == EXIT_INCOMPLETE:
            report["failures"] = []
            report.setdefault("unavailable", []).append(str(exc))
    after = _record_digest(Path(args.root) if args.root else Path("."))
    report["decision_record"].update({
        "sha256_after": after,
        "untouched": before == after,
        "written": False,
    })
    if not report["decision_record"]["untouched"]:
        report.setdefault("failures", []).append(
            "decision record changed during the run: it must stay untouched")
        report["verdict"] = "mismatch"
        code = EXIT_FAILED
    report["exit_code"] = code
    if args.json_out:
        out = Path(args.json_out).expanduser().resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(_human(report))
    return code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

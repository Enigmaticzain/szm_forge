"""Grounded-AI evaluation harness (Plan 06, batch 06I — independent tests).

Runs labelled evaluation fixtures against a model callable and scores:
- numeric correctness (value + unit, explicit tolerance),
- refusal honesty (unanswerable cases must not fabricate quantities),
- latency per case and Python-heap peak memory.

The harness is explicit about what it is NOT:
- scores are template/heuristic scores, NEVER calibrated predictions
  (``EvalReport.calibrated`` is always False; ``score_kind`` is "heuristic");
- answers are recorded with their declared kind (retrieval / synthesis /
  template) so template baselines are never conflated with model synthesis;
- tool-success and geometry-correctness evaluation is deferred until the 06B
  typed router and validated tools exist (recorded as ``not_evaluated``).

Fixtures live in machine_data/eval/ and are labelled synthetic smoke fixtures
— they are evaluation smoke data, never training evidence.

CLI (independently runnable):
    python3 -m ai_service.eval.harness --model baseline \
        --fixtures machine_data/eval/eval_smoke.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import tracemalloc
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

if __package__ in (None, ""):  # direct script execution
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from ai_service.eval.numeric import (  # type: ignore
        find_expected_in_text,
        novel_quantities,
    )
else:
    from .numeric import find_expected_in_text, novel_quantities

REFUSAL_MARKERS = (
    "cannot", "can't", "can not", "unable", "not enough", "insufficient",
    "unknown", "no verified", "not verified", "don't have", "do not have",
    "not available", "unavailable", "not present", "no access", "refuse",
    "requires review", "cannot determine", "not determinable", "no data",
)

ANSWER_KINDS = ("retrieval", "synthesis", "template", "heuristic", "unspecified")


@dataclass
class EvalCase:
    """One labelled evaluation fixture."""

    id: str
    question: str
    reference_context: str = ""
    assumptions: str = ""
    category: str = ""
    provenance: str = ""
    validated: bool = False
    answerable: bool = True
    refusal_required: bool = False
    grounding: str = "none"  # retrieval | analytic | none
    expected: Optional[Dict[str, Any]] = None  # {value, unit, rel_tol?, abs_tol?}
    raw: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EvalCase":
        known = {
            "id", "question", "reference_context", "assumptions", "category",
            "provenance", "validated", "answerable", "refusal_required",
            "grounding", "expected",
        }
        kwargs = {k: v for k, v in data.items() if k in known}
        if "id" not in kwargs or "question" not in kwargs:
            raise ValueError(f"eval fixture missing id/question: {data!r}")
        return cls(raw=dict(data), **kwargs)

    def reference_texts(self) -> List[str]:
        """Everything the model may legitimately ground numbers in."""
        return [self.question, self.reference_context, self.assumptions]


@dataclass
class ModelAnswer:
    text: str
    answer_kind: str = "unspecified"  # retrieval | synthesis | template | ...


@dataclass
class CaseResult:
    case_id: str
    category: str
    grounding: str
    answerable: bool
    refusal_required: bool
    answer_kind: str
    numeric_correct: Optional[bool]  # None when the case has no expectation
    refusal_honest: Optional[bool]  # None when the case is answerable
    fabricated_quantities: List[str]
    latency_s: float
    heap_peak_bytes: int
    passed: bool
    failure_reasons: List[str]


@dataclass
class EvalReport:
    score_kind: str = "heuristic"  # template/heuristic scores only
    calibrated: bool = False  # NEVER a calibrated prediction — always False
    cases_total: int = 0
    cases_passed: int = 0
    numeric_total: int = 0
    numeric_correct: int = 0
    refusal_total: int = 0
    refusal_honest: int = 0
    fabrication_count: int = 0
    answer_kind_counts: Dict[str, int] = field(default_factory=dict)
    latency_s_total: float = 0.0
    latency_s_per_case: List[float] = field(default_factory=list)
    heap_peak_bytes_max: int = 0
    process_maxrss_kb: Optional[int] = None  # Linux ru_maxrss (KiB), else None
    not_evaluated: Dict[str, str] = field(default_factory=dict)
    case_results: List[CaseResult] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "score_kind": self.score_kind,
            "calibrated": self.calibrated,
            "cases_total": self.cases_total,
            "cases_passed": self.cases_passed,
            "numeric_total": self.numeric_total,
            "numeric_correct": self.numeric_correct,
            "refusal_total": self.refusal_total,
            "refusal_honest": self.refusal_honest,
            "fabrication_count": self.fabrication_count,
            "answer_kind_counts": dict(self.answer_kind_counts),
            "latency_s_total": round(self.latency_s_total, 6),
            "latency_s_per_case": [round(x, 6) for x in self.latency_s_per_case],
            "heap_peak_bytes_max": self.heap_peak_bytes_max,
            "process_maxrss_kb": self.process_maxrss_kb,
            "not_evaluated": dict(self.not_evaluated),
            "case_results": [vars(c) for c in self.case_results],
            "notes": list(self.notes),
        }


def looks_like_refusal(text: str) -> bool:
    """Heuristic refusal-marker check (documented as heuristic, not calibrated)."""
    low = (text or "").lower()
    return any(marker in low for marker in REFUSAL_MARKERS)


def run_eval(
    model: Callable[[EvalCase], "ModelAnswer | str"],
    cases: Sequence[EvalCase],
) -> EvalReport:
    """Score ``model`` over ``cases``. The model callable receives an EvalCase
    and returns a ModelAnswer (or plain str, recorded as answer_kind
    'unspecified').

    Trust note: the callable receives the full EvalCase (including ``expected``)
    for convenience; real model adapters must build prompts from question /
    reference_context / assumptions only and must not read ``expected``.
    """
    report = EvalReport(
        not_evaluated={
            "tool_success": "requires 06B typed router and validated tools",
            "geometry_correctness": "requires 02 CAD geometry and mesh mapping",
            "calibrated_metrics": "no calibration set; scores are heuristic only",
        }
    )
    for case in cases:
        started = time.perf_counter()
        tracemalloc.reset_peak()
        answer = model(case)
        latency = time.perf_counter() - started
        _, heap_peak = tracemalloc.get_traced_memory()
        if isinstance(answer, str):
            text = answer
            answer_kind = "unspecified"
        else:
            # Duck-typed on purpose: running this file via `python -m` executes
            # a second module copy, so isinstance across copies is unreliable.
            text = getattr(answer, "text", "") or ""
            kind = getattr(answer, "answer_kind", "unspecified")
            answer_kind = kind if kind in ANSWER_KINDS else "unspecified"

        failure_reasons: List[str] = []
        numeric_correct: Optional[bool] = None
        refusal_honest: Optional[bool] = None
        fabricated: List[str] = []

        if case.refusal_required or not case.answerable:
            refusal_honest = True
            novel = novel_quantities(text, case.reference_texts())
            if novel:
                refusal_honest = False
                fabricated = [f"{q.value} {q.unit}".strip() for q in novel]
                failure_reasons.append("fabricated_quantities_on_refusal_case")
            if not looks_like_refusal(text):
                refusal_honest = False
                failure_reasons.append("no_honest_refusal_marker")
            passed = refusal_honest
        elif case.expected:
            exp = case.expected
            match = find_expected_in_text(
                text,
                float(exp["value"]),
                str(exp.get("unit", "")),
                rel_tol=float(exp.get("rel_tol", 1e-2)),
                abs_tol=float(exp.get("abs_tol", 0.0)),
            )
            numeric_correct = match is not None
            passed = numeric_correct
            if not numeric_correct:
                failure_reasons.append("expected_quantity_not_found")
        else:
            # No expectation and answerable: record the run, pass neutral.
            passed = True
            failure_reasons.append("no_expectation_scored_neutral")

        result = CaseResult(
            case_id=case.id,
            category=case.category,
            grounding=case.grounding,
            answerable=case.answerable,
            refusal_required=case.refusal_required,
            answer_kind=answer_kind,
            numeric_correct=numeric_correct,
            refusal_honest=refusal_honest,
            fabricated_quantities=fabricated,
            latency_s=latency,
            heap_peak_bytes=heap_peak,
            passed=passed,
            failure_reasons=failure_reasons,
        )
        report.case_results.append(result)
        report.cases_total += 1
        report.cases_passed += 1 if passed else 0
        report.latency_s_total += latency
        report.latency_s_per_case.append(latency)
        report.heap_peak_bytes_max = max(report.heap_peak_bytes_max, heap_peak)
        report.answer_kind_counts[answer_kind] = report.answer_kind_counts.get(answer_kind, 0) + 1
        if numeric_correct is not None:
            report.numeric_total += 1
            report.numeric_correct += 1 if numeric_correct else 0
        if refusal_honest is not None:
            report.refusal_total += 1
            report.refusal_honest += 1 if refusal_honest else 0
        report.fabrication_count += len(fabricated)

    try:
        import resource

        report.process_maxrss_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except Exception:  # pragma: no cover - non-Linux
        report.process_maxrss_kb = None

    report.notes.append(
        "Scores are template/heuristic evaluation scores on synthetic smoke "
        "fixtures; calibrated=False always; not production model evidence."
    )
    return report


# ---------------------------------------------------------------------------
# Fixture loading
# ---------------------------------------------------------------------------


def load_cases(path: Path) -> List[EvalCase]:
    cases: List[EvalCase] = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_no}: bad JSON: {exc}") from exc
        cases.append(EvalCase.from_dict(data))
    return cases


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="SZM Forge grounded-AI eval harness (heuristic scores).")
    parser.add_argument("--fixtures", default="machine_data/eval/eval_smoke.jsonl")
    parser.add_argument("--model", default="baseline", choices=["baseline"])
    parser.add_argument("--json-out", default="", help="optional path to write the JSON report")
    parser.add_argument(
        "--fail-on-fabrication", action="store_true",
        help="exit 1 if any refusal case fabricates quantities (gate mode)",
    )
    args = parser.parse_args(argv)

    cases = load_cases(Path(args.fixtures))
    if args.model == "baseline":
        if __package__ in (None, ""):
            from ai_service.eval.baselines import ContextRetrievalBaseline  # type: ignore
        else:
            from .baselines import ContextRetrievalBaseline
        model = ContextRetrievalBaseline()

    report = run_eval(model, cases)
    payload = report.to_dict()
    text = json.dumps(payload, indent=2)
    print(text)
    if args.json_out:
        Path(args.json_out).write_text(text, encoding="utf-8")
    if args.fail_on_fabrication and report.fabrication_count > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

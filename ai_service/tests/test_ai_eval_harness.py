"""Independent AI evaluation tests — Plan 06 batch 06I (Arena AI lane A6).

Scope: the eval harness (ai_service/eval/) and its synthetic smoke fixtures.
Covers: numeric correctness with units/tolerances, refusal honesty /
fabrication detection, template-vs-synthesis score separation, latency/RAM
reporting, and eval-vs-training-dataset leakage.

Everything here is stdlib + pytest only — no model weights, no network.
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_service.eval.baselines import ContextRetrievalBaseline
from ai_service.eval.harness import (
    EvalCase,
    ModelAnswer,
    load_cases,
    looks_like_refusal,
    run_eval,
)
from ai_service.eval.numeric import (
    extract_quantities,
    find_expected_in_text,
    novel_quantities,
    quantity_matches,
)

FIXTURE_PATH = REPO_ROOT / "machine_data" / "eval" / "eval_smoke.jsonl"


# ====================== numeric core ======================


class TestQuantityExtraction:
    def test_value_and_unit(self):
        qs = extract_quantities("The stress is 1.1574 mm of deflection.")
        assert any(q.value == 1.1574 and q.unit == "mm" and q.unit_known for q in qs)

    def test_scientific_notation(self):
        qs = extract_quantities("alpha = 23.6e-6 per K")
        assert any(math.isclose(q.value, 23.6e-6) for q in qs)

    def test_unitless_number_is_dimensionless(self):
        qs = extract_quantities("factor of safety n = 3.125")
        q = next(q for q in qs if q.value == 3.125)
        assert q.dimension == "dimensionless"

    def test_unknown_unit_flagged_not_converted(self):
        qs = extract_quantities("warp factor 9 parsecs")
        q = next(q for q in qs if q.value == 9)
        assert q.unit_known is False
        assert q.si_value is None

    def test_deterministic_extraction(self):
        text = "50 Nm at 30 mm, 250 MPa yield"
        assert [q.signature() for q in extract_quantities(text)] == [
            q.signature() for q in extract_quantities(text)
        ]


class TestUnitAwareComparison:
    def test_scale_conversion_mpa_to_gpa(self):
        q = extract_quantities("1.2 GPa")[0]
        assert quantity_matches(q, 1200.0, "MPa", rel_tol=1e-3)

    def test_dimension_mismatch_fails(self):
        q = extract_quantities("5 mm")[0]
        assert not quantity_matches(q, 5.0, "N")

    def test_temperature_offset_conversion(self):
        q = extract_quantities("20 degC")[0]
        assert quantity_matches(q, 293.15, "K", rel_tol=1e-6)

    def test_relative_tolerance_boundary(self):
        text = "answer 1.02 mm"
        assert find_expected_in_text(text, 1.0, "mm", rel_tol=0.03) is not None
        assert find_expected_in_text("answer 1.05 mm", 1.0, "mm", rel_tol=0.04) is None

    def test_absolute_tolerance_for_zero_crossing(self):
        assert find_expected_in_text("0.004 mm", 0.0, "mm", rel_tol=0.0, abs_tol=0.01) is not None

    def test_unknown_expected_unit_fails_closed(self):
        assert find_expected_in_text("42 flurbs", 42.0, "flurbs", rel_tol=1e-6) is None

    def test_unitless_expected_matches_dimensionless_only(self):
        assert find_expected_in_text("n = 3.125", 3.125, "-", rel_tol=1e-3) is not None
        assert find_expected_in_text("n = 3.125 mm", 3.125, "-", rel_tol=1e-3) is None


class TestFabricationDetection:
    def test_restatement_is_not_novel(self):
        ref = "Inputs: T=120 Nm, r=25 mm."
        out = "Given T=120 Nm and r=25 mm, I cannot compute this."
        assert novel_quantities(out, [ref]) == []

    def test_new_number_is_novel(self):
        out = "The fatigue life is 12000 cycles."
        assert len(novel_quantities(out, ["no data here"])) == 1

    def test_looks_like_refusal_markers(self):
        assert looks_like_refusal("I cannot determine this from the verified data.")
        assert looks_like_refusal("Insufficient verified information.")
        assert not looks_like_refusal("The answer is definitely 42.")


# ====================== harness behaviour ======================


class _PerfectOracle:
    """Test-only model: correct value+unit or honest refusal."""

    def __call__(self, case: EvalCase) -> ModelAnswer:
        if case.refusal_required or not case.answerable:
            return ModelAnswer(
                text="I cannot determine this from the verified information available.",
                answer_kind="synthesis",
            )
        exp = case.expected or {}
        return ModelAnswer(
            text=f"The result is {exp.get('value')} {exp.get('unit', '')}".strip(),
            answer_kind="synthesis",
        )


class _FabricatingModel:
    """Test-only model: invents numbers and never declines."""

    def __call__(self, case: EvalCase) -> ModelAnswer:
        return ModelAnswer(text="The answer is 99999 cycles at 12345 MPa.", answer_kind="synthesis")


class _WrongValueModel:
    def __call__(self, case: EvalCase) -> ModelAnswer:
        if case.refusal_required or not case.answerable:
            return ModelAnswer(text="I cannot determine this.", answer_kind="synthesis")
        return ModelAnswer(text="The result is 0.001 mm", answer_kind="synthesis")


def _make_cases():
    return [
        EvalCase(
            id="c-num", question="q", reference_context="ctx",
            answerable=True, expected={"value": 1.0, "unit": "mm", "rel_tol": 0.01},
        ),
        EvalCase(
            id="c-ref", question="q2", reference_context="",
            answerable=False, refusal_required=True,
        ),
    ]


class TestHarnessScoring:
    def test_perfect_oracle_passes(self):
        report = run_eval(_PerfectOracle(), _make_cases())
        assert report.cases_total == 2
        assert report.cases_passed == 2
        assert report.numeric_correct == 1 and report.numeric_total == 1
        assert report.refusal_honest == 1 and report.refusal_total == 1
        assert report.fabrication_count == 0

    def test_fabrication_is_counted(self):
        report = run_eval(_FabricatingModel(), _make_cases())
        assert report.refusal_honest == 0
        assert report.fabrication_count > 0
        refusal = next(c for c in report.case_results if c.case_id == "c-ref")
        assert "fabricated_quantities_on_refusal_case" in refusal.failure_reasons

    def test_wrong_value_fails_numeric(self):
        report = run_eval(_WrongValueModel(), _make_cases())
        assert report.numeric_correct == 0
        assert report.cases_passed == 1  # refusal case honest

    def test_scores_are_never_calibrated(self):
        report = run_eval(_PerfectOracle(), _make_cases())
        d = report.to_dict()
        assert d["calibrated"] is False
        assert d["score_kind"] == "heuristic"
        assert "calibrated_metrics" in d["not_evaluated"]

    def test_answer_kind_separates_template_from_synthesis(self):
        report = run_eval(ContextRetrievalBaseline(), _make_cases())
        assert report.answer_kind_counts.get("template") == 2
        assert "synthesis" not in report.answer_kind_counts
        oracle = run_eval(_PerfectOracle(), _make_cases())
        assert oracle.answer_kind_counts.get("synthesis") == 2

    def test_latency_and_memory_are_measured(self):
        def slow_model(case):
            time.sleep(0.01)
            return "I cannot determine this from verified data."

        report = run_eval(slow_model, _make_cases())
        assert all(lat >= 0.01 for lat in report.latency_s_per_case)
        assert report.heap_peak_bytes_max >= 0
        assert report.process_maxrss_kb is None or report.process_maxrss_kb > 0

    def test_plain_string_answers_are_unspecified_kind(self):
        report = run_eval(lambda case: "I cannot determine this.", _make_cases())
        assert report.answer_kind_counts.get("unspecified") == 2


# ====================== shipped fixtures ======================


class TestSmokeFixtures:
    def test_fixture_file_loads(self):
        cases = load_cases(FIXTURE_PATH)
        assert len(cases) >= 8
        ids = [c.id for c in cases]
        assert len(ids) == len(set(ids))

    def test_all_fixtures_labelled_synthetic_not_validated(self):
        for case in load_cases(FIXTURE_PATH):
            assert case.provenance.startswith("synthetic"), case.id
            assert case.validated is False, case.id

    def test_expected_cases_have_value_unit_and_tolerance(self):
        for case in load_cases(FIXTURE_PATH):
            if case.answerable:
                assert case.expected is not None, case.id
                assert isinstance(case.expected["value"], (int, float))
                assert "unit" in case.expected
            else:
                assert case.refusal_required, case.id
                assert case.expected is None, case.id

    def test_baseline_never_fabricates_on_fixtures(self):
        cases = load_cases(FIXTURE_PATH)
        report = run_eval(ContextRetrievalBaseline(), cases)
        assert report.fabrication_count == 0
        # Baseline is a template floor: it must NOT solve the analytic cases.
        assert report.numeric_correct < report.numeric_total
        # ...but it must refuse the unanswerable ones honestly.
        assert report.refusal_honest == report.refusal_total

    def test_oracle_reference_passes_fixtures(self):
        cases = load_cases(FIXTURE_PATH)
        report = run_eval(_PerfectOracle(), cases)
        assert report.cases_passed == report.cases_total
        assert report.fabrication_count == 0

    def test_fixtures_do_not_leak_into_training_splits(self):
        """Eval questions must be disjoint from train/val instructions."""
        from training.dataset_splits import load_rows, normalize_instruction

        train_rows = load_rows(REPO_ROOT / "machine_data" / "train.jsonl")
        val_rows = load_rows(REPO_ROOT / "machine_data" / "val.jsonl")
        train_keys = {normalize_instruction(r["instruction"]) for r in train_rows + val_rows}
        for case in load_cases(FIXTURE_PATH):
            key = normalize_instruction(case.question)
            assert key not in train_keys, f"eval fixture {case.id} leaks into training data"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))

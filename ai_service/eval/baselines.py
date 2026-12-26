"""Deterministic baseline answerers for the grounded-AI eval harness.

These are explicitly TEMPLATE/HEURISTIC baselines — NOT calibrated models and
NOT model synthesis. They exist so evaluation runs can always compare a real
model against a reproducible floor (Plan 06 / 06C: "compare baseline"), and so
the harness can demonstrate that template answers are recorded separately from
retrieval and synthesis answers.
"""

from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):  # direct script execution
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from ai_service.eval.harness import EvalCase, ModelAnswer  # type: ignore
    from ai_service.eval.numeric import extract_quantities  # type: ignore
else:
    from .harness import EvalCase, ModelAnswer
    from .numeric import extract_quantities


class ContextRetrievalBaseline:
    """Restates quantities found in the reference context; refuses honestly.

    Behaviour contract (deterministic, no model weights, no network):
    - If the case requires a refusal (or the context carries no quantities),
      answer with an explicit honest refusal and NO numbers of its own.
    - Otherwise, restate the grounded quantities verbatim from the context.
      This is a retrieval/template answer: it can only be accidentally correct
      on analytic questions, which is exactly the floor a real model must beat.
    """

    answer_kind = "template"

    def __call__(self, case: EvalCase) -> ModelAnswer:
        grounded = []
        for text in (case.reference_context, case.assumptions):
            for q in extract_quantities(text or ""):
                grounded.append(text[q.span[0]:q.span[1]])
        if case.refusal_required or not case.answerable or not grounded:
            return ModelAnswer(
                text=(
                    "I cannot determine this from the verified information "
                    "provided. No verified data is available in the reference "
                    "context, so an answer would require review of external "
                    "sources."
                ),
                answer_kind=self.answer_kind,
            )
        joined = "; ".join(dict.fromkeys(grounded))  # dedupe, keep order
        return ModelAnswer(
            text=f"Based on the retrieved context: {joined}.",
            answer_kind=self.answer_kind,
        )

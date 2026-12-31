"""Explicit unavailable boundary for the legacy AI benchmark.

A benchmark is evidence only when it executes a validated model against a
recorded task set. The old dummy-episode implementation measured placeholder
work and presented it as a reasoning score.
"""

from typing import Any, Dict


BENCHMARK_UNAVAILABLE_DETAIL = (
    "AI evolution benchmark is unavailable: no validated reasoning provider "
    "or recorded benchmark task set is configured."
)


class AIBenchmarker:
    """Do not manufacture benchmark runs, timings, or scores."""

    @staticmethod
    def run_benchmark(training_loop, num_runs: int = 3) -> Dict[str, Any]:
        # Keep the legacy signature for callers, but do not invoke the training
        # loop or report a zero/placeholder benchmark as evidence.
        del training_loop, num_runs
        return {
            "status": "unavailable",
            "error": BENCHMARK_UNAVAILABLE_DETAIL,
            "runs": None,
            "success_rate": None,
            "average_time_seconds": None,
            "benchmark_score": None,
            "confidence": None,
            "confidence_status": "unavailable — no validated benchmark result",
        }

"""Time 1,000 profile predictions including reduced model setup. Never gate replay on timing."""

from statistics import median
from time import perf_counter
import json

import numpy as np

from .run import (
    A,
    AMBIENT,
    K,
    L,
    N,
    P,
    RISE,
    SOLVER,
    create_default_registry,
    fit,
    inputs,
    require,
    verify_install,
)


def direct():
    distance = L - np.linspace(0, L, N + 1)

    def solve(h):
        m = (h * P / (K * A)) ** 0.5
        return AMBIENT + RISE * np.cosh(m * distance) / np.cosh(m * L)

    return solve


def full():
    reg = create_default_registry()

    def solve(h):
        return (
            reg.solve_sync(SOLVER, inputs(h), source_revision=f"bench-{h}")
            .fields["temperature_profile"]
            .values
        )

    return solve


def benchmark():
    verify_install()
    queries = [5 + (i + 0.5) * 80 / 1000 for i in range(1000)]
    methods = {"analytic": direct, "four_modes": lambda: fit(4), "registry": full}
    samples = {key: [] for key in methods}
    for offset in range(3):
        keys = list(methods)
        results = {}
        for key in keys[offset:] + keys[:offset]:
            start = perf_counter()
            predict = methods[key]()
            results[key] = np.asarray([predict(h) for h in queries])
            samples[key].append((perf_counter() - start) * 1000)
        for key in ["registry", "four_modes"]:
            require(
                np.max(np.abs(results[key] - results["analytic"])) < 0.1,
                f"{key} benchmark temperature error",
            )
    return {key: {"median_ms": median(times), "runs_ms": times} for key, times in samples.items()}


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2, allow_nan=False))

# Four offline controls for technology decisions

[Task index](../TECHNOLOGIES.md) · [Probe source](../../reports/ops-technology-research/probe.py) · [Research base](https://github.com/Enigmaticzain/szm_forge/tree/6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd)

Run from the root of a trusted checkout containing this change. The probe uses Python's standard library and the existing Forge calculation modules. It does not read personal projects, download weights, install packages or start a service. It exits with an error for failed checks. A Python build without SQLite FTS5 explicitly skips that control.

```sh
python3 -B docs/reports/ops-technology-research/probe.py
```

**Observed 20 December 2026.** Python 3.12.16 on Debian 13, SQLite 3.55.0. Source files for the affected paths were fetched at the recorded base and checked against their Git blob IDs. Direct Git transport failed certificate verification. This run covers the calculation functions and synthetic controls only. It establishes no UI, installed-device, real-world accuracy or AI speed claim.

```text
slots fixed=10240 dynamic=5760 saved=43.75%
shared families row=5 grouped=0
SQLite 3.55.0 top row=1 scoped=2 absent=none
input torque=1.0 N m output speed=-50.0 rad/s loss=10.0 W
input torque=3.0 N m output speed=-50.0 rad/s loss=30.0 W
contradictory gear ratio rejected
thermal grid=257 bisection=9 h=87 W/(m^2 K)
T[86]=350.237648 K T[87]=349.908122 K
max error=0.000972585 K max imbalance=1.97609e-10 W
unreachable target and unanchored state rejected
```

## Padding and split hygiene

Use 40 synthetic token lengths, repeating 32 through 256 in steps of 32 five times. A fixed width of 256 allocates 10,240 positions. At microbatch one, dynamic padding needs 5,760. It removes 4,480 positions, **43.75%** of this artificial batch. The new count still includes input tokens. Masked labels, attention cost, shape-dependent compiler overhead, optimizer and data loading affect wall time. For the actual corpus record token length percentiles, truncated answers, useful label count and measured time. Treat a longer or more uniform dataset as a separate experiment.

Separately, split 40 synthetic rows from ten families with four variants each. The seeded 32/8 row split shares five families. Holding out two complete families shares zero. This demonstrates a possible leak, without claiming one in a real dataset. The seed fixes this Python shuffle. Another library can generate a different split. Repeat using actual source and lineage identifiers before fitting.

## Retrieval eligibility

An in-memory FTS5 fixture contains a stale pitch for bolt A, its current pitch and another bolt's pitch. Repeating the word “pitch” on the stale record makes the unfiltered first hit wrong. Constraining the part and revision inside the query returns row 2, and requesting a missing revision returns no row. This is a three-record ranking control. Production access checks must happen before retrieval and must include project and identity. No live database or existing Forge search quality was evaluated.

## Gearbox ambiguity

The existing [analytic gear calculation](../../../ai_service/solvers/mechanics.py) receives one external pair, 20 and 40 teeth, an imposed input speed of 100 rad/s and **assumed** efficiency 0.9. The independent checks are −100 × 20/40 = −50 rad/s and loss = input torque × 100 × (1 − 0.9). Both cases share visible shaft speeds. A contradictory ratio of 3 is refused. This checks identifiability from motion under the stated assumptions. No camera, actual gearbox, measured loss or learned model was involved.

## Thermal threshold

Use the [steady fin function](../../../ai_service/solvers/thermal.py) at 100 elements with length 0.1 m, area 0.0001 m², perimeter 0.04 m, conductivity 200 W/(m·K), zero generation, base 400 K, ambient 300 K and insulated tip. Find the smallest integer side convection coefficient **h** from 0 to 256 W/(m²·K) for which the tip is at most 350 K.

For this constant-property fixture the independent continuous solution in SI is **T_tip = 300 + 100 / cosh(√(0.02 h))**. Its decrease with h justifies the ordered search. The first integer satisfying the condition is the ceiling of acosh(2)² / 0.02, which is 87. This case also admits the direct formula. The numerical exercise tests a search policy for situations where a monotonic response is known but a closed form is unavailable.

| Method | Solver calls to select h | Result |
|---|---:|---:|
| Complete reference sweep | 257 | 87 |
| Binary search, upper endpoint checked first | 9 | 87 |
| Analytic control | 0 | 87 |

The experiment actually ran both methods plus negative controls. Counts describe each selection strategy in isolation. A sequential scan stopping at the first acceptable value would use 88 calls. No elapsed-time ratio follows from these counts. The full sweep also checks monotonicity and accuracy, which the shortcut alone cannot establish.

The 0.002 K comparison tolerance is deliberately much smaller than either neighboring margin to 350 K. The absolute imbalance guard of 10⁻⁸ W checks numerical bookkeeping at this fixture's scale in addition to the solver's own convergence test. Neither is a general physical tolerance. An unreachable 290 K target must return no solution, and a completely unanchored steady state must raise the singular-system error. Never apply the search to nonmonotone resonance, phase transitions or contact changes without a new argument.

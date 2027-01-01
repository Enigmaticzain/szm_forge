---
name: transient-restart
description: Verify a discontinuous trajectory, localize an event, and audit restart state before accepting time integration results.
---

# SKL-0018 · Restart a transient at an event

Use a private process and the reviewed replay environment. Record the solver revision, step policy, state units, jump direction, event ID and pre/post sample convention before comparing methods. Read the pinned solve_ivp and DOP853 record with `python -B docs/engineering/research/library.py show SRC-0202`. Check upstream terms before reuse. This example calls the existing Forge RK4 stepper. It follows an analytical solution independently of SciPy.

## Worked reset

Decay a dimensionless quantity from 1 at a rate of 1/s for one second. Multiply it by 0.5 exactly once at 0.5 s. Advance on a 0.1 s grid ending the pre-event segment exactly at the jump. The exact state after the reset is exp(−0.5)/2. Restart with this value and discard derivative history that crosses the jump.

From the repository root run

```sh
python -B -m docs.engineering.research.trials.revalidate EXP-0281
python -B -m docs.engineering.research.trials.revalidate EXP-0299
python -B -m docs.engineering.research.trials.revalidate EXP-0291
python -B -m docs.engineering.research.trials.revalidate EXP-0283
```

Require one jump and terminal error below 2e−7 relative to the **absolute** reference 0.183939720586, using absolute difference. The adaptive example saves at 0.4 s with the jump still pending. Reopen through JSON, compare accepted time grids and verify zero terminal difference. A changed decay coefficient must invalidate the checkpoint. If it survives, capture the old state, mark the trajectory stale and rerun from the input revision.

A pulse from 12 to 17 ms at 100 m/s² gives 0.5 m/s. Sampling acceleration only at 10 ms boundaries loses the pulse. Insert both edges before taking another step. For a decay rate of 1000/s at step 0.01 s, forward Euler amplifies the state by −9. Backward Euler gives 1/11. Stable decay alone cannot establish timing accuracy. Refine the time grid at common instants and report the error and work together.

Save the input hashes, solver version, rejected steps, event sequence, comparison tolerance and peak allocation scope with each run. Checkpoint recovery on this small scalar system does not establish multibody event ordering or field accuracy.

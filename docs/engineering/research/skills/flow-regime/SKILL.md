---
name: flow-regime
description: Check flow regime, Darcy factor and pressure loss for a straight circular pipe, including the transition policy and a rough-pipe cross-check.
---

# SKL-0005 · Check a pipe pressure loss

## Purpose and limits

Use this skill to compare a pressure-drop implementation or diagnose differences between friction correlations. Restrict it to steady, fully developed, incompressible Newtonian flow in a uniform circular pipe. Do not apply it to entrance losses, bends, pressure-driven phase changes, compressible jets or a hydraulic safety rating.

## Prerequisites and sources

Use Git, the [Python 3.12 replay environment](../../README.md), pytest and SciPy. Run at repository root. Read the [Forge regime policy](../../../../../ai_service/solvers/fluids.py), [EXP-0009](../../registry/experiments.json) and [SRC-0204](../../registry/numerics.json). The [upstream friction dispatcher](https://github.com/CalebBell/fluids/blob/7737f7051109d4de62cfccfc38af37a9214c3103/fluids/friction.py#L2096) uses a different laminar threshold. The commands below require no external fluids package.

## Workflow

1. Capture pipe revision, straight developed length L, inside diameter D, absolute roughness ε, flow Q, fluid state and material-property sources. Require positive finite geometry, viscosity, density and flow. For the control assume L = 1 m, D = 0.01 m, ε = 0, dynamic viscosity μ = 0.001 Pa·s and density ρ = 1000 kg/m³.
2. Choose Re = 1000. Set Q = Re π D μ/(4ρ) = 7.853981633974483 × 10⁻⁶ m³/s. Verify mean speed v = 4Q/(πD²) = 0.1 m/s. The Darcy factor is 64/Re = 0.064. Then Δp = f(L/D)ρv²/2 = 32 Pa. The independent laminar form 128μLQ/(πD⁴) gives the same loss.
3. Run the replay. Import SciPy explicitly because the test permits skipping its root comparison if absent.

```sh
python -B -m docs.engineering.research.pilots EXP-0009
python -B -c 'from scipy.optimize import brentq'
PYTHONPATH=ai_service python -B -m pytest -q -p no:cacheprovider ai_service/tests/test_plan04_solvers.py::test_pipe_pressure_loss_regimes_and_brentq_crosscheck
```

4. In an adapter, preserve `fluids.pipe.darcy_weisbach` inputs, SI units, `flow_regime`, correlation, warnings and convergence diagnostics. Compare only like regimes and methods. Forge uses laminar flow below 2300, rejects 2300 through 4000 by default and can use smooth-pipe Blasius above transition. The pinned fluids dispatcher switches at 2040. Record Re = 2100 as a policy mismatch. Keep any explicitly interpolated estimate marked approximate.

## Acceptance and negative tests

Require `drop_Pa` within 10⁻¹⁰ Pa of 32, `negative_passed` for rejected Re = 3000, and one pytest pass including the rough-pipe Brent comparison at 10⁻¹² relative tolerance. For a separate correlation comparison at Re = 100000 and ε/D = 0.0001, [the upstream test](https://github.com/CalebBell/fluids/blob/7737f7051109d4de62cfccfc38af37a9214c3103/tests/test_friction.py#L174) gives a Darcy factor of 0.01851386607747165. Require 10⁻¹² absolute agreement only for the matching Colebrook calculation.

## Common mistakes and recovery

A Fanning factor is one quarter of the Darcy factor. A diameter entered in mm as m alters both Re and the fourth-power term. Recover by recomputing area, Q, Re and relative roughness from the original dimensional inputs. Restore the default transition policy and compare a single regime before testing the entire network.

## Required evidence

Return commit and hashes, assumed or measured fluid state, SI conversions, Re, correlation, factor convention, expected and observed loss, residual and error, transition rejection, SciPy availability and exact test status. A small algebraic residual cannot establish physical accuracy.

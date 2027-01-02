# Time integration, sections and hydraulic checks

The [case list](cases.json) holds the actual inputs, [methods](algorithms.json), units, absolute tolerances, negative controls and numerical references. Use the [restart skill](../../skills/transient-restart/SKILL.md) and [runner](run.py) with the isolated research environment. Each W24 case has a separate experiment, EXP-0281 through EXP-0300 in order. Gates cover acceptance and time advancement, discontinuities, stability versus accuracy, phase, history, projections, convergence and checkpoint replay.

| Additional case | Observation | Decision boundary |
| --- | --- | --- |
| W14-07 · EXP-0301 | RK4 resolves exp(−2) over 40 steps. A step with hλ=4 amplifies the solution. | Scalar decay only. |
| W15-05 · EXP-0302 | Static balance of a 2 m simply supported span at 600 N/m gives two 600 N supports and 300 N·m peak bending. | Do not substitute the cantilever solution. A point-force unit fails preflight. |
| W15-06 · EXP-0303 | 200 N·m on a 20 × 40 mm rectangular section gives extreme stresses ±37.5 MPa. | Rotate the section and the second moment changes by a factor of four. Keep this check separate from convergence of a sampled field. |
| W18-04 · EXP-0304 | Bisection of the Colebrook residual at Re 100000 and relative roughness 0.001 gives Darcy factor 0.02217453594. | Preserve a laminar branch. Reject using the smooth fit as the reference for rough flow. |

Thirteen cases call Forge numerical routines as isolated comparisons. Other entries are independent scalar controls. For example EXP-0292 evaluates the tangent projector with Forge matvec and tests it twice. At (3,4) m with velocity (1,0) m/s, constrained length 2 m gives (1.2,1.6) m and velocity (0.64,−0.48) m/s. The remaining radial component must vanish. Zero length cannot define the projection. This calculation uses the Euclidean metric and provides no evidence for coupled constraints with a nonuniform mass matrix.

These fixtures test bounded numerical behavior. They do not qualify a general time integrator, a structural design, or any installed machine.

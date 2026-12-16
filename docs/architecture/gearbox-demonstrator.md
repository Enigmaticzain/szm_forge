# Gearbox demonstrator evidence

## Integrated slice

The existing React application opens the study under **Creation Modules → Mechanical**. The study accepts input speed in RPM, input torque in N·m, assumed overall efficiency, and an integer tooth count for G4. G4 retains the existing module of 4 mm and the second-stage shaft spacing follows the pitch radii. The study uses the existing five-gear, three-shaft model and SVG viewer.

A change to the operating point updates speed, direction, input and output power, ideal torque, and output torque at the assumed efficiency. Invalid values remove the results. The viewer uses the same train and operating speed. Its playback starts paused, caps SVG updates at 24 Hz, and responds to reduced-motion settings. The tooth outlines and shaft layout are schematic. The study inputs are held in the mounted workspace.

## MEC-01 benchmark

The versioned test fixture is `new ui/tests/fixtures/mec-01-gearbox.v1.json`. Default stages are 20 → 40 teeth and 16 → 48 teeth, with a shared intermediate shaft and two external meshes. Independent evaluation using Python's rational arithmetic for the ratio and angular velocity in radians per second gave these values.

| Quantity | Expected |
| --- | ---: |
| Input speed | 1440 RPM |
| Input torque | 10 N·m |
| Assumed efficiency | 95% |
| Reduction | 6:1 |
| Output speed | 240 RPM |
| Output direction | Same as input |
| Input power | 1507.9644737231006 W |
| Ideal output torque | 60 N·m |
| Output torque at assumed efficiency | 57 N·m |
| Output power at assumed efficiency | 1432.5662500369456 W |

The arithmetic test compares the calculated outputs at 1e-9 relative tolerance. It also exercises a single reversing mesh, a 32-tooth G4, ideal power balance, zero speed, and invalid inputs. The browser scenario exercises input editing, keyboard selection, schematic playback, invalid input and reset. Engineering evidence covers steady-state arithmetic and external-mesh direction. Contact, efficiency measurement, clearance, material strength, and thermal behavior need independent validation.

## Dependencies and boundaries

| State | Work |
| --- | --- |
| Complete for this slice | Analytic operating-point fixture and live Mechanical workspace integration. The normal frontend unit suite discovers the fixture. |
| Partial | Motion shows the tooth-count kinematics of the illustrative train. Mechanical assembly or physical solver integration still needs stable entities, joints and constraints. |
| Awaiting Plan 00 | Supported release entry-point verification and required CI policy. This branch uses the existing Vite route and leaves release configuration to Plan 00. |
| Awaiting Plan 01 | Save/reopen as an engineering project. The inspected Plan 01 v1 snapshot has no typed gearbox operating case or result provenance. This slice uses a benchmark fixture and existing model within the existing application. |
| Awaiting Plans 02 and 03 | Editable B-rep gears, shafts and housing, canonical mates, part provenance, physical clearances and a BOM from assembled geometry. |
| Awaiting Plan 04 | Structural cases, solver and convergence evidence. |
| Unverified | Native packaged workflow, CAD export round trip, manufacturing readiness, and AI-assisted review. |

The baseline was `659683126` and the roadmap was reviewed at `d94375616`. The native mechanical attachments branch `bc5d8b215`, engineering integration branch `75273e1e2`, and local Plan 01 branch `6a27df168` were inspected for reusable implementation or conflicts. No checkout of those branches was changed. Code Review Graph and the named reconstruction/REA skills were unavailable. The repository's anatomy-mechanical-visualization skill guided reuse of the viewer.

## Reproduce

From `new ui`, run `npm test`, `npx tsc --noEmit`, and `npm run build -- --outDir /tmp/szm-plan10-dist`. Run `npm run test:e2e -- gearbox-study.spec.ts` with Playwright Chromium installed. The Cloud run used Node 24.22.3, Chromium 156.0.8078.79, one browser worker, and Vite on port 3012 with an external temporary runner configuration. No backend or heavy solver is required for this slice.

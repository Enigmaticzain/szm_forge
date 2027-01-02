# Two research waves

Three worker agents used separate directories and Python environments on one Linux host. They shared read-only Forge context. The coordinator kept the only writable SQLite database. Each reviewer worked on a different case, read the independently acquired source files as data and used a different numerical or logical check. None of these reviews is a planner decision, permission to redistribute, or a production qualification.

| Case | Worker / reviewer | Result and challenge |
| --- | --- | --- |
| [W03-01](W03-01.json) | catalogue / sigma | Two families with optional fields. A voltage tagged as bore and a bare number failed. |
| [W03-10](W03-10.json) | axes / catalogue | Under free lateral contraction at 90° the coupon gave 10 GPa. Constrained stiffness gave 10.07557 GPa. Skewed unit axes failed. |
| [W03-16](W03-16.json) | sigma / axes | At zero correlation, 800 g with standard uncertainty √356 g. Paired perturbations confirmed the variance. Unknown correlation failed. |
| [W21-03](W21-03.json) | axes / sigma | RK4 coflow effectiveness 0.432332358314 agreed with the analytic limit to 6.81 × 10⁻¹¹. Counterflow 0.5 failed. |
| [W21-04](W21-04.json) | sigma / catalogue | An independent balance found 90 kW, 315 and 345 K outlets, NTU 3 and UA 6 kW/K. Unit effectiveness needs infinite area. |
| [W21-05](W21-05.json) | catalogue / axes | Streamwise integration agreed within 10⁻⁹ of 0.541968991569 with Cmax mixed. Changing to Cmin gives 0.544763712015. |

[First wave trace](trace.json) records four assignments for three cases. The coordinator simulated a loss after reserving lmfit/uncertainties, refused an attempted second reservation and issued W03-16 to a replacement under attempt two. A valid m³ port exposed a missing research unit. One of four submissions failed. The original record passed unchanged after adding m³ to the research unit set. [The regression suite](../checks.py) separately exercises reviewer correction, stale results, source drift and atomic consolidation. The first wave used the checks archived at 951f58ad5. Later rule changes require revalidation on live ledgers. The second wave used the published CLI and referenced SRC-1242 instead of acquiring it three times.

## Measured costs

- The first wave took 389 s from initial issue through consolidation, including development and verification. Three advisories in that interval correspond to 0.46 per minute. The second wave took 115 s for three existing-source comparisons. These short observations are not sustained throughput forecasts.
- First-wave workers made 21 calls, six to the GitHub API and 15 for raw files. All succeeded. Response bodies totaled 722,050 bytes. The coordinator separately made three repository lookups and two verification passes of 21 requests each while adding trusted pin receipts. The second wave used cached proofs and zero worker network calls. Search, external provider checks and hosted CI are outside these figures.
- During the first wave the ledger occupied 2,813,952 bytes and the proof cache 464,946 bytes. Ten repeated offline validations per case had median times of 13.32, 3.25 and 9.97 ms respectively. The three new-source submissions each achieved 100/100 evidence coverage after review. The three manual references each achieved 60/100. Scores use different evidence paths and do not measure material accuracy.
- The [scale test](scale.json) used concurrent clients on separate local connections. All 20 and all 50 received distinct scopes and cases. The 50-client burst took 2.62 s including thread startup and scope checks. These were queue requests, not 50 model sessions. No hosted scheduler was launched.

Use the [operator guide](../README.md) to reproduce the issue and review cycle with new IDs and evidence. The six comparisons stay outside the 108 registered experiments and 50 prototype count.

# W01–W04 · Identity and revision lineage

The [nine experiments](cases.json) use disposable records. Eight exercise Forge boundaries. EXP-0278 reproduces a Python standard library dependency method in isolation. The [methods](algorithms.json) describe the calculations and refusal conditions. See the [worked procedure](../../skills/revision-lineage/SKILL.md) for fault injection, recovery and handoff.

In the [research environment](../../README.md#reproduce-the-comparisons), run from the repository root. Choose the experiment ID for the relevant control.

```sh
python -B -m docs.engineering.research.trials.revalidate EXP-0273
python -B -m docs.engineering.research.trials.revalidate EXP-0278
```

## Observations

| Experiment | Annual scope | Verified outcome |
| --- | --- | --- |
| EXP-0271 | W01-02 | Four M8 occurrences shared one definition. Repeated labels survived a fresh read. Moving the first by 5 mm advanced it to revision 2 and left all siblings untouched. A duplicate ID failed. |
| EXP-0272 | W01-16, W04-05 | Two editors read revision 13. One of the 85 and 90 mm widths committed as revision 14. The losing editor retained its draft and received a conflict. |
| EXP-0273 | W01-10, W04-08 | One replacement changed a bore diameter from 9 to 10 mm and the M8 bolt family to socket head. Invalid input and a failed final rename preserved revision 7. The valid write reopened at 8. |
| EXP-0274 | W01-19 | After changing a 100 × 80 mm plate from 6 to 8 mm thick, only 64,000 mm³ at revision 8 remained valid. A delayed 48,000 mm³ result and revision 7 mesh callback failed. |
| EXP-0275 | W01-17 | The stored 14 mm envelope retained its 12 mm plate and 2 mm allowance as inputs. A 3 mm allowance invalidated the old result. |
| EXP-0276 | W02-01, 03, 04, 05, 13 | Four turns of M8 × 1.25 gave +5 or −5 mm depending on hand. Basic pitch diameter was 7.188101 mm. An M8 × 1 nut had a basic minor diameter of 6.917468 mm. Pitch and hand mismatches failed. |
| EXP-0277 | W03-05, 07, 19 | At 2,700 kg/m³ a 10 mm cube weighed 0.0027 kg. A density change from 7,800 to 2,700 kg/m³ reduced block mass by 0.51 kg while preserving 100,000 mm³ volume. Unknown density blocked mass recomputation. |
| EXP-0278 | W01-07, 08, 09 | A pitch change reached three dependents through three paths to the drawing. An independent width remained runnable despite a three-node cycle. Both valid diameters released one clearance rebuild. |
| EXP-0279 | W01-13 | A 10 mm legacy height still projected to 0.01 m at revision 7 on repeated read. The fixture rejects missing units during import preflight. Forge defaults them to mm. An explicit unsupported inch unit failed without overwriting the source. |

## Boundaries

The [runner](run.py) redirects document writes to temporary directories and uses an in-process HTTP client for service checks. A separate interpreter reopens selected artifacts. The concurrent editors use two threads and separate stores on one filesystem. A forced rename error tests the local write failure path only. Distributed locking, power-loss recovery, geometric fit and manufactured thread tolerances remain unverified.

[SRC-1211](src.json) records the pinned graphlib implementation, tests, documentation and redistribution terms. The installed source must match the reviewed Git blob. The sorter permits implicit nodes, so validate the authored predecessor set first. One cycle witness can leave other cycles undiscovered. Track released tasks and stop a blocked batch when no work remains ready. Bound path enumeration before scaling beyond this five-node example. Publication still requires the [Forge revision checks](../../../../../cad_service/result_validity.py).

# See what Forge reused and what changed

**Annual execution remains disabled.** These read-only commands work in the planning checkout. Issue work only through the [authorized operator](../../reports/ops-planning-2027/OPERATIONS.md#future-controlled-adoption) after the receiving and activation gates pass.

## Read one brief or refresh the results

```sh
git fetch --no-tags origin main
python3 -B scripts/plan.py --annual prompt 78.002
python3 -B scripts/plan.py --annual probe 78.002
python3 -B scripts/plan.py --annual results --html > ../forge-results.html
```

Open the HTML file locally. Search by exact ID, case, week, library, action or reported value. Expand a row to see the existing Forge path, proposed API, target and adverse input. A reported row also gives the actual choice, version, call site, before and after values, rejection, alternative, replay command and a link to the tested evidence. Use the route filter to inspect custom work. Rerun the fetch and report after an integration. Omit `--html` for JSON.

The report uses the local `origin/main` snapshot and the checked-out plan. It reads Git objects without running submitted commands. **Planned** means no matching published report. Unmerged work may already exist. During authorized execution the operator also shows submitted results for the current group. **Reported** requires a ready return, full criteria coverage, revision ancestry and matching evidence bytes on main. This does not confer independent review, acceptance, license clearance or qualification. **Invalid** requires investigation and returns a nonzero exit code. Inspect working and blocked entries for the next step. Reuse totals count implementation reports using Forge, a library or adapted source. Reviews, integrations, reconstruction and new code are counted separately from those totals.

## Try the existing technology

```sh
python3 -B scripts/plan.py --annual probe all
python3 -B scripts/plan.py --annual results --html --with-probes > ../forge-trials.html
```

The second command adds local library trials and two CAD service checks. It runs trusted code from this checkout only. Use a clean checkout with the material catalog and a prepared Python environment. Nothing is installed automatically. Missing packages or failed expectations appear in the output and give a nonzero exit code. The default report needs no optional packages. The [trial record](../../reports/ops-planning-2027/technology-trials.json) preserves raw values and versions.

| Route | Examples to assess | Trial environment |
|---|---|---|
| Existing Forge | DocumentStore revision checks, STEP export and OCP reread | Local service code and CadQuery |
| Geometry and drawings | [CadQuery](https://cadquery.readthedocs.io/) profiles, solids and STEP, [ezdxf](https://ezdxf.readthedocs.io/) entities | CadQuery 2.7.0 and ezdxf 1.4.5 |
| Mechanics, controls and numerical methods | [NumPy](https://numpy.org/doc/) vectors, [SciPy](https://docs.scipy.org/doc/scipy/) sparse solves, integration and filtering, [SymPy](https://docs.sympy.org/) algebra | NumPy 2.3.5, SciPy 1.17.0 and SymPy 1.14.0 |
| Records, data and models | [Pydantic](https://docs.pydantic.dev/) validation, [pandas](https://pandas.pydata.org/docs/) joins, [scikit-learn](https://scikit-learn.org/stable/) estimators | Pydantic 2.13.4, pandas 2.2.3 and scikit-learn 1.8.0 |
| State and review | [Python standard library](https://docs.python.org/3/library/) graph order, SQLite rollback, change comparison, manifest checks | Python 3.12.14 with SQLite FTS5 |

The [case map](technology.csv) covers 1,040 cases. Its operation keys resolve to [runnable examples](../../../scripts/annual_tools.py). Each case has nine implementation stages and one independent replay. Monthly reviews have their own four checks. Integrators compare the combined candidate and replay the individual workers. Across 532 groups this gives 10,980 required reuse decisions. One case can carry its initial decision through later stages, with a fresh observation for each stage.

**Example for 78.002.** The CadQuery helix check advances 4.5 mm over three single-start turns at 1.5 mm pitch. The assignment still has to demonstrate 9 mm within 1 μm for a two-start thread, the 180° offset, rejection of fractional starts and the specified application behavior. A supporting operation may only solve part of the problem. For example, SciPy peak detection alone does not count fatigue cycles.

## Choose once, test each stage

1. Reproduce the gap on the issued base. Search Forge, open work and earlier returns. Start at the named path. Read the [source comparison](../../reports/ops-planning-2027/reconstruction/REGISTER.md), [reuse register](../REUSE.md) and [rights record](../../reports/ops-planning-2027/reconstruction/intake.json). The specialist register still has 320 implementation leads, 130 additional comparisons and 590 cases without either. An API example cannot release any hold.
2. Try the nearest maintained API or compatible existing code on the hard input. Compare correctness, integration time, speed, memory, packaging, maintenance and removal. Use the existing application adapter where it fits. Keep one shared engine across workers. Record why the best alternative lost. Use custom code only for the remaining gap.
3. Verify upstream revision, symbol, file hash, license, dependencies, notices and redistribution for the intended use. Check data, weights and assets separately. The example versions document one environment. They impose no production dependency and grant no permissions.
4. For a closed feature, compare the cost of studying permitted behavior with using an existing API or a new implementation. Use documentation and authorized examples, vary one input and preserve outputs, limits and uncertainty. Implement independently from the specification. Use the [REA inventory procedure](../../../.agents/skills/szm-feature-reconstruction/SKILL.md#reverse-engineer-anything) only for an authorized local artifact. Give the adapter the explicit verified CLI path. Inventory cannot establish behavior or rights. Never extract private source or defeat access controls.

## Return a measured result

On an issued assignment, keep the [branch and review checklist](../../reports/ops-planning-2027/OPERATIONS.md#agent-checklist). Use the same temporary branch and PR throughout repairs. Test the normal action and the failure path. For a report-only role record the replay without changing the product.

1. Save a small, nonempty regular file such as `docs/reports/78.002/measurements.json` in the product checkout. Include input, units, expected values and tolerance, observed values, first divergence, adverse case and what survived reopening. Include links to earlier decisions and worker evidence as applicable. Leave out secrets and restricted material. Commit the evidence with the tested change before preparing the final return.
2. From the product checkout run the following command with the actual values from that run. Use the trusted control checkout for the tool. The helper prints fields and a single check. It does not run the supplied command, edit the return, stamp ownership or publish anything.

```sh
python3 -B "$CONTROL/scripts/plan.py" --annual evidence "$ID" \
  --mode "$ROUTE" --technology "$COMPONENT" --version "$VERSION_OR_SHA" \
  --entry "$CALL_SITE" --alternative "$OTHER_APPROACH" \
  --before "$BASELINE" --after "$OBSERVATION" --rejection "$ADVERSE_RESULT" \
  --artifact measurements.json --command "$REPLAY_COMMAND" \
  --source "$PROVENANCE_AND_RIGHTS" --choice "$REASON_FOR_CHOICE"
```

3. Use `extend`, `api`, `adapt`, `reconstruct` or `custom` for implementation. Use `review` for independent or monthly checks and `integration` for B. Include the real component and revision even for a new implementation. State the reason and the distinct alternative by name. Use exact states when a numeric comparison would be misleading.
4. Copy the returned `tested`, `sources_and_rights` and `decisions` into the matching return and replace its one `[reuse]` check with the printed `check`. Complete every other issued row and follow the existing stamping and review procedure. A changed artifact needs a fresh tested revision and renewed evidence. Submit a blocker if a check cannot run.
5. The trusted issue and adapter validate the row and Git file identity. An independent reviewer must still verify the measurements, tradeoff, rights and actual application path on the final head. The authorized integrator carries approved workers into one reviewed B, verifies receiving CI and records safe cleanup on the existing PRs. Only main is permanent.

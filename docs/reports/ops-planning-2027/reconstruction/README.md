# Reconstruct a Forge feature

Run these commands from the repository root with Python 3.12. The index reads the existing annual plan, [reviewed decisions](../semantic/cases.csv), [research evidence](../research/README.md) and local skills. It issues no assignment, access grant or product verdict.

```sh
r=docs/reports/ops-planning-2027/reconstruction
python3 -B "$r/index.py" --check
python3 -B "$r/test_index.py"
python3 -B "$r/index.py" --case 78.002
python3 -B "$r/index.py" --source U022
python3 -B "$r/index.py" --source github.com/facebookresearch/ijepa
python3 -B "$r/index.py" --skill szm-feature-reconstruction
python3 -B "$r/index.py" --skill forge-solid
```

For the latest research, consult [the technical and permissions register](REGISTER.md). Use `resolve.py --case 436.011` there to check the effective comparator, exact local definitions and specialist source overrides. These checks use full Git history.

## From a case to a regression

The 1,040 cases cover all 10,400 core workers. Either a case key such as `W02-02` or one of its ten worker IDs returns the full sequence. Each stage names its prerequisites, scope, environment, action, witness and receiving integration. Consult the issued brief for authority and the exact product revision. Use [the annual guide](../../../../agent_plans/annual/guide.md) for a milestone or integration job.

1. Start with the user action. Trace the host and adapter from the real command through saved state and reopening on the issued revision. Record the baseline behavior and first missing or incorrect value. The named entry points are starting points for inspection.
2. Use permitted documentation, owned examples and independently calculated controls. Vary one premise at a time. For W02-02, three turns at 1.5 mm pitch give 4.5 mm with one start and 9 mm with two starts. Check the two-start offset of 180°, travel within 1 μm, opposite hand at the same magnitude and refusal of fractional starts. U022 describes profile parameters. Its geometry cannot prove arbitrary start counts or mate fit.
3. Extend the supported Forge path within the worker scope. Add the positive and rejection tests in the planned regression scope. Run the adjacent regression from `verification` and replay the new fixture through the application. Record the command, input digests, units, expected and observed values, residual, limits, saved state and any first failure in the assigned report. Route a failure to the same ID.
4. Have an independent reviewer reproduce the prediction before seeing the result and challenge a boundary. Recheck on the receiving candidate. The final worker is report-only. Retain failed attempts and keep unsupported behavior open.

For `--case 436.011`, torque divided by inertia gives 4 rad/s². From rest after 3 s expect 12 rad/s and 18 rad. Reject zero inertia before division. The thermal analogy is excluded from all ten stages. A rejected upstream suggestion can coexist with a separate comparison. For example, W07-01 retains U027 for stored links while excluding the hole operation as evidence of persistent face ancestry.

## Which source can answer the question?

All 107 file pins have a comparison question, an explicit limitation and an independent alternative in [comparisons.txt](comparisons.txt). The index lists the case keys selecting each pin separately from those using it as background. Across the year 258 cases select one of 59 pins. For the other cases use the independent procedure and review outstanding evidence in `coverage`. An empty list of consumers means the file has no such core assignment.

The 75 discovery leads retain the original project, experiment, reported terms, revision and probe. Four have explicit commercial holds and eight model cards have recorded retrieval errors. The later research review also flags CAD-Recode v1.5 as incompatible. Preserve both assessments. The inventories overlap. Never add their counts or infer permission from successful retrieval.

With [PR #158 at 8b9b891d0](https://github.com/Enigmaticzain/szm_forge/tree/8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e/docs/engineering/research/registry) available in the local Git object store, run the optional checks below. A missing object stops this mode. The ordinary check reports null for unexamined historical counts.

```sh
python3 -B "$r/index.py" --history --check
python3 -B "$r/index.py" --history --source U070
python3 -B "$r/index.py" --history --source github.com/ccache/ccache
```

The pinned registry supplies 29 assessments matching file URL, revision, blob, terms URL and notice blob. For U070 the registry matches the annual SciPy revision `4b9e8594`. The SRC-0202 crosswalk instead names `8c75ae75`. Keep evidence on its own revision. All 75 discovery leads match project, revision, reported terms and original line. Of 57 further screenings, ccache uses a different notice file. Inspect both notices before reuse.

For an assignment use `current_selection` and `current_revision` together with the [current holds](../OPERATIONS.md). In particular, 436.011 uses the inertia element and EXP-0251. W01-10 and W04-08 require the revised EXP-0273 comparator for the computed HTTP view. The `coverage`, `upstream_hold`, `advisory` and `upstream_revision` fields describe the earlier crosswalk. No historical lead overrides a new hold.

The historical check stays pinned to `8b9b891d0`. At [a3ea30104](https://github.com/Enigmaticzain/szm_forge/tree/a3ea301045a4481003437538c64ecf5142b87d3e/docs/engineering/research), all six registry files used here retained their Git blob IDs. The annual recommendations changed, including W37-11. Evaluate that revision separately before replacing an earlier selection or lifting a hold. With both objects present the first command below exits zero and the second lists the changed coverage file.

```sh
git diff --exit-code 8b9b891d0 a3ea30104 -- docs/engineering/research/registry/{design,expansion,numerics,tooling,leads,screens}.json
git diff --name-only 8b9b891d0 a3ea30104 -- docs/engineering/research/planning-interface/coverage.csv
```

No dependency, model, dataset or commercial grant follows from these joins. Before adoption resolve each outstanding action and attribution obligation, inspect the dependency closure and security status, measure installation and execution on the named platform and reproduce a benchmark independently. Keep unresolved sources restricted to research.

## Portable replay

The 19 portable guides include ten existing guides with [local fixtures](portable.txt) and nine annual specialists with worked examples. Open the returned path as plain text. Search for `step`, use the specified inputs, preserve the output and rehearse `recovery` on a copy. For example, `--skill explore-codebase` uses W01-01. Without a graph service, locate the class and constructor from the issued product checkout.

```sh
git grep -n -F 'class DocumentStore' HEAD -- cad_service/documents.py
git grep -n -F '= DocumentStore(' HEAD -- cad_service/main.py
```

Resolve the service import before attributing the fork to that store. Compare the child project key with its R7 parent and refuse a parent pointing to the child. For model and data skills keep jobs disabled and use synthetic records. If an input or device is unavailable, record the exact remaining check and owner.

The checks validate metadata, portable copies, step bindings, worked control references and recovery text. They exercise mismatched inputs and source evidence. Independent operator replay, live device measurements and future application implementations require their own returns.

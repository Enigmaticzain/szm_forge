# 2027 release operations

Planning requirements only. Follow [qualification](../QUALIFICATION.md), [resource policy](../RESOURCE_BUDGET.md), the [defect register](../DEFECTS.md) and the [owner record](../../../agent_plans/record.json). Only the release owner promotes an exact reviewed candidate. Keep product, tools and release identities separate.

## Cadence and responsibilities

Every week integrate accepted changes on one recorded base. Demonstrate that week's named workflow inside the application, change one input, check invalidation and reopen the saved result. Publish the delta, case-level results, performance trace, defect changes, capability inventory by platform and evidence grade, and next dependency-cleared batch. Preserve failed, skipped, disabled, unrun and expected failures separately. Leave blocked dependents closed.

Each month reserve three **CLOUD AI** assignments and one **PERFORM WITH AI ON YOUR LAPTOP** assignment in addition to ordinary feature work. Use the generated order and IDs. These roles define required evidence.

The weekly integration gate supplies the candidate after checking the combined tree and prior defects against the monthly oracle below. Bind all four reviews to that immutable package.

1. Cloud package lineage compares a second clean build to the reviewed SHA, measures performance and verifies downloaded payload identity, upgrade and rollback in isolation. Record unsupported formats explicitly.
2. Independent cloud reviewer repeats the application demo from the candidate with a new input and compares a separate reference. Include an unannounced edit and verify unsupported cases fail visibly.
3. Cloud portability and rights reviewer restores an older project offline, verifies notices, checks denied content and missing assets, and reconciles the compatibility and limitations matrix.
4. Laptop acceptance exercises the actual delivered package on the declared host, records path and displayed identity, edits and reopens the demo and restores the previous version. Capture device evidence only with appropriate access. Return an exact supported envelope and exclusions for the owner decision.

Do not advance on a pending required verdict. A repair creates a new candidate, supersedes dependent receipts and repeats affected gates. Publish an internal hold with reason when a milestone misses its cutoff.

| Target | Week | User demonstration and acceptance control |
|---|---:|---|
| January | 04 | Edit a bolted plate and reopen. Four turns of a single-start 1 mm lead advance 4 mm within 0.001. Confirm stale mate detection. |
| February | 08 | Exchange a drilled plate. Compare net volume with analytic stock less cylindrical void within 0.1%, retain units and identify lost features. |
| March RC1 | 13 | Replay gearbox with two external reductions 2 and 3. Input 600 rpm gives positive 100±0.01 rpm. Recheck shaft alignment and BOM. |
| April | 17 | Refine a cantilever against beam theory. Require final displacement within 1% in declared slender elastic regime and verify support reactions. |
| May | 21 | Compare fan and duct intersection with independently tabulated curve bracket. Require positive in-range flow and residual below 1% of fan shutoff pressure. |
| June RC2 | 26 | Edit motor loading in coupled cooling project. Reconcile electrical, mechanical, stored and rejected energy within 1% of nonzero input. |
| July | 30 | Hold back one geometry edit and one impossible request. Check typed actions, user approval, undo and safe refusal without mutation. |
| August | 35 | Independently recompute chosen design using original solver. Reject any violated constraint and disclose surrogate domain and error. |
| September RC3 | 39 | Replay saved rotor calibration and 30 Hz shaft with 90 Hz vibration. Resolve order 3±0.05 and reproduce service event lineage. |
| October | 43 | Trace one drawing feature to measurement and disposition. Reconcile conveyor input count with output, rejects and work in progress exactly. |
| November | 48 | Replay ten inspection cycles, compare total energy within 0.1% and verify scale on a real device for any immersive claim. |
| December RC4 | 52 | Run all twenty reference machines under the final profile matrix. Grade each operation separately and reject claims outside passing ranges. |

At each RC rerun the full representative regression across retained projects and all applicable registered defects. Require independent numerical review and installation evidence, refresh manuals and reassess priorities using observed durations, backlog age, rework fraction, runner queues, storage and device availability. Keep a compatibility report covering host, runtime, schema migrations, optional dependencies, unsupported inputs and known limitations. Distinguish internal milestone, blocked candidate and owner-approved release.

## Prevent stale installations

Every build receipt includes full source SHA, clean status, configuration and flags, lock hashes and resolved dependency versions, backend, compiled engine and frontend revisions and digests, application version, package SHA-256 and an externally stored build manifest. Key caches on all inputs and target. Derive the UI digest from the build output independently of archive contents. On a trusted Linux candidate compare the downloaded archive and checksum sidecar to the approved external manifest before running from repository root.

```sh
set -eu
python3 -B scripts/verify_workshop_identity.py --candidate-sha "$SHA" --package "$ARCHIVE" --declared-ui-digest "$UI_DIGEST" --extract-dir "$EMPTY_DIR" --json
bash scripts/smoke_downloaded_release.sh "$ARCHIVE" "$SHA"
```

Record extraction and smoke exits separately. Automate rejection tests on disposable copies with an old UI, swapped native executable, wrong dependency, missing runtime resource and mismatched cache. Validate the entire payload file manifest. Inspect duplicate installs and resolve desktop entry, symlinks, executable, loaded UI and service endpoints. Reject unexpected development-server traffic or path overrides. Compare process identity and visible About version to the intended build after every launch. An archive check cannot establish desktop launcher behavior.

Use isolated profiles first. Snapshot projects, settings, custom libraries, active target and prior package with hashes before changing installation. Verify restoration on copies. Test clean installation, prior-to-new upgrade with a saved fixture, same-version reinstall without duplicate registrations, then rollback using the preserved installer, profile and pre-upgrade copies. Retain newer edits separately. Launch from normal desktop entry after each transition, record exact install and executable paths, version screenshot and reopen measurements. Stop on write loss, stale identity or ambiguous active target.

## Compute and storage planning

- Lightweight local uses CPU, at most two build jobs, offline editing and bounded cases. Confirm Ubuntu release, actual CPU, RAM, graphics driver and free disk before applying laptop limits. The reported i5-4210U, 12 GB and HD 4400 remain unverified.
- Standard engineering runs selected solvers and medium assemblies on measured local or CI capacity. Start with existing Linux smoke baselines. Measure five clean and warm trials per profile, report median and worst startup, peak process-tree memory, frame latency, cancellation time, disk and thermal behavior.
- Advanced compute requires explicit approval and forecast for local GPU, remote hosts, heavy meshes or model training. Record VRAM, queue, storage, license, permitted inputs, checkpoint and stop budget. Colab and Kaggle availability is opportunistic. Hugging Face artifacts require pinned revisions and separate rights checks. No private uploads or paid fallbacks without authorization.

For each expensive job require a cheap deterministic companion first. Use a beam or pipe analytic limit before full FEA or CFD, ten instances before large scenes, tiny synthetic batches before training, recorded traces before hardware runs. These test interfaces and bounded behavior only. Never extrapolate accuracy or speed. Cache by input, algorithm, tolerance, version and platform with digest and provenance. Label precomputed results, invalidate on changes and independently rerun for qualification.

Annual sizing scenario, pending measured pilot rates. At eight CPU minutes per 10,400 worker checks, 520 combined runs at 40 CPU minutes and twelve package cycles at four CPU hours, reserve 1,781.34 CPU hours rounded up, or 2,227 with 25% retries. At 2 MiB per worker receipt, 50 MiB per combined trace and 2 GiB per monthly package, retain about 70 GiB before backups. Two copies plus 40 GiB scratch need roughly 180 GiB excluding datasets, models and checkouts. Reprice monthly with actual counts. Existing local hardware and included quotas target zero incremental service fees. Electricity, agent time and hardware access remain real costs. Illustrative optional rates of USD 0.05 per CPU hour and USD 1 per GPU hour for 40 GPU hours imply USD 151.35 excluding storage and transfer. No spending authorized. Actual laptop, instruments, licensed measurements and XR hardware are necessary for corresponding claims.

## December and 2028 transfer

Reserve W49 for regressions and independent discrepancies, W50 for reliability, performance, repair builds and install recovery, W51 for data integrity, security, licensing, model compatibility and user documentation. W52 freezes the defect ledger, executes reviewed fixes, rebuilds and repeats independent project and hardware trials. Archive monthly records, demonstration files, hashes, settings, limitations, owner decisions and unresolved work with next checks. On 31 December require a replacement operator to recover these offline, launch the delivered application, verify its identity, change an unseen engineering input, compare the predicted result, save, reopen and record exactly which operations passed. Carry every blocked item into 2028 with owner and evidence dependency.

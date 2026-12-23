# Reproduce or resume PR 157

Maintenance ID `ops-core-architecture-2027`. Assigned branch `work`, target `main`, baseline `d460619d3b59452c34334a6e7846a3cb313b80fb`. The product under test is this baseline plus the isolated files. Stay on the assigned checkout. Do not create another worktree unless explicitly requested. Read AGENTS.md and docs/reports/README.md. Never use a reset to reconcile another writer. Verify current ownership and comment threads first.

## Identity before tests

From the repository root on the submitted branch use the following commands. They stop on a different PR head. For review, first obtain a clean isolated checkout at that exact head. A later push invalidates any earlier review.

```bash
set -e
git status --short --branch
git fetch --no-tags origin main refs/pull/157/head
head=$(gh pr view 157 --json headRefOid --jq .headRefOid)
test "$(git rev-parse HEAD)" = "$head"
id=ops-core-architecture-2027
report=docs/reports/$id
tested=$(python3 -c 'import json; print(json.load(open("docs/reports/ops-core-architecture-2027/return.json"))["tested"])')
base=d460619d3b59452c34334a6e7846a3cb313b80fb
git merge-base --is-ancestor "$base" "$tested"
git diff --exit-code "$tested" "$head" -- . ":(exclude)$report/return.json"
python3 -B scripts/returns.py check "$id"
git diff --check "$base" "$head"
python3 -B scripts/repo_guard.py --base "$base" --head "$head" \
  --scope docs/engineering/core-architecture --scope experimental/core_engineering \
  --scope tests/core_engineering --scope "$report"
python3 -B scripts/agent_handoff.py --task "$id" --base "$base" --target main
```

Review every touched path and compare file bytes, especially the three pinned JSON inputs. Read the latest main control scripts if the base moves. For pinned cross-team verification fetch only the referenced objects, do not check out their branches.

```bash
git fetch --no-tags origin 9edd4571e03f28d70ea8011803c792e2b97858ba fb6b8b3a165a2a48c326599202d5428560fbf345
python3 -B -m experimental.core_engineering.catalog --pins
git ls-remote origin refs/heads/main refs/pull/{156,157,158}/head
```

The catalog verifies the historical byte pins and mappings, not permission to migrate. Reconcile new heads with Codex 1 and 2 before any production use.

## Dependencies and launch

Tested on Linux x86-64 with Python 3.12.14, Node 24.22.3, npm 11.19.1, g++ C++20, system libGL and the repository's headless native bootstrap. Reuse the installed environment when present. On a clean machine follow [QUICKSTART](../../development/QUICKSTART.md) and install from the root.

```bash
python3 -m venv .venv-cad
.venv-cad/bin/python -m pip install -r cad_service/requirements-test.txt pytest 'httpx>=0.27,<0.28' cmake==3.31.10 jsonschema==4.26.0
.venv-cad/bin/python -m pip check
PUPPETEER_SKIP_DOWNLOAD=1 PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm --prefix "new ui" ci --no-audit --no-fund
bash scripts/bootstrap_agent_env.sh
bash scripts/bootstrap_ci_env.sh
```

Use explicit npm ci on a clean install. A partial node_modules directory can fool the presence check. Keep full AI dependencies separate. No paid services, training downloads or hardware are required.

```bash
bash tests/core_engineering/run.sh
PYTHONPATH=.:ai_service .venv-cad/bin/python -B tests/core_engineering/test_jobs.py --http
.venv-cad/bin/python -B scripts/forge_dev.py check cad --run
npm --prefix "new ui" run build -- --outDir "$PWD/build-cloud/ui"
```

If the local service is absent start it in a separate shell at the repository root. Use a disposable fixture directory, never a real user's document directory.

```bash
SZM_CAD_DOCUMENT_DIR="$PWD/build-cloud/cad-documents" .venv-cad/bin/python -m uvicorn cad_service.main:app --host 127.0.0.1 --port 8010
```

With that service running, use `SZM_CAD_SERVICE_URL=http://127.0.0.1:8010 python3 -B scripts/forge_dev.py check ui --run`. Expect 485 executed tests. Use `npm --prefix "new ui" run dev -- --host 127.0.0.1 --port 3000 --strictPort` for the separate Vite host. Exercise the UI proxy with a synthetic request.

```bash
curl -fsS http://127.0.0.1:3000/api/cad/mass-properties -H 'Content-Type: application/json' \
  -d '{"spec":{"kind":"box","length":100,"width":20,"height":10},"density_kg_m3":7850}'
```

Require exact_brep, 20000 mm³ and 0.157 kg. Inspect the diagnostic separately. **It exits 1 on this product** after the original three native tests and the synthetic exchange pass. Do not use a shell fallback that masks its failure.

```bash
PATH="$PWD/.venv-cad/bin:$PATH" bash tests/core_engineering/native/run.sh
```

## Independent reviewer instructions

1. Record the exact head, OS, versions, CI URLs and unresolved reviews. Recompute the two demo references by hand. Re-run the script from a fresh session. Compare [block.json](block.json) and [gearbox.json](gearbox.json) semantically, ignoring new computation timestamps. Check the actual first and second revisions, stale publication, sibling, historical recovery and asset identity. Require exact IDs and integer ratios. For the box use 10⁻⁶ mm³ STEP absolute, 10⁻¹² relative mass and 10⁻¹⁰ mm numerical coordinate tolerance. The limits cover floating arithmetic in this fixture only.
2. Challenge a fresh input. A uniform 50 × 20 × 10 mm box at synthetic 8000 kg/m³ gives 10000 mm³ and 0.08 kg. Change pose, then density, then shape. Challenge the graph with a cycle and verify zero partial state after a bad second command. Confirm cancellation and late delivery cannot publish. Verify the tests fail if a guard is removed in a disposable copy.
3. Reproduce all nine native failures in [native.md](../../engineering/core-architecture/native.md). Challenge the two intentionally altered records in [jobs.md](../../engineering/core-architecture/jobs.md), the unit, grouping and geometry probes in [ui.md](../../engineering/core-architecture/ui.md), and rehearse the patches on copies. A passing baseline observation proves reproduction only.
4. Compare timings by running `.venv-cad/bin/python -m experimental.core_engineering.benchmark`. Check licensing, provenance, failure recovery and the proposed [migration gates](../../engineering/core-architecture/migration.md). Return failures with exact input, observed value and SHA to this PR. Approval must come from an independent maintainer. No self-approval, merge, branch deletion or release.
5. Next engineering objective after review is a maintainer-owned, disabled-by-default box projection and volume gate. Repair cold assembly recovery before enabling writes to imported projects. Keep the old readers and evidence. No other agent's plan, research, product or workflow files are reserved by this assignment.

# Development validation and handoff

## Scope and ownership

Use root CMake + src/ for native changes, new ui/ for the active React desktop frontend, webui/ for dashboard/backend, ai_service/ and cad_service/ for Python. The roadmap defines contracts and feature readiness. Reference projects, generated assets and archived code require dependency and provenance review before deletion.

## Reproducible checks

Start with [developer quick start](QUICKSTART.md) and the scoped command helper `python3 scripts/forge_dev.py check PROFILE` (preview by default; add `--run`).

Use a separate worktree, Python 3.12 virtual environment and Node.js 22. Install dependencies from the relevant lockfiles and requirements; use npm ci. For FastAPI 0.104 / Starlette 0.27 TestClient compatibility, install httpx >=0.27,<0.28 for test environments.

| Gate | Command / location |
|---|---|
| React desktop | In `new ui`: `npx tsc --noEmit`, `npm test`, `npm run build`, `npx playwright install chromium`, `npm run test:e2e` |
| Dashboard/backend and lightweight C++ | From root: install webui and webui/backend dependencies with npm ci, then `bash scripts/run_ci_checks.sh` |
| Python | Install ai_service/requirements.txt plus pytest and compatible httpx; from root: `PYTHONPATH=.:ai_service python -m pytest ai_service/tests -q --tb=short` |
| Full desktop | Use Full App Build & Release workflow on a candidate SHA, with tests and AppImage enabled. Native and packaged smoke must pass; inspect logs and artifacts. |
| Physics (when present) | `python scripts/verify_plan04_physics.py --jobs 2`; inspect benchmark, containment, mutation and C++ reports. |
| Repository policy/docs | `python3 scripts/forge_dev.py validate`; checks canonical local links, agent JSON/adapters, machine-specific paths, and disabled Git helpers. |
| Branch/PR snapshot | `python3 scripts/forge_dev.py inventory --github --compare --format json --output /tmp/forge-inventory.json`; requires `gh` auth and is read-only. Verify current checks/approvals separately before action. |

On resource-constrained machines use an external/ignored build directory and bounded parallelism. Builds can modify generated tracked files; inspect diff and stage source explicitly, never bulk-add.

## Handoff template

Record task/plan, owner, base SHA, candidate SHA, affected paths and overlapping work, exact commands with exit codes and evidence, actual user workflow and engineering assumptions, license/dependency changes, unresolved defects, skipped tests and reasons, and next safe action. Do not label a branch complete simply because a report or isolated benchmark exists.

## Repository hygiene inventory (initial review)

Root contains historical build scripts and reports, tracked logs, media, build2/, temporary extraction trees, old_versions/, codes/, external_projects/, module_* directories and multiple agent configuration files. These are investigation candidates, not approved deletions. Trace CMake/import/package/asset references, inventory size and history, preserve attribution, and quarantine or remove only in a separately reviewed cleanup PR with restore points. Historical force_push.sh and push.sh are now disabled fail-closed entry points; neither is an approved workflow. See [repository hygiene](REPOSITORY_HYGIENE.md).

## Merge gates

Review exact head SHA and target base. All relevant checks must pass for the combined tree, including full application build when runtime is touched. Do not merge on a stale successful run or suppress a failing job. Keep originals until integration and restore verification finish. A green CI result is not engineering certification. Release, rollback, tag, artifact, and authorization requirements are in [release and rollback guidance](RELEASE_AND_ROLLBACK.md).

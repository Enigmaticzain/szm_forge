#!/usr/bin/env bash
# Run native/run.sh separately after the headless C++ bootstrap.
set -euo pipefail
cd "$(dirname "$0")/../.."
py=.venv-cad/bin/python
"$py" -B -m experimental.core_engineering.catalog
PYTHONPATH=.:ai_service "$py" -B -m pytest -q --tb=short -rs \
  tests/core_engineering \
  tests/test_{part_contract,cad_document_persistence,cad_document_recovery,cad_document_schema_migration}.py \
  tests/test_{result_validity,thread_section,cad_mass_properties,cad_service_contract,asset_permissions,step_two_pass}.py \
  ai_service/tests/test_{design_workflow,plan04_jobs,plan04_solvers}.py
"new ui/node_modules/.bin/tsc" -p tests/core_engineering/ui
node --test tests/core_engineering/ui/*.test.mjs
bash tests/core_engineering/replay_patches.sh
PYTHONPATH=.:ai_service "$py" -B tests/core_engineering/test_jobs.py --http
"$py" -B tests/core_engineering/http_restart.py
"$py" -B -m experimental.core_engineering.demo
node experimental/core_engineering/ui/cli.mjs gearbox

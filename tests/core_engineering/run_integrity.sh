#!/usr/bin/env bash
# Supplemental production coverage. See CONTINUE.md for dependencies and native/UI checks.
set -euo pipefail
cd "$(dirname "$0")/../.."
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py=.venv-cad/bin/python
# Keep the CAD package separate from the worker's top-level cad_kernel.py adapter.
PYTHONPATH=".${PYTHONPATH:+:$PYTHONPATH}" "$py" -B -m pytest -q --tb=short -rs \
    tests/test_gear_sketch_integrity.py tests/test_{sketch_plate_013,open_sketch_mass}.py \
    tests/test_cad_*.py tests/test_{contact_classification,traceable_materials}.py \
    tests/test_{bom*,measurement_integrity,result_validity}.py
PYTHONPATH=".:ai_service${PYTHONPATH:+:$PYTHONPATH}" "$py" -B -m pytest -q --tb=short -rs \
    ai_service/tests/test_cad_bridge{,_contract}.py ai_service/tests/test_plan04*.py \
    ai_service/tests/test_telemetry_integrity.py
# The normal OCCT run skips this mutually exclusive diagnostic. Exercise it
# in a disposable process with the optional CAD import unavailable.
PYTHONPATH=. "$py" -B - <<'PY'
import sys
import pytest
sys.modules["cadquery"] = None
raise SystemExit(pytest.main(["-q", "--tb=short", "-rs",
    "tests/test_contact_classification.py::test_exact_unavailable_reason_stays_visible"]))
PY

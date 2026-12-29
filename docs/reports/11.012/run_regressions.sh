#!/usr/bin/env bash
# 11.012 regression battery on product source 6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd.
# Report-only: uses -p no:cacheprovider / PYTHONDONTWRITEBYTECODE=1 and --no-file-parallelism;
# writes only to OUT_LOG_DIR (default a fresh temp dir) and never modifies product files.
#
# Env:
#   SZM_PRODUCT_ROOT    product checkout at 6515c4fb (default /tmp/szm-product-11.012)
#   SZM_PY              python interpreter with cadquery/pytest installed (default /tmp/venv-cad/bin/python)
#   SZM_CAD_SERVICE_URL exact sidecar URL required by exact-only vitest tests (default http://127.0.0.1:8010)
#   SZM_REQUIRE_EXACT   default 1 (never skip exact-kernel tests)
#   OUT_LOG_DIR         destination for pytest/vitest logs (default fresh mktemp -d)
#   LD_LIBRARY_PATH     optional libGL stub path if host libGL is absent (e.g. /tmp/glstub-11.012)
set -uo pipefail

PRODUCT_ROOT="${SZM_PRODUCT_ROOT:-/tmp/szm-product-11.012}"
PY="${SZM_PY:-/tmp/venv-cad/bin/python}"
export SZM_REQUIRE_EXACT="${SZM_REQUIRE_EXACT:-1}"
export SZM_CAD_SERVICE_URL="${SZM_CAD_SERVICE_URL:-http://127.0.0.1:8010}"
export SZM_CAD_BASE_URL="${SZM_CAD_BASE_URL:-$SZM_CAD_SERVICE_URL}"
export PYTHONDONTWRITEBYTECODE=1
export NO_COLOR=1
export OUT_LOG_DIR="${OUT_LOG_DIR:-$(mktemp -d /tmp/szm-11.012-regressions.XXXXXX)}"
mkdir -p "$OUT_LOG_DIR"
OUT_LOG_DIR="$(cd "$OUT_LOG_DIR" && pwd)"

PYTEST_FILES=(
  tests/test_bom_density_replay.py
  tests/test_cad_service_contract.py
  tests/test_traceable_materials.py
  tests/test_finite_placements.py
)
VITEST_FILES=(
  "src/store/ProjectContext.inspection.test.tsx"
  "src/offline/projectPersistence.test.ts"
  "src/offline/partContract.test.ts"
  "src/components/BodyDesign/partEvidence.test.ts"
  "src/components/viewport/ViewportGuard.test.tsx"
)

rc=0

(
  cd "$PRODUCT_ROOT" || exit 99
  echo "\$ (cd $PRODUCT_ROOT && SZM_REQUIRE_EXACT=$SZM_REQUIRE_EXACT PYTHONDONTWRITEBYTECODE=1 $PY -m pytest -v -p no:cacheprovider ${PYTEST_FILES[*]})"
  "$PY" -m pytest -v -p no:cacheprovider "${PYTEST_FILES[@]}"
  echo "EXIT_CODE=$?"
) | tee "$OUT_LOG_DIR/regressions-pytest.log"
p_rc=${PIPESTATUS[0]}
if [ "$p_rc" -ne 0 ]; then rc=$p_rc; fi

(
  cd "$PRODUCT_ROOT/new ui" || exit 99
  echo "\$ (cd $PRODUCT_ROOT/new\\ ui && SZM_REQUIRE_EXACT=$SZM_REQUIRE_EXACT SZM_CAD_SERVICE_URL=$SZM_CAD_SERVICE_URL SZM_CAD_BASE_URL=$SZM_CAD_BASE_URL ./node_modules/.bin/vitest run --pool=forks --maxWorkers=1 --no-file-parallelism ${VITEST_FILES[*]})"
  ./node_modules/.bin/vitest run --pool=forks --maxWorkers=1 --no-file-parallelism "${VITEST_FILES[@]}"
  echo "EXIT_CODE=$?"
) | tee "$OUT_LOG_DIR/regressions-vitest.log"
v_rc=${PIPESTATUS[0]}
if [ "$v_rc" -ne 0 ]; then rc=$v_rc; fi

echo "REGRESSIONS_EXIT_CODE=$rc"
exit "$rc"

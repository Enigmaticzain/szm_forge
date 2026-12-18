#!/bin/sh
# 10.018 — isolated overlay replay for the proposed registration hook.
# Runs against the exact 10.018 head in a throwaway worktree; the shared file
# ai_service/assets/registry.py is created only inside that overlay.
set -eu
HEAD="${1:?usage: overlay_replay.sh HEAD_SHA}"
OVERLAY="$(mktemp -d /tmp/szm_overlay_10018.XXXXXX)"
git -C "$(dirname "$0")/../../.." worktree add --detach "$OVERLAY" "$HEAD"
trap 'git -C "$(dirname "$0")/../../.." worktree remove --force "$OVERLAY"' EXIT
cd "$OVERLAY"
git apply docs/reports/10.018/registration.patch
echo "--- hook exercise through the registered entrypoint ---"
python3 -B - <<'PY'
from ai_service.assets.registry import ADAPTERS, CAPABILITIES, load_scene_record
assert "gazebo_sdf" in ADAPTERS, sorted(ADAPTERS)
assert CAPABILITIES["gazebo_sdf"]["manufacture"] is False
record = load_scene_record(
    "gazebo_sdf",
    "tests/fixtures/sdf_scene/owned_offset_scene/model.sdf",
    "tests/fixtures/sdf_scene",
    provider="owned",
    package_id="owned_offset_scene",
    revision="r1",
    rights={"view": "allowed", "redistribute": "allowed"},
)
plate = [o for o in record["occurrences"] if o["path"] == "/owned_offset_scene/plate"][0]
assert plate["display_mesh"]["approximation"] == "mesh"
assert plate["collider"]["approximation"] == "primitive_box"
assert plate["mass_kg"]["value"] == 2.0
print("registered hook ok:", record["package_id"], record["eligible"])
try:
    load_scene_record("nope", "x", "y")
except ValueError as exc:
    print("unknown adapter rejected:", exc)
PY
echo "--- reserved tests in the overlay ---"
python3 -B -m pytest -q tests/test_sdf_scene.py
echo "--- overlay replay done ---"

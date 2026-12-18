# 10.015 — Resolve a pinned NVIDIA SimReady package on demand

**Verdict: PARTIAL — offline implementation and replay verified; real-provider manifest and separately permitted single-asset load are blocked by network access. Integration registration is proposed, not wired. Not self-approved.**

## Identity

| Item | Value |
|---|---|
| Assigned base | `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` (`main`) |
| Current branch | `arena/0265a592-szm-forge` |
| Implementation head | `5be3136bd46a11b44358569905d07ffa6755a81d` |
| Evidence commit | This report is published from the same branch; see `git log` and the GitHub PR. |
| Final head | See `git rev-parse HEAD` and the GitHub PR head. |
| Plan owner | Hugging Face ingestion engineer |
| Input / origin | `2.001` / `SIMREADY-INDEX` |
| Tested product head | `5be3136bd46a11b44358569905d07ffa6755a81d`, plus report-only publication commits. |
| Push / PR | Publication is from this branch; see the GitHub PR for the exact published head. |

`record.json` was inspected. Its `999b7a9db195b078de492828cf5419fbb72f895f` product default is historical/default metadata, not a substitute for recording the assigned base and actual tested head. Candidate PR 84 (`6c89ea7b9f2013a88797ccb5a8ef85075808d378`) and PR 87 (`5b1f7992c0324054ddebbedf292a5506ab6217ec`) were inspected as candidates; neither supplies this adapter or an active SimReady caller. PR 87 is an isolated Set 9 drawing change and was not ported. Shallow/grafted history prevented reliable cross-base ancestry claims.

## Delivered scope

New files only:

- `ai_service/assets/simready.py` — fail-closed public resolver and offline verifier.
- `tests/test_simready_manifest.py` — 33 owned contract/negative tests.
- `tests/fixtures/simready_manifest/` — 2,493 bytes across six small owned synthetic files; no third-party payload.
- `docs/reports/10.015/` — provider probe/result, stdlib replay/result, proposed registration patch, and this report.

Public entry points: `parse_submission_line`, `parse_packaging_manifest`, `resolve_pinned_manifest`, `resolve_nvidia_bearing`, `replay_local_package`, and `authorize`.

The resolver validates immutable submission identity, `package_id`, license/rights metadata, `format_version`, root selection, relative paths, registered metadata, BOM sizes/SHA-256, and explicit payload permissions. It preserves the exact manifest URL and computed manifest SHA-256. Unavailable or unverified data returns a `locked` record with all capabilities false. Local replay does not perform network I/O. Manifest verification does not claim OpenUSD scene parsing, rendering, collision, dynamics, or engineering inference.

### Exact remote request boundary

Constant URL:

```text
https://huggingface.co/datasets/nvidia/simready-assets/resolve/653d91e182011f357cf1644013cc94ddf194d349/consumable_bearing_ball_a01/com.nvidia.simready.packaging.json
```

`resolve_pinned_manifest` calls `hf_hub_download` only for:

```python
hf_hub_download(
    repo_id="nvidia/simready-assets",
    filename="consumable_bearing_ball_a01/com.nvidia.simready.packaging.json",
    repo_type="dataset",
    revision="653d91e182011f357cf1644013cc94ddf194d349",
    endpoint="https://huggingface.co",
    token=False,
    cache_dir=...,
    dry_run=True/False,
    etag_timeout=...,
)
```

The dry-run metadata response must agree with the requested full commit and path before the single-file GET. No snapshot download, repository archive, root asset, BOM payload, dependency, or texture is requested by this path. No terms are accepted and no token is read or captured.

## Caller trace and registration

Scoped symbol/path searches and inspection of `ai_service/__init__.py`, `ai_service/material_synthesis.py`, `ai_service/machine_learning_training.py`, adjacent Set 10 plans, the assigned tree, and the fetched PR 87 tree found **no existing active SimReady caller**. PR 84 metadata was inspected, but its tree was not fetched or compared, so no claim is made about its contents. The new module is intentionally not imported by production code at this head. Consequently, a normal user action cannot yet invoke it from the product; only the explicit replay and the proposed hook overlay were exercised. This is the principal remaining integration gap.

Planned ownership remains:

1. **11.002** — register the adapter hook and dependency declaration.
2. **12.004** — insert the desktop/user action.
3. **14.003** — run the supplier pilot with separately approved real payload access.

A proposed shared-file registration diff is supplied at `docs/reports/10.015/proposed-registration.patch`. It adds only `ai_service/assets/__init__.py`; it was **not applied to the product**. The owning integrator must review naming, dependency placement, and the eventual active caller before applying it.

Exact check and isolated replay commands:

```bash
cd /home/user/szm_forge
git apply --check docs/reports/10.015/proposed-registration.patch

overlay="$(mktemp -d /tmp/szm-10.015-overlay.XXXXXX)"
mkdir -p "$overlay/ai_service/assets"
cp ai_service/__init__.py "$overlay/ai_service/__init__.py"
cp ai_service/assets/simready.py "$overlay/ai_service/assets/simready.py"
cd "$overlay"
git apply /home/user/szm_forge/docs/reports/10.015/proposed-registration.patch
PYTHONPATH="$overlay" python3 -B - <<'PY'
import json
from pathlib import Path
from ai_service.assets import Submission, authorize, replay_local_package, resolve_nvidia_bearing
root = Path('/home/user/szm_forge')
fixture = root / 'tests/fixtures/simready_manifest'
policy = json.loads((fixture / 'policy.json').read_text(encoding='utf-8'))
result = replay_local_package(
    fixture / 'owned_bearing', Submission(**policy['submission']),
    package_rights=policy['package_rights'],
    dependency_rights=policy['dependency_rights'],
    source_frame=policy['source_frame'], occurrences=policy['occurrences'],
    attribution=policy['attribution'],
)
authorize(result, 'redistribute')
assert callable(resolve_nvidia_bearing)
print(result['status'], result['manifest_sha256'])
PY
```

Observed overlay result: `resolved 0d3cd7f915b2ca50c36d2e790fa04ba20e9cf49d0d7db1a576e5e030a32782a3`. This proves the proposed hook imports and calls in isolation; it does **not** prove product registration.

## Commands and observed counts

A temporary Python 3.11 environment at `/tmp/szm-10.015-venv` was used; system Python packages and repository dependency files were not changed. Core versions: `pytest 8.3.5`, `huggingface_hub 2.8.0`, `ruff 0.17.8`. For the root CAD contract suite only, the declared lightweight fallback dependencies were installed at `fastapi 0.165.2`, `manifold3d 3.5.5`, `numpy 2.4.6`, `shapely 2.2.0`, and `trimesh 5.2.2`, plus `httpx 0.29.0` for TestClient. OpenCascade/CadQuery was not installed, so that suite exercised its explicit mesh-only fallback, not B-Rep/STEP capability. The HF source pin inspected (`efaae9d6ae9eb24b03208a91480ed88c4a7be4e1`) is not identical to tag `v2.8.0`; no parity claim is made.

### Before / red controls

| Control | Observed |
|---|---|
| Import before implementation | Exit 1, `ModuleNotFoundError: ai_service.assets` |
| Initial authored test collection | Exit 2, same missing module |
| First implementation run | 23 passed, 6 failed; submission parser expected nine URL path segments instead of eight |
| Missing reserved test path at base | Pytest exit 4 |
| System focused pytest | Exit 1 because pytest was unavailable |
| First expanded root-suite attempt | Collection exit 2 because `fastapi` was absent; no tests ran. Installing the temporary fallback dependencies resolved this environment error. |

These are baseline/development/environment failures, not counts to add to the final green totals.

### Final implementation-head replay

```bash
cd /home/user/szm_forge
source /tmp/szm-10.015-venv/bin/activate
python3 -B -m pytest -q tests/test_simready_manifest.py
# 33 passed in 0.11s; 0 failed; 0 skipped

python3 -B -m pytest -q -rs \
  tests/test_simready_manifest.py \
  tests/test_material_synthesis.py \
  tests/test_server.py \
  tests/test_cad_service_contract.py \
  ai_service/tests/test_hf_datasets_integration.py
# 47 passed, 1 skipped in 2.66s; 0 failed
```

The single skip is `ai_service/tests/test_hf_datasets_integration.py:15`: `optional HF dataset integration requires datasets`. It is a pre-existing optional dependency skip, not a SimReady test. An intermediate focused + HF + material run was 36 passed, 1 skipped; adding the root server and CAD fallback contract suites gives the final expanded 47/1 count. No full-repository or vendored-code suite was run.

```bash
python3 -B docs/reports/10.015/replay_offline.py
# exit 0; status=resolved; two separate process outputs compared identical

/tmp/szm-10.015-venv/bin/ruff check --isolated --line-length 120 --select E,F,I \
  ai_service/assets/simready.py tests/test_simready_manifest.py \
  docs/reports/10.015/replay_offline.py docs/reports/10.015/provider_probe.py
# All checks passed

/tmp/szm-10.015-venv/bin/ruff format --line-length 120 --check \
  ai_service/assets/simready.py tests/test_simready_manifest.py \
  docs/reports/10.015/replay_offline.py docs/reports/10.015/provider_probe.py
# 4 files already formatted

python3 -B scripts/plan.py --check
# Verified 231 jobs in 67 sequential sets

git apply --check docs/reports/10.015/proposed-registration.patch
# exit 0
```

### Owned offline normal-action replay

The replay loads the owned packaging JSON, both registered `.metadata` sidecars, root USDA, and one payload USDA through the explicit local resolver. It verifies the manifest and file hashes, preserves source units/frame and occurrence translation, and checks capability authorization.

| Evidence | Value |
|---|---|
| Verdict | `resolved` |
| Package ID | `simready.hf.owned.simready-fixtures.bearing_a01.r1` |
| Synthetic submission URL | `fixture://owned/bearing_a01/r1` (not a provider URL) |
| Packaging manifest SHA-256 | `0d3cd7f915b2ca50c36d2e790fa04ba20e9cf49d0d7db1a576e5e030a32782a3` |
| Root | `simready_usd/owned_bearing.usda` |
| Root SHA-256 | `2a9dcfa534d72bbbe39baade2b4559d20235a5dcd52f5b33426180a7d97fc4da` |
| Payload SHA-256 | `a531c4cf4e86f20ef90d21585afbabb4dbaa59b7b67de99628469ba118bc198b` |
| Root metadata SHA-256 | `1cb2a14dbba13d300192af7ed43cdc4c6dfd606282a6d60627e4114e23e58df4` |
| BOM SHA-256 | `4ad730324756e4ff01689bd6a36565aba30f0eaab07d4d6a81fd0ac86637b396` |
| Dependencies verified | 1 |
| Occurrence translation | `[0.1, 0.0, 0.0]` metres; unchanged |
| Diagnostics | `scene_adapter_required`, `engineering_properties_unknown` |
| Capabilities | only explicitly granted `redistribute=true`; preview/collision/dynamics/manufacture false |

Negative controls cover path escape (including backslash, absolute, drive, dot, symlink and symlink-parent cases), digest and size mismatch, missing rights, missing metadata before any payload read, malformed JSON/types, duplicate/ambiguous roots, unsupported units, unsafe submission URLs and credentials, bad ports, downloader argument pinning, dry-run identity mismatch, cancellation, provider exceptions, and unknown/unauthorized capabilities.

## Separate real-provider result

The exact anonymous repository-metadata and manifest-only probe was attempted twice (initial investigation and publication retry) with `token=False`, ambient HF token variables cleared, a five-second timeout, and no asset load:

```bash
HF_TOKEN= HUGGING_FACE_HUB_TOKEN= \
  /tmp/szm-10.015-venv/bin/python -B docs/reports/10.015/provider_probe.py
# exit 2 means the manifest did not verify; inspect the JSON verdict
```

Both attempts observed repository `HfApi.dataset_info` raising `ConnectError`; the manifest resolver returned `status=locked`, `manifest_status=unavailable`, diagnostic `provider_unavailable`. The initial attempt reported TLS/SSL connection EOF and Hub retries. HTTP status was unavailable. The full sanitized verdict is `docs/reports/10.015/provider-result.json`; the publication retry produced byte-identical JSON.

**No real manifest bytes or real manifest SHA-256 were obtained. No repository card, gated status, license, dependency list, or access terms were verified. This is a network/access block, not evidence of an NVIDIA denial.** No real asset load was attempted. The real-provider acceptance criterion remains unmet.

The checked-in probe is reproducible and exits 2 unless the pinned manifest verifies:

```bash
HF_TOKEN= HUGGING_FACE_HUB_TOKEN= \
  /tmp/szm-10.015-venv/bin/python -B docs/reports/10.015/provider_probe.py
# expected in this sandbox: exit 2, locked JSON
```

An offline smoke run with `HF_HUB_OFFLINE=1` also exited 2 with `provider_unavailable`, `asset_load_attempted=false`, and `snapshot_downloaded=false`. A later permitted real pass must record the actual manifest digest and then obtain separate explicit permission for exactly one asset load after nested rights review.

## Sources and license decisions

Reference-only sources were inspected and hash-verified; no reference payload was copied into the product:

- NVIDIA SimReady Central `51f2dcfe905d62aa8a0e33fc4570df139e2e9de4`: `docs/examples/index_to_library.py` blob `6a78b044…`; submission example blob `55a772c5…` line 373 supplied the exact bearing URL. Its `.get()` reader is not a schema/rights validator.
- NVIDIA SimReady Foundation `c3bd1d8ff0ce3968c9099c2b059cb404595a48a4`: sample packaging blob `1ff92c947ee723f4e0f05aab0ca7f84fbd247dca`, root metadata `b7d845b6f777bfae0fe3eacc3ed3a3c45fb106e2`, BOM `0179c7e714445573031389e0dabb29ed20fe1073`, root requirements `cf08cf1eb53ec89a0a3ce54fb62570e6aaf53aaa`, packaging requirements `9632bb865e40e594c7de9fdabade2794f2745333`, and `LICENSE.txt` `001a3281169d6ade30cd1a44544029254ba490a8`.
- Hugging Face Hub `efaae9d6ae9eb24b03208a91480ed88c4a7be4e1`: `file_download.py` blob `b34601bd…`, `pyproject.toml` blob `149cf05e…`.

Those repositories' Apache-2.0 reference licenses do not grant rights in the bearing asset or accept Hub terms. The owned fixture uses `LicenseRef-SZM-Forge-Owned-Fixture` and an explicit owned-fixture notice; it makes no CC0 dedication and contains no NVIDIA bytes. No new third-party dependency manifest was changed. Installation of `huggingface_hub` remains an integration/dependency decision for 11.002.

## Skills / repository actions

Read and applied the asset intake, reuse, and delivery-proof guidance: scoped reserved-path/history checks, owned fixture, source and license ledger, fail-closed rights, before/after controls, exact commands/counts, and integration handoff. No skill script modified shared product files. `repo_guard.py` was inspected read-only; `forge_dev.py doctor` confirmed the initially clean assigned head. `scripts/plan.py --check` passed after the changes.

## Remaining defects / limits and next actions

1. **Real provider unverified (blocking real-pass credit):** network TLS/ConnectError prevented card, terms, manifest, and digest inspection. Retry only in an environment with permitted Hugging Face access; never bypass with tokens or terms acceptance.
2. **Single-asset load not run:** requires separate explicit permission, actual manifest/nested dependency rights, and a scene adapter. No fidelity or engineering-property claim is made.
3. **No active production caller:** apply/review the registration patch in 11.002, insert the desktop action in 12.004, and pilot in 14.003. Standalone replay alone is partial credit.
4. **Scene semantics remain separate:** this adapter validates declared metadata and bytes, not USD composition/rendering. Root discovery follows the documented top-level/one-directory-down convention and is not recursive.
5. **Dependency declaration pending:** the implementation imports `huggingface_hub` lazily for remote use; offline replay needs only stdlib. The owning integrator must pin/review the appropriate Hub dependency rather than assuming installed 2.8.0 equals the inspected source pin.
6. **Evidence limits:** no full-repository suite, live desktop action, real provider pass, merge, or owner approval was performed. Publication does not change those limits.

Next integrator: review this report and `git show --stat 5be3136bd46a11b44358569905d07ffa6755a81d`, rerun the commands above, resolve registration/dependency ownership, and obtain explicit real-payload permission before any asset transfer. Do not treat this report as approval.

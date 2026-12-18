# 10.020 — Enforce asset and dependency permissions offline

**Status: awaiting independent review. This report does not self-approve.**

## Base / head

| Field | Value |
|---|---|
| Base (comparison) | `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` |
| Product SHA (plan default) | `999b7a9db195b078de492828cf5419fbb72f895f` (verified present, not an ancestor of base; divergent branch) |
| Candidate head | `aa37095191b3252c5c337f38679c65d0227b6912` |
| Branch | `arena/7bc4d887-szm-forge` |
| Write scope | `ai_service/assets/`, `tests/test_asset_permissions.py`, `tests/fixtures/asset_permissions/`, `docs/reports/10.020/` |

Scope files `ai_service/assets/permissions.py` and `tests/test_asset_permissions.py` were absent on both base and product SHA; this is new capability, not a port.

## Reproduction command

```bash
python3 -B -m pytest -q tests/test_asset_permissions.py
```

Executed from the repository root with a local `.venv` (Python 3.11.2, pytest 9.2.0):

```
...................                                                      [100%]
19 passed in 0.05s
```

- Test count: **19 passed, 0 failed, 0 skipped** (0 `skip` markers in the file).
- `repo_guard --scope-only` on the declared scope: `0 findings` (exit 0).

## Before / after evidence

**Before (reproduction of missing behavior):**

```bash
ls ai_service/assets/ 2>&1        # ls: cannot access 'ai_service/assets': No such file or directory
ls tests/test_asset_permissions.py 2>&1  # No such file or directory
python3 -c "from ai_service.assets.permissions import evaluate_bundle"
# ModuleNotFoundError: No module named 'ai_service.assets'
```

**After (normal user action — the three Prove scenarios replayed):**

Prove 1 — approved model referencing an unknown texture cannot be bundled:

```
bundleable=False effective=unknown
references=['unknown_texture.txt']
notices=['cannot bundle for export: effective permission is unknown',
         "  reason: dependency at 'unknown_texture.txt' is unknown"]
```

Prove 2 — replacing the texture with the approved owned file updates decision and notices:

```
before: bundleable=False effective=unknown   references=['unknown_texture.txt']
after:  bundleable=True  effective=allowed  references=['owned_texture.txt']
decisions.export.bundleable: False -> True; notices differ.
```

Prove 3 — hash mismatch invalidates cached approval:

```
matching: valid=True
tampered: valid=False reason='hash mismatch: actual content hash does not match cached approval'
          cached=3d2c6d31… actual=97d14fd8…
asset sha changed: valid=False reason='hash mismatch: cached approval sha256 does not match asset sha256'
```

Control (incorrect result the check catches): `test_control_naive_model_only_check_would_incorrectly_allow` — a naive model-rights-only check reports `export=allowed` and would bundle; the dependency-aware check correctly blocks with `effective=unknown`. This is the specific incorrect result the control catches, recorded per `szm-feature-reconstruction`.

## Source decision

| Source | Ledger reference | Decision |
|---|---|---|
| `spdx/tools-python` `validate_full_spdx_document` @ `cef432adee09dbff2eedf7e33e4aa8be7c11ccfd`, blob `71fe591205cbc166f50852d6ce851336a0a26bda`, Apache-2.0 | `docs/engineering/REUSE.md` line 105 | **Not imported.** Independent expression-syntax subset in `validate_spdx_expression` (identifiers + AND/OR/WITH + parens). Rejected behavior: full SPDX document parsing (tag-value/RDF/JSON), file-level checksum and relationship validation — out of scope for offline asset rights. Custom terms preserved alongside SPDX (`custom_terms` kept verbatim in notice bundle; unrecognized-but-well-formed identifiers return `ok=True` with an "unrecognized" reason). |
| NVIDIA SimReady Central `read_packaging` @ `51f2dcfe905d62aa8a0e33fc4570df139e2e9de4`, blob `6a78b04482d3f14b3df1a3b2fa2536f3e10223b1` | `docs/engineering/REUSE.md` line 127 | **Not imported.** Independent offline reader `read_packaging_manifest` (bytes/str/dict → normalized identity/dependencies/rights). Rejected behavior: network fetch, Hugging Face Hub download, token handling. `tests/fixtures/asset_permissions/provider_packaging.json` is a **synthetic** provider result mimicking the manifest shape; no third-party payload was fetched or committed. |
| `ai_service/evidence/` patterns (`adapter.py`, `evidence_store.py`, `spec_models.py`) | closest working path in tree | Patterns reviewed; `permissions.py` is plain stdlib (`hashlib`, `json`, `re`) with no Pydantic/fastapi dependency, so it stays usable offline without the ai_service requirements stack. No code copied. |
| REUSE asset-discovery notes (SimReady HF access denied, Toy Car credits, Panda notice, USD nested authorship) | `docs/engineering/REUSE.md` ~lines 115–140 | Motivated the conservative defaults: unknown actions cannot proceed; both registry and model layers default to `unknown` when undeclared; references to unknown/restricted payloads are always kept, never dropped. |

## Skill action

- `szm-feature-reconstruction` — traced the normal entry point (`evaluate_bundle` / `build_notice_bundle` are the integration hooks), constructed an independent comparison (naive model-only vs dependency-aware), and recorded the incorrect result the control catches (see Prove/control above).
- `review-changes` — reviewed the full `19f637b3bc..aa37095191b3` diff: 10 paths, +1126, all inside declared scope; `repo_guard --scope-only` 0 findings; no third-party payloads; fixture hashes verified against actual bytes (`test_fixture_hashes_match_actual_bytes`); deterministic outputs asserted by byte-identical JSON comparison.

## Remaining defects

1. **Pre-existing, out of scope:** `ai_service/evidence/tests/test_adapter.py` has 4 failing tests (`test_adapter_invalid_missing_file`, `test_adapter_successful_cli`, `test_adapter_nonzero_exit`, `test_adapter_timeout`) because the REA CLI binary is unavailable in this sandbox (status `unavailable` instead of `invalid_input`/`timeout`). Verified pre-existing by stashing this change and re-running: same 4 failures on clean base. Not caused by 10.020; not fixed here (would change evidence adapter behavior — register separately if desired).
2. `ai_service/evidence/` emits Pydantic v2 deprecation warnings (`json`/`parse_raw`) under pydantic 2.14 — cosmetic, pre-existing, out of scope.
3. `spdx_tools` and `nvidia` packages are not installed in this environment; both are deliberately not imported, so this is not a runtime gap for 10.020.

## Exact integration steps

1. **Entry point.** Call `evaluate_bundle(asset, action)` from the bundling/export code path (service or CLI) with the normalized asset record per the asset contract in `agent_plans/README.md`. Gate the bundle on `bundleable is True`; on `False`, surface `decision["notices"]` verbatim (they are deterministic and human-readable).
2. **Full notice output.** Where a complete artifact is required (manifest, log, review bundle), call `build_notice_bundle(asset)` and serialize with `json.dumps(bundle, sort_keys=True)` for byte-stable output.
3. **Approval cache.** If approvals are persisted, pass them through `check_cached_approval(cached, asset, actual_bytes=...)` before reuse; a `valid=False` result (any hash/package/revision mismatch) must force re-evaluation, never reuse.
4. **Registry vs model.** Populate both `registry_rights` and `model_rights` on each record; `compute_effective_permissions` distinguishes them in `reasons[].source` (`registry` / `model` / `dependency`). When only one layer is known, the other is conservatively `unknown`.
5. **Provenance.** Every dependency entry must carry `path`, `sha256` (64 lowercase hex of the actual bytes), `owner`, `revision`, `evidence`, `kind`; missing fields raise `diagnostics` and drive affected actions to `unknown` (fail-closed).
6. **Validation.** Optional `spdx` string is checked with `validate_spdx_expression`; keep `custom_terms` alongside it in any shipped notice. Optional provider manifests go through `read_packaging_manifest` offline only.
7. **No scope creep.** Do not wire this into `ai_service/main.py` endpoints or CAD service in this change; that integration belongs to a follow-up job with its own brief (10.015/10.019/10.021 touch adjacent asset paths — coordinate before overlapping edits).

## Not done here / needs independent acceptance

- Independent reviewer repeats the three Prove scenarios on a clean checkout at `aa37095191b3252c5c337f38679c65d0227b6912` (or the eventual combined SHA) and confirms the control fails when the dependency check is removed.
- No branch merge, no owner-record change, no approval self-recording — per standing constraints.

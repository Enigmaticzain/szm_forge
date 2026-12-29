# AI model and dataset acquisition

Applies to Hugging Face models, adapters, datasets, downloaded agent skills and
any research asset imported into SZM. Enforced by
`scripts/security/model_registry.py` plus gate rules MDL002/MDL003/MDL006.

## Required metadata per asset

Recorded in `security/models/<asset>.json` (copy `template.json`):

| Field | Meaning |
| --- | --- |
| `id` | canonical model/dataset id (`publisher/name`) |
| `source` + `source_url` | where it came from (official page only) |
| `revision` | immutable 40-character commit SHA (never `main`, never a tag) |
| `license` | SPDX identifier; unlicensed assets cannot be promoted |
| `format` | `safetensors`, `gguf`, `onnx`, `json`, `txt`, `md` |
| `architecture` | expected architecture(s) for compatibility checks |
| `permission_class` | `read-only-inference`, `local-fine-tune`, `evaluation-only` |
| `trust_remote_code` | must be `false` |
| `resource_limits` | max RAM / file size for the intended use |
| `files` | every file with `sha256` and `bytes` (sealed by the tool) |
| `review` | status, owner, date, notes |

## Acquisition procedure

1. Create the entry from the template and fill it from the upstream page.
2. Download into an isolated staging directory (for example
   `~/.cache/szm/assets/<id>/`) with an explicit `revision` and an
   `allow_patterns` list so no unexpected file type is fetched. Do not download
   into the repository.
3. Seal and verify — hashing only, nothing is loaded or imported:

```bash
python3 scripts/security/model_registry.py seal security/models/my-model.json \
    ~/.cache/szm/assets/my-model --write
python3 scripts/security/model_registry.py verify security/models/my-model.json \
    ~/.cache/szm/assets/my-model
python3 scripts/security/security_check.py inspect-model \
    ~/.cache/szm/assets/my-model/model.safetensors
```

## Loading rules

- `trust_remote_code=False`, always. If a model genuinely requires custom code,
  that is an owner-approved exception with: pinned revision, reviewed code,
  restricted egress and a dedicated sandbox.
- `allow_pickle=False`; never load an untrusted `.bin`/`.pt`/`.pkl`. Prefer
  `safetensors`, then `gguf`, then `onnx`.
- Load from the staging path that was verified, never straight from the network.
- Apply resource limits (memory, threads, timeouts) before loading.
- A model whose revision or hashes do not match its registry entry must not load.

## Datasets

Same gate, plus:

- licence and permission evidence recorded (a URL alone is not evidence);
- archive inspection first:
  `python3 scripts/security/security_check.py inspect-archive dataset.zip`;
- reject entries with traversal paths, symlinks, executables, or an expansion
  ratio above 200×;
- separate training and evaluation data; no evaluation rows in training;
- private or personal data must be identified and excluded;
- provenance of every split recorded in the dataset entry.

## Rejected by default

`.pkl`, `.pickle`, `.joblib`, `.pt`, `.pth`, `.ckpt`, `.h5`, `.keras` model
weights; archives containing executables; datasets with unresolved licence;
anything whose "official source" is a mirror or a re-upload.

## Honest status

- Download automation is deliberately manual: the registry verifies what a human
  or agent fetched, and no service pulls straight into a trusted path.
- SBOM entries for model files are not generated yet; the registry hash manifest
  is the current source of truth.
- Models already referenced by `ai_service` (for example local GGUF adapters) must
  be registered before they are used in a release build.

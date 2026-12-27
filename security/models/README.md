# AI model and dataset registry

Every external model, adapter or dataset used by SZM tooling needs an entry here
**before it is downloaded into a trusted location or loaded by any service**.

- One JSON file per asset: `security/models/<publisher>-<name>.json`.
- Copy `template.json`, fill it from the upstream source page, then seal it with
  `python3 scripts/security/model_registry.py seal <entry> <staging-dir> --write`.
- Verify an asset at any time with
  `python3 scripts/security/model_registry.py verify <entry> <staging-dir>`.
- `python3 scripts/security/model_registry.py list` shows review status.

Rules enforced by the tool (see `docs/security/AI_MODEL_ACQUISITION.md`):

- immutable 40-character revision, never `main` or a tag;
- every file hashed and sized, extra files are a failure;
- data-only formats (`safetensors`, `gguf`, `onnx`); pickle-family formats are rejected;
- `trust_remote_code` must be `false`;
- license and review owner recorded; unapproved entries cannot be promoted.

**Do not commit model weights, datasets or adapters to this repository.** Keep
them in a staging directory (for example `~/.cache/szm/assets/<asset-id>/`) and
commit only the JSON entry describing them.

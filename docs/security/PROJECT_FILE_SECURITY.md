# Project file and engineering asset security

Externally obtained project files, CAD models, meshes, textures, archives and
plugin packages are untrusted input.

## Implemented controls

| Control | Implementation |
| --- | --- |
| Archive validation without extraction | `scripts/security/szm_security.py::inspect_archive` (traversal, absolute paths, links, expansion ratio, entry count, single-file limit, executable content) |
| Project validation | `inspect_project_bundle` — size cap, NUL/UTF-8/JSON checks, schema_version, embedded-command rejection, external-reference and traversal reporting, archive checks for bundles |
| Model validation | `inspect_model_file` — format allowlist, safetensors header/offset validation, pickle-opcode detection |
| DXF import boundary | `cad_service/input_guard.py` — size cap, NUL check, DXF shape check, proxy/OLE/DGN rejection, embedded LISP/VBA markers, entity budget |
| Integrity manifest | `write_manifest` / `verify_manifest` for shipped artefacts |

CLI:

```bash
python3 scripts/security/security_check.py inspect-project incoming.szm
python3 scripts/security/security_check.py inspect-archive parts.zip
python3 scripts/security/security_check.py inspect-model adapter.safetensors
```

## Supported asset types

Allowed by default: `.json .dxf .step .stp .stl .obj .3mf .gltf .glb .usda .usdc
.usdz .png .jpg .jpeg .webp .svg .txt .md .csv .yaml .yml .toml .npy .safetensors
.gguf .onnx .pdf .kicad_pcb .kicad_sch .gbr .nc`.

Anything else inside a project bundle is reported (`PB008`) and requires review;
executable content is reported as a warning (`ARC010`) and must be rejected by the
importing feature unless the user explicitly imports a reviewed plugin.

## Rules for importers

1. Validate **before** parsing, never after.
2. Bound everything: bytes, entry count, uncompressed size, entity/vertex count,
   nesting depth, parser timeout.
3. Resolve paths inside the project root only; reject absolute, `..`, drive
   letters, UNC and `file:` references.
4. No implicit network access. A remote reference is displayed and refused, not
   fetched.
5. Complex parsers (STEP/OpenUSD/DXF) run in a worker process with memory and time
   limits so a malformed file cannot take down the UI or the kernel service.
6. A project file may never install software, run a command, or execute an
   embedded script.
7. Malformed input produces an error message, not a crash and not a partial write
   over the user's existing project. Writes are atomic (`tmp` + rename).
8. Preserve user work: import failures must not delete or truncate an existing
   project.

## Regression fixtures

Harmless synthetic files live in `tests/security/fixtures/` (embedded command
project, external-reference project, clean project, unsafe model stub). Hostile
archives are generated in-memory by the tests — no malicious sample is stored in
the repository.

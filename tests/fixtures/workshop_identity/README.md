# Workshop identity fixtures (job 10.023)

Synthetic inputs for `scripts/test_workshop_identity.py`. Nothing here is a
real product binary or a real frontend build: the tests assemble a package
tree that mirrors `scripts/package_bundle.sh` (`szm-forge/SZM_Forge`,
`szm-forge/new ui/dist`, `szm-forge/webui/dist`, `szm-forge/identity/manifest.json`),
tar or zip it in a temp directory, and run `scripts/verify_workshop_identity.py`
against it.

Layout:

| Path | Role |
|---|---|
| `executable/SZM_Forge.template` | Fake executable bytes. `@UI_PATH@` becomes the compiled-in frontend path (the real binary carries `<checkout>/new ui` via `SZM_REACT_UI_PATH`), `@BUILD_ID@` becomes the `SZM_BUILD_ID=` marker, `@@NUL@@` becomes a NUL byte so the strings are standalone. |
| `ui/fresh/dist/**` | Current frontend bytes (declared digest is computed from these). |
| `ui/stale/dist/**` | Older frontend bytes used under the **same file names** for the stale-UI negative control. |
| `ui/webui/dist/**` | Second frontend so a package contains both frontends; proves the CLI picks the one the executable is wired to serve. |
| `identity-manifest.schema.json` | Schema of the in-package `identity/manifest.json` written by the CI hook proposal (`docs/reports/10.023/`). |

The digest algorithm `sha256-tree-v1` is: for every file under the served
root, in ascending POSIX relative-path order, feed
`relpath + NUL + sha256_hex(file) + NUL` into SHA-256.

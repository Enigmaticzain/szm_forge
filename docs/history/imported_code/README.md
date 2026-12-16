# Archived imported code bundles

The following original root-level bundle files were moved here, without editing their contents, to make it clear that they are historical inputs rather than active application source:

| Current path | Former path | Role retained for reference |
|---|---|---|
| [`legacy-core-cmake.txt`](legacy-core-cmake.txt) | `code` | Imported CMake/C++ bundle |
| [`legacy-cpp-bundle.txt`](legacy-cpp-bundle.txt) | `code2` | Imported C++ bundle |
| [`retired-typescript-bundle.txt`](retired-typescript-bundle.txt) | `code 3` | Retired TypeScript import manifest/snapshot, including `module_*` path markers |

These files are preserved for provenance, historical review, and the repository's archive-layout check. They are **not** current CMake, React, or service build inputs; do not extract them into active source merely because old reports describe a previous integration. The current native source is organized under [`src/`](../../../src/), and the current desktop UI is under [`new ui/`](<../../../new ui/>). Refer to the [architecture overview](../../architecture/SYSTEM_OVERVIEW.md) before interpreting old bundle content.

The optional [bundle analysis utility](../../../scripts/analyze_code_bundles.py) can inspect the archive. The [integration utility](../../../scripts/integrate_code_bundles.py) defaults to dry-run and requires explicit `--write` before it modifies `src/`; review the proposed source changes and build/test implications independently. Historical reports retain original bundle names when describing the state at the time they were written.

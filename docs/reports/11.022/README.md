# 11.022 · Package identity and UI digest replay

Assignment: [agent_plans/sets/11/11.022.md](../../../agent_plans/sets/11/11.022.md) ·
report procedure: [docs/reports/README.md](../README.md) ·
prior checkpoint: [PR #133](https://github.com/Enigmaticzain/szm_forge/pull/133) at
`e222e421933f0ba4a26d34acf543528fa349df90` (blocked, no issued candidate — superseded by this
return; its evidence is carried forward).

**Two identities stay separate.**

| Identity | Revision | Role |
|---|---|---|
| Packaged build | `b820db30d80e690c9a2c93386ebfff835a00dc05` | the revision CI built and tested the Linux package from |
| Set 11 development source | `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` | the revision issued to every Set 11 worker (strict descendant of the packaged build) |
| Trusted Workshop UI digest | `5319ecf66bc6d504b97442b4c7d81365aad42bc566fd0271fd902a15c002f1c0` | `sha256-tree-v1`, declared by CI on the packaged build |
| Trusted archive digests | tar.gz `b4e4c1a6…2003bd` · AppImage `1fa74423…9cf072` | declared in [10B.001/progress.md](../10B.001/progress.md) |

## What is in this folder

| File | Purpose |
|---|---|
| `return.json` | The recorded return. Read it first. |
| `replay.py` | Executable evidence driver. Re-runnable, deterministic, writes only to its own scratch folder and `evidence/`. |
| `capture-blocker.sh` | Records why the package payload cannot be fetched from this sandbox and re-checks the toolchain probe. |
| `evidence/replay.json` | Every control, its exit code, verdict, and the failed comparison names. |
| `evidence/replay.txt` | The same run in human form (scratch paths scrubbed to `$SCRATCH`). |
| `evidence/identity-suite.txt` | The pinned identity-gate suite replayed on both issued identities, test by test. |
| `evidence/package-replay-attempt.txt` | The documented `replay.sh` attempt, the egress probe, and CI-side package metadata. |

Run the replay from any clean checkout that has the two revisions:

```sh
python3 -B docs/reports/11.022/replay.py        # 40 controls, exit 0 when all behave as required
bash docs/reports/11.022/capture-blocker.sh /tmp/blocker.txt
```

## Measured here (no package bytes needed)

`replay.py` extracts `verify_workshop_identity.py`, `write_workshop_identity.py` and
`install_desktop_linux.sh` **from `b820db30` itself** with `git show`, plus the pinned fixtures, then
assembles one clean bundle in the installed layout and perturbs only the package:

* clean bundle verifies (`exit 0`, `verdict=verified`) with `cwd=/tmp`, `GIT_*` stripped, exe-adjacent
  `ui/` layout resolved;
* refused: wrong `--build-id`, wrong `--candidate-sha`, untrusted `--declared-ui-digest`, malformed
  arguments, stale frontend bytes under the **correct file names**, one changed byte in a served
  asset, a forged manifest build id, a duplicate `identity/manifest.json`, a truncated archive, and an
  unrecognised package format;
* tampering inside the compressed stream is caught by the `.sha256` sidecar; measured rate:
  **10 of 5914** single-bit flips (0.17%) leave the served-UI digest unchanged, so the identity verdict
  alone is not an archive-integrity proof — the two checks must stay paired, as `replay.sh` pairs them;
* read-only contract held: the archive hash is unchanged after every verification and nothing is
  written outside `--extract-dir`;
* installer refusals: missing checksum file, mismatched archive digest, malformed sidecar,
  `../` traversal member, missing required runtime file, payload not covered by its own manifest,
  payload changed after its digests were written, a package declaring dirty sources — and **no**
  refusal installed a release or moved a `current` link;
* the pinned identity suite passes 25/25 on both issued identities;
* `sha256-tree-v1` agrees between the pinned product tool and an independent reimplementation;
* GitHub's own check-run annotation binds `ui_sha256_tree_v1=5319ecf6…` and
  `artifact_sha=1fa74423a9aa…` to `commit=b820db30…` — the trusted declared values in the 10B
  evidence page are real, not copied assertions.

## Not measurable in this sandbox — still open

1. **The exact downloaded package.** `gh run download 50378905011` resolves to
   `productionresultssa1.blob.core.windows.net`, which this environment's egress allowlist blocks
   (`curl` returns `000` for it, for `objects.githubusercontent.com` and for the job-log host).
   `apt` mirrors are blocked and `cmake`/`ninja`/`pkg-config` are absent, so the native
   `SZM_Forge --verify-bundle` resolver cannot be rebuilt either.
2. **The laptop launch.** `where` on this assignment is *"Perform with AI on your laptop"*. A CI
   measurement cannot substitute for it.
3. **An independent reviewer.** Same-GitHub-login self-approval is not allowed; C2 needs a distinct
   reviewer identity with artifact access.

See `return.json` → `resume` for the exact laptop commands, and
[10B.001/progress.md](../10B.001/progress.md) for the reference build and its 17 January 2027
artifact expiry.

## Findings routed onward

* **Digest reproducibility (product, low severity, in `defects`).** `new ui/build-identity.ts` writes
  a wall-clock `build_time` into `build-info.json`, and `write_workshop_identity.py` digests the whole
  served tree — including that file. The pinned revision sets neither `SOURCE_DATE_EPOCH` nor
  `SZM_BUILD_TIME` anywhere in `.github/workflows` or `scripts`. Measured consequence: byte-identical
  frontend content at the same commit yields two different `sha256-tree-v1` values depending on
  build clock. The trusted declared digest therefore exists only as one CI notice and cannot be
  re-derived from `b820db30` by a later reviewer. Proposal: pin the build epoch to the commit date, or
  exclude `build-info.json` from the digest input and bind it through `index_html_sha256`. Route to
  the [11B integrator](../../../agent_plans/sets/11B/11B.001.md). This return changes no product file.

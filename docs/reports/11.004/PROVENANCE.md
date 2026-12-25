# 11.004 report provenance

Assignment `11.004` has one accountable owner and one live PR at a time. This
folder carries the surviving evidence forward; nothing from the earlier attempts
was discarded and no earlier PR was edited, re-stamped or closed by this session.

| Step | PR | Branch | Head / commit | State of the evidence |
|---|---|---|---|---|
| 1 | [#121](https://github.com/Enigmaticzain/szm_forge/pull/121) | — | `940d3da9fe` | Blocked: the plan issued `product_sha: null` (preview only), so no product could be measured. Its return is preserved verbatim as [`return.prior-pr121.json`](return.prior-pr121.json). |
| 2 | [#149](https://github.com/Enigmaticzain/szm_forge/pull/149) | `arena/40bfa3a5-szm-forge` | `eba95e541` evidence, `de5acf3ed` return, `0634278dd` CI record, `567f07fcc` rollback correction | Resolved the blocker: full clean-state replay executed on the issued source `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`. Its measured evidence is preserved byte-for-byte as [`evidence/replay_observed.prior-pr149.json`](evidence/replay_observed.prior-pr149.json); its CI record passed on `de5acf3ed`. `[C2]` (independent replay) was requested and never run. |
| 3 | this PR | `arena/bf0f8eef-szm-forge` | see `return.json` `tested` | Replacement carrier. A session can only push its own Arena branch, so the #149 head could not be extended. The replay script was taken unchanged from `refs/tmp/pr149` (`git show refs/tmp/pr149:docs/reports/11.004/replay_pattern.py`, blob `9bb2f3778b07da4ce3576085a2bf1f3deb7797b0`) and the whole fixture was re-executed here on the issued source; the results are recorded in `evidence/replay_observed.json` (issued-base run) and `evidence/replay_observed.branch-head.json` (tested-head run) next to the preserved #149 run. |

## Why the evidence is comparable across steps 2 and 3

The issued product base for Set 11 is `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`
and the replacement branch is built on current `main`. The pattern paths are
byte-identical between the two, verified by blob comparison
(`git rev-parse <sha>:<path>`):

| Path | Blob | Issued base `6515c4fb1` | Current `main` |
|---|---|---|---|
| `cad_service/main.py` | `8d4171c4f6` | same | same |
| `cad_service/bounds.py` | `b81e2595d5` | same | same |
| `cad_service/assembly_report.py` | `1db9a304ad` | same | same |
| `cad_service/documents.py` | `d3ce1bc26c` | same | same |
| `webui/src/components/CadWorkbench.tsx` | `b44ddd0717` | same | same |
| `docs/reports/10.001/plate.json` | `537d3b4e9d` | same | same |
| `docs/reports/10.001/test_mount.py` | `a591fd4964` | same | same |

Package identity `b820db30d80e690c9a2c93386ebfff835a00dc05` (the prior Linux
package) stays distinct from both and is not substituted for either.

## Scope

Report-only. This folder is the only path this assignment writes. No product
file, test, fixture, registry or shared file was modified, and the replay runs in
a temporary document store so the product tree stays clean while it measures.

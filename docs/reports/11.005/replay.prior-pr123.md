# 11.005 · Replay record

**Status: blocked before product execution.** This is the execution record for `return.json`.

## Revision and prerequisite

- Control checkout / report base: `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`.
- Issued product SHA: none. `python3 -B scripts/plan.py --context 11.005` returned `product_sha: null` and marked the context `PREVIEW ONLY`.
- Candidate shown by the preview: `999b7a9db195b078de492828cf5419fbb72f895f`; not present in this checkout (`git cat-file -t` exited 128).
- Live dispatcher: batch 11 has no merged returns and the board says `Published handoffs: 0. Next: 10B.`
- Therefore no browser launch or product test was run. Do not interpret the source files in this control checkout as evidence from the required product revision.

## Export evidence

No owner-controlled project was saved or reopened; no USDA was downloaded. Consequently there is no export byte stream, SHA-256, parsed value, or stable-ID record to provide. This is an explicit evidence gap, not an assertion that the product passed or failed.

| Required observation | Expected | Observed |
|---|---:|---|
| Manual object remains 100 mm | 100 mm | Not run |
| Imported STEP control in USD | 0.01 m (10 mm) | Not run |
| Edited X position in USD | 0.05 m (50 mm) | Not run |
| Same stable IDs after save/reopen | unchanged | Not run |
| USD stage scale | independently parsed `metersPerUnit` consistent with the exported metre values | Not run |
| Stale/corrupt/cancelled action | prior project bytes/content unchanged | Not run |

## Exact resume protocol

Prerequisite: 10B is independently reviewed and its handoff is published; the dispatcher then issues a concrete 11.005 product SHA. Use a clean product worktree at that exact SHA, not this control checkout. Preserve owner-controlled output under this report directory, subject to the task's report-only scope.

1. Re-resolve and capture the issued revision:
   ```sh
   python3 -B scripts/plan.py --context 11.005
   python3 -B scripts/plan.py --prompt 11.005
   git cat-file -e "$PRODUCT_SHA^{commit}"
   ```
2. Install the UI's locked dependencies and run the relevant live-browser case if present at the issued revision:
   ```sh
   cd 'new ui'
   npm ci
   node_modules/.bin/playwright test tests/e2e/cad-units-usd.spec.ts --project chromium
   ```
   If that spec is absent at the issued SHA, inspect its live project path and use the actual in-product file action; do not substitute a test from another revision.
3. On the live browser project, create/retain the 100 mm object, import the 10 mm STEP, edit POS X by 50 mm, save, close/reopen in a fresh browser context, and export USDA. Record the unchanged stable IDs and the saved metre values. Exercise stale input, corrupt import, and cancellation separately and compare project content before/after.
4. Save the exact downloaded USDA bytes in this report folder. Record their SHA-256 and exact product revision. Independently parse the USDA text/metadata and report `metersPerUnit`, each prim identity, authored dimensions/extents and translation; compare numerical dimensions in a common metre frame against 0.100 m, 0.010 m, and 0.050 m with explicit tolerance. Include command output and exit codes.
5. Have a distinct reviewer repeat the comparison on the same product revision. Only then update the return status and evidence links.

## Scope

Only `docs/reports/11.005/` is changed. Product source, tests, fixtures, registries and owner records remain untouched.

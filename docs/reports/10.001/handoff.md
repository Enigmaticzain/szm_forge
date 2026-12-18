## 10.001 · Final implementation report

**Ready for independent review, not release approval.** In CadWorkbench → Std library → Insert plate with linked bolts, edit pitch, layout, count, circle radius, diameter or individual suppression. The same document drives drilling, hardware, revision-aware BOM and saved STL. The preset supports two linear or up to four polar positions; the API accepts up to 64 within geometric limits. The plate is a centered, unrotated box. Hardware is mesh-based, unthreaded, with 1 mm diametral clearance.

| Check | Observed result |
|---|---|
| Linear pitch | 40 → 45 mm; second X 20 → 25 mm, first X −20 mm |
| Suppress and reopen | 2 → 1 bolt, original ID preserved; both suppression directions tested |
| Polar center (5,4), radius 20 mm | (25,4), (5,24), (−15,4), (5,−16), no duplicate seed |
| Count and undo | 4 → 2 → 4, restored BOM and occurrence references |
| Diameter-only revision | M8 → M10 at fixed axes; STL bore radii 4.5 → 5.5 mm on both faces, 0.00001 mm rim tolerance |
| Invalid edits | Duplicate suppression, overlap, out-of-plate and nonfinite input rejected; stale report HTTP 409 |
| Chromium | Linear workflow followed by polar edit, count undo, save r4, reopen and verify all four positions passed |
| Regression replay | 24 passed in 2.05 s including prior recovery, contact and drawing fixtures, with proposed schema assertions in temporary test copy |
| Web | Scoped strict TypeScript passed; production build passed in 3.97 s |

**Reproduce:** Run `PYTHONPATH=. python -m pytest -q docs/reports/10.001/test_mount.py` with the mesh test dependencies. For browser replay, open CadWorkbench against an isolated service with `/api/cad` mapped to `/cad` and call `await verifyMounting(page)` from `workflow.mjs` using Playwright. This creates a test document. `plate.json` is the seed fixture.

**Integration limits:** Two unchanged legacy assertions expect schema 1; use `schema-test.patch` for schema 3. Apply `requirements.patch` for drawing dependencies. Both are proposals per ownership rules. Full-dashboard unrelated TypeScript diagnostics, native OCCT, desktop inspector and release-owner combined Set 9 approval remain open. No tests were removed. Earlier checkpoints follow for provenance; this table supersedes their UI limits and test counts.

---

# 10.001 · provisional integration, review required

Arena base 1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5. Dispatcher default 999b7a9db195b078de492828cf5419fbb72f895f lacked drawings. Reissued context/prompt with #87 5b1f7992c0324054ddebbedf292a5506ab6217ec and ported its three scoped files on this branch. This is not a certified combined Set 9 product.

Shared conflicts: retain #87 drawing metadata through #83 f28a003407e085e35615efa01f68f3be2e3c4980 atomic writes and #80 c0249c22b60f6b292aba4c67010310bb50fcb498 input revisions. Migrate 0–2 directly to 3. Keep #85 ab6bd780f768254c288720a3148b7476927012b8 contact routes alongside the existing report, not instead of it. Reconcile concurrent storage and inspector hooks here; #79 20f9a07a9f7e6b5b9074b3983d10f84d7ffddbbf desktop state and C++ graph are not the workbench's service caller. No second occurrence store. Integrator: apply requirements.patch and schema-test.patch to corresponding base files, retaining #85 additional tests.

Before: `_expand_items` labeled copies but had no linked cut; local bounds ignored world placement. Workbench Library → plate → specFor → DocumentStore → assembly-report, mesh and clash share `_expand_items` and `_item_placement`. Independent indexing reference: FreeCAD PolarPattern::getTransformations (LGPL 2.1), Three.js updateWorldMatrix (MIT), plan pin 86967f4b900bfefca1635a841a4810d6dd13e23f; inspected bundled files, no upstream code copied. One-based persistent keys, plate origin fixed. Mesh only; 1 mm diametral clearance, unthreaded hex bolts. API supports up to 64 linear/polar positions; UI preset edits one/two linear positions, one-step undo.

Run `PYTHONPATH=. python -m pytest -q docs/reports/10.001/test_mount.py` with mesh dependencies and pytest/httpx. Revisions 1–6: x −20/20 → −20/25 mm, quantity 2 → 1 on suppression, mount#1 retained; M8 polar center (5,4), radius 20, 4→2→4 restores BOM. XY tolerance 1e-9 mm; removed volume within 0.2% of analytical cylinders. Infinity rejected 422. M6 two-hole plate 76185.24 mm³. Prior #83 recovery, #87 drawing/fixture and #85 service tests in temporary copies plus mount: 22 passed in 2.09 s with two schema expectations updated. Unmodified service contract: 6 pass, 2 fail on literal schema 1. TSX esbuild transpilation passed. No exact kernel, browser, full TypeScript, independent desktop F25 or full F22 dashboard reproduction; no reviewer signoff. Local CPU, no native build.

## Follow-up verification (supersedes initial browser and test status)

Report and clash now share saved document resolution; an old expected revision returns 409. CadWorkbench reads the service schema, submits saved revision references and distinguishes failed rebuilds. Chromium (Playwright Core with @sparticuz/chromium, software WebGL) ran the bundled CadWorkbench component against real uvicorn routes with the API prefix mapped to /cad. No CAD responses mocked. Insert in Std library → BOM mount#2 x=20 → save r1 → blur pitch 45 → BOM x=25 → save r2 → suppress second → save r3 → undo → reopen/recompute → BOM mount#1 x=-20 only, suppression checked. Passed twice including after route changes. Not a desktop-shell test.

`PYTHONPATH=. python -m pytest -q docs/reports/10.001/test_mount.py` now covers both suppression directions, invalid edits preserving disk state, stale report, nonfinite rotations/translations and 90° rotated world bounds [18,-6,2] to [22,4,4]. Saved STL readback measures both face rims on the largest connected shell independently of reported axes (1e-5 mm). Combined temporary fixture replay described above: 24 passed in 2.11 s. `cd webui && npm run build -- --outDir /tmp/workbench-build` passed in 4.03 s. Strict TypeScript scoped to CadWorkbench and imports passed. Whole-dashboard tsc still reports unrelated files (including AssemblyBomView, KnowledgeGraphExplorer, Viewport3D); no change to diagnostics. Original schema-1 assertions remain an integrator patch per scope. No native OCCT verification or independent release signoff.

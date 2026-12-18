# Engineering starter replay

Use [10.010](../../agent_plans/sets/10/10.010.md) to reproduce the connected workflow and its failure controls. The runner uses the real File dialog, inspector, local assistant, thread generator and gearbox editor. It blocks outbound browser HTTP requests except loopback. It never injects project state or supplies simulated service replies.

## Connected run

Start the CAD service from the product root in its verified environment. For the reference machine use the Python and package versions in the [developer quick start](QUICKSTART.md). Confirm the service answers on loopback. The development server forwards `/api/cad/*` calls to `/cad/*` on port 8010.

```sh
python3 -B -m uvicorn cad_service.main:app --host 127.0.0.1 --port 8010
```

Run these commands from a second shell in a clean checkout with the UI dependencies and Playwright browser installed. Omit the revision assertion only while debugging local changes. The full commit label binds the startup badge to the intended build. The requested revision, displayed badge and served HTML SHA-256 accompany the measurements.

```sh
cd "new ui"
export SZM_STARTER_REVISION="$(git rev-parse HEAD)"
export SZM_STARTER_EVIDENCE_DIR="$(mktemp -d)"
export SZM_STARTER_STRICT=1
node_modules/.bin/playwright test engineering-starter --reporter=line --retries=0
```

When the UI is already running, set `SZM_PLAYWRIGHT_BASE_URL` to its loopback origin before running the test. To run against the installed desktop, also set `SZM_PLAYWRIGHT_REQUIRE_NATIVE_IDENTITY=1` and run `build-identity.spec.ts` with the starter. Native runs probe the package's own `/api/cad` routes. Use the matching packaged service and dependency environment. An independent direct kernel run alone cannot verify the UI proxy or installed bytes.

A strict connected run must report **four passes, zero failures and zero skips**. Inspect the measurement ledger and the linked job artifacts. The deliberate hidden-button test has an expected red gate tagged N1. A missing mandatory control in the release journey, an unavailable service, a stale build or a failed measurement prevents release. A developer run without strict mode can diagnose blockers on an incomplete build. Its skips cannot be counted as release passes.

## What to verify

| Stage | Independent observation |
|---|---|
| S0–S2 | Begin with empty browser storage. Capture the build ID and digest. Compare the Command Center CAD kernel row with the service response. Record exact B-Rep or mesh fallback explicitly. |
| S3–S4 | Open the mixed-unit example. Measure the 100 mm block and 10 mm imported witness using the actual inspector. The physical ratio is 10 to 1. |
| S5–S6 | Assign AISI 1020 steel to the analytical block. Compare the displayed mass against volume in mm³ times density in kg/m³ divided by 1,000,000. Select the same block in the assistant and compare its local result. Author a separate 10 mm cube and verify its material and service mass. |
| S7–S8 | Double the large block width to 200 mm. Its volume and mass must double. Download, reopen in a fresh browser profile and verify native storage units, the independent cube and the saved material. The STEP witness keeps its metre frame. |
| S9 | Pin 48 teeth, preview 32, then apply the comparison. Verify 240 and 360 RPM. Check direct editing and fresh-profile reopening in the companion controls test. |
| S10 | Inspect an M8 axial section from the live generator. Verify the measured pitch is 1.25 mm. |
| X1 | Independently POST a 10 mm cube with an explicit density of 7800 kg/m³. Expect 1000 mm³ and 7.8 g. Double one dimension for 15.6 g. This fixture density is separate from the catalogue value. |
| N1 | Hide the existing Save project file button. The same gate must report its absence with the step, tested revision and responsible owner. |

## Service unavailable

Stop the CAD service for this isolated replay. Keep the UI running and reachable. For a development server with a custom CAD origin, set `VITE_CAD_SERVICE_URL` when starting Vite and use the same address in `SZM_CAD_SERVICE_URL` for the test.

```sh
cd "new ui"
SZM_STARTER_SERVICE_OFF=1 SZM_STARTER_STRICT=1 \
  node_modules/.bin/playwright test engineering-starter --reporter=line --retries=0
```

This mode selects only the degradation test. It must report **one pass, zero failures and zero skips**. A reachable CAD service fails its prerequisite. Confirm the actual CAD kernel row shows unavailability, local editing and saving retain 42 mm, and the assistant responds without inventing a computed result.

## Evidence

Keep generated traces and screenshots outside source control. Review them for sensitive information before sharing. Attach the tested product SHA, exact commands, observed values, service mode, package hash, first failing step and pass/fail/skip counts to the integration report. A source run demonstrates behavior only for that checkout. Repeat the connected and degradation checks against the distributed build before marking F27 closed.

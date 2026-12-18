# Assignment 001 — baseline evidence and handoff

**Not a qualified freeze.** This records a candidate, not release-owner acceptance. The immutable base commit is `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41` (tree `765ab5621275a1a53ca0ade3fd7a96eff86a7ea1`); fetched main was identical and `git merge-base --is-ancestor` exited 0. The assignment planning baseline and fetched main differ by zero commits. Initial doctor reported one clean worktree on this task branch. The roadmap's older accepted PR 16 SHA is historical, not the selected base. `manifest.json` contains the qualification blockers and owner mapping.

## Scope and review of existing work

Inspection used `gh pr view 19/22` and paginated PR file APIs. Complete API path lists are in `pr19-paths.txt` and `pr22-paths.txt` (captured against the head SHAs in the manifest; compare afresh if heads move). PR 19 contains mechanical joints, ports, BOM, library, endpoints, tests and root integration; it is not merged. PR 22 proposes moving `new ui` to `desktop-ui` on a different integration base; it is not merged and its file list also includes changes relative to that base. Do not blindly cherry-pick either. Both touch `.gitignore` and `CMakeLists.txt`; root CMake integration belongs to Plan 00/release integrator, subject to owner confirmation. Mechanical internals belong to Plan 03; shared AI route registration to Plan 00; shell decisions to Plan 01/00. No external source code was copied.

## Reproduction on the pinned base

Use a separate, clean checkout of the base above and check `git rev-parse HEAD` and `git rev-parse HEAD^{tree}` against the values above. The evidence files themselves are on the task PR, not in that base. Node 22, Python 3.11.2, Debian 12 x86_64 were used; CI uses Python 3.12 and Ubuntu 24.04. No reference-machine hardware qualification was performed.

```sh
python3 scripts/forge_dev.py doctor
PUPPETEER_SKIP_DOWNLOAD=1 npm --prefix 'new ui' ci --no-audit --no-fund
python3 scripts/forge_dev.py check ui --run
python3 -m venv .venv
.venv/bin/pip install -r /path/to/python-dependencies.txt
PYTHONPATH="$PWD:$PWD/ai_service" .venv/bin/python -m pytest tests/test_cad_service_contract.py ai_service/tests/test_cad_bridge_contract.py ai_service/tests/test_cad_bridge.py -q --tb=short
CI=1 python3 scripts/forge_dev.py check e2e --run
bash scripts/smoke_desktop_linux.sh build-final/SZM_Forge
python3 scripts/agent_handoff.py --task 001
```

Use this directory's `python-dependencies.txt` at the indicated path. It is the observed environment freeze, not a wheel/hash lock; dependency and platform availability can change. `npm ci` uses the base's `new ui/package-lock.json`. Puppeteer browser download was deliberately skipped; e2e requires Playwright's separately installed compatible Chromium. The initial CAD command failed for missing uvicorn; the retry after installing it passed 10 tests with one entire real-kernel integration module skipped. The service reports manifold mesh fallback, not STEP capability. `frontend.txt` has jsdom canvas warnings despite 140 passing tests. These do not demonstrate rendering in a browser.

## Clean-profile and package gate

`desktop-smoke.txt` records an attempted clean-profile smoke: exit 2 before creating the temporary profile because the desktop executable was absent. Thus there is **no successful clean-profile launch log**. The base's `scripts/smoke_desktop_linux.sh` creates isolated HOME/XDG state when the executable and display or xvfb exist; run it against both the built executable and AppImage in the pinned release workflow. Do not interpret a missing executable or browser as a pass. The e2e failure shows Playwright could not start Chromium, not that application workflows passed or failed.

The exact Linux packaging procedure is `.github/workflows/full-build-release.yml` at the pinned SHA: Ubuntu 24.04, install listed native dependencies, Node 22 and both UI builds/tests, Python service checks, full desktop CMake flags, build/CTest, clean-profile desktop smoke, `scripts/package_bundle.sh --build-dir build-final --output-dir dist`, optional linuxdeploy AppImage and packaged smoke. Use the workflow itself as the authoritative full command listing and conditional rules. This environment lacks CMake, xvfb, desktop build, Playwright Chromium and exact CAD kernel. Full build, CTest, release package and packaged smoke were not run.

## Independent acceptance and reservations — open

A second agent must check out the candidate SHA independently, confirm the base tree, build/start the same interface in a clean profile, rerun the checks with the real kernel and record observed results on that SHA. No independent review has occurred. The release owner must name a primary and fallback and confirm reservations for **each** VR headset, AR device, Linux machine, domain reviewer and rights-cleared measured dataset/lab. All are unassigned, not reserved; no contacts or availability were invented. The release owner also needs to approve the integration owner and any later promotion.

## Continuation checkpoint (2026-12-12)

The same agent made a **sparse**, shared-object second checkout, detached at the base, and verified its commit and tree. Commands:

```sh
git clone --shared --no-checkout --no-local . build-assignment001-checkout
git -C build-assignment001-checkout sparse-checkout init --no-cone
printf '/new ui/\n/data/knowledge/\n' > build-assignment001-checkout/.git/info/sparse-checkout
git -C build-assignment001-checkout checkout --detach 01ec4673050d1b47bb5f8c9ba3a04b2523cbda41
PUPPETEER_SKIP_DOWNLOAD=1 npm --prefix 'build-assignment001-checkout/new ui' ci --no-audit --no-fund
HOME=$(mktemp -d) npm --prefix 'build-assignment001-checkout/new ui' run dev -- --host 0.0.0.0 --port 3101 --strictPort
# In another shell, curl http://127.0.0.1:3101/ and /src/main.tsx
npm --prefix 'build-assignment001-checkout/new ui' run build
```

HTTP evidence is in `second-checkout-http.txt` and build output in `second-checkout-build.txt` (exit 0; build has warnings). The actual initial sparse specification included only `new ui`: Vite served HTML and the entrypoint but pre-transform reported missing `@kb` imports. Adding `data/knowledge` fixed the sparse checkout and the production build passed. HTTP checks preceded that correction and do not establish that a browser rendered the UI. The build can modify the checkout's tracked dist; inspect status before reuse. This is not an independent reviewer or full clean-profile desktop verification.

At the captured snapshot, [GitHub Actions full-build job](https://github.com/Enigmaticzain/szm_forge/actions/runs/48954154098/job/150568088163) on candidate `ede8862b82440d891bbc6d114548cca0809ef2ba` reported successful frontend build/test (including Playwright), CTest, clean-profile desktop smoke and tar bundle steps; AppImage packaging was in progress. `github-full-build-job.json` is the API step-status snapshot, not the underlying smoke log. The sandbox could not retrieve the raw Actions logs (redirected log host unavailable), so inspect the linked job for actual smoke output. Other candidate CI jobs (C++ engine, React frontend, Python AI engine and integration verify-stack) reported success. These CI results are on the earlier candidate SHA, not on this subsequent evidence-only commit; recheck current PR checks for the latest SHA. The local failures, exact-kernel skip, independent review and resource reservation blockers above remain unresolved. Next: inspect the final Actions result/log and AppImage smoke, have a second agent rerun on the final head, and obtain all owner confirmations before qualification.

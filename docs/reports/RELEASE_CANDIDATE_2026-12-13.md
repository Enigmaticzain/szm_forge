# SZM Forge release candidate report — 2026-12-13

**Disposition: draft candidate for review; not ready for merge or promotion.**

## Candidate and scope

- Repository: `Enigmaticzain/szm_forge`
- Verified base: `main` at `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`
- Tested integration code: `1fe3f14b923220be411198097f847ae93693ab15`
- Agent A release integration `9a6577cbde105abc64bcfb2ba58d53b1cbfa9362` is an ancestor; its branch and PR #44 were not rewritten.
- The current candidate adds a docs-only schedule update at `197c46ce7af097e680029b2330c80371c9f79a8b`. The native build and package below correspond to code SHA `1fe3f14b9`; the docs commit changes no executable or UI source.
- No changes were pushed to `main`, and the installed application and original worktrees were not modified.

The integration line combines the reviewed CAD repair/metrology work, canonical part contract, DXF scale handling, persistence and recovery safeguards, catalogue/thread traceability, exact sketch extrusion, mass properties, world-frame bounds, material-aware BOM reporting, and the dashboard thread workflow. It also includes Agent A’s build identity, launch, package, installer, and quick-start changes. A regression was fixed so mesh-native STEP exports return a structured capability error instead of a plain string.

## Verification evidence

### Native desktop

Full desktop configure/build and CTest passed from the tested code SHA:

```text
Configure: rc 0
Build:     rc 0, --parallel 2
CTest:     15/15 passed
```

The full local build log is retained outside the repository; no machine-local path is published.

Build settings match `.github/workflows/full-build-release.yml` with the host’s `PKG_CONFIG_PATH` shim and repository-pinned GLFW/ImGui gitlinks. The sparse checkout lacks optional Three.js; CMake warned about that, but the full build passed.

Build artifact hashes:

- `build-final/SZM_Forge`: `a37c707e86189277e58c9d1265bf7370da29ace1b43693fbc277b3323f8a8316`
- Desktop UI `index.html`: `b733be381e27aac962746a818e7d783e09dad0f3946a795d768b67aee81f5d9b`
- UI build manifest: `d0c60cb3f75cf1c1823adb6a2192b3eae939f31cb0d5c4a60b0b4c1e543a1627`

The app reported native and UI commit `1fe3f14b9`, matching served UI bytes, and an empty identity warning.

### Application and package

- `new ui` Vitest: 36 files, 244 tests passed.
- CAD exact-kernel suite: 96 passed, 324 subtests passed.
- CAD mesh suite: 91 passed, 5 exact-only skipped, 324 subtests passed.
- The mesh-native STEP capability regression passed on both backends.
- Dashboard Vite build passed (5,603.60 kB output); backend Jest passed 8/8.
- Built bundle: local verification artifact (16 MB); SHA-256 `99f2a5b1b9db2e4808a34637d48ea104f4021a307b6447c16808717b126d81b6`.
- Installer validation used an isolated HOME/XDG profile and verified the versioned release symlink and desktop entry.
- Packaged launch from `/tmp` passed API, root UI, `Cache-Control: no-store`, and identity checks. A bwrap run with the source checkout hidden also verified the packaged API/UI and matching manifest. Detailed logs and profiles are retained locally outside the repository.

The generated dashboard bundle differed from the tracked `webui/dist/index.html`; the tracked file was backed up and restored after packaging. Because packaging occurred while the generated file was present, `BUILD-IDENTITY.txt` records `source_dirty=1`; native and desktop UI identities are clean and match.

## Failed or incomplete gates

The browser smoke is not green. `scripts/smoke_desktop_linux.sh` runs the full Playwright suite while its app process has a 120-second timeout. Locally the suite takes over two minutes, so one run lost the API partway through. With the app allowed to run for 600 seconds, all 8 tests completed: 6 passed and 2 failed:

1. `cad-units-usd.spec.ts` timed out after 5 seconds waiting for the STEP import toast. The failure snapshot shows the import result appearing, so this looks like a timing-sensitive assertion; it still needs a passing rerun.
2. `project-file.spec.ts` (“creates a part, shares it with assembly, and reopens its project in a fresh browser”) hit a local 60-second timeout. This resembles the previously recorded local flake, but remains an open gate.

Do not characterize the complete desktop/E2E smoke as passed. The broader WebUI typecheck also retains known diagnostics outside the edited workbench components.

## Release blockers

- **Assignment 007 / PR #25:** only a blocker report is available; no mixed-unit viewport/picking implementation has passed the real interaction checks.
- **Assignment 015 / PR #37:** `PlateSpec`/`PlateHistory` does not match the integrated `ExtrusionSpec` history contract. No deliberate adapter or independent source/receiver fixture exists. PR #37 was not merged.
- **Assignment 020 / PR #39:** depends on blocked 015 and was not merged.
- **PR #19:** not merged wholesale; its branch contains a broad destructive rewrite, unrelated deletions, and generated build artifacts, and its mechanical BOM contract is not the integrated CAD BOM/density contract.
- **Package data parity:** the bundle contains the knowledge data but omits `machine_data/`. The native ML initializer reads `./machine_data`; the source launch ingested three sample datasets, while the package launch did not. Code-8 examples are also absent from the bundle but are reported as optional by the app. Packaging ownership should resolve whether to bundle these assets or provide an executable-relative data path.
- **Reproducible native dependencies:** repository gitlinks are GLFW `7482de6071d21db77a7236155da44c172a7f6c9e` and ImGui `a31071573b34d7b7e2e9e23857070e1f881b4ade`; the release workflow instead clones GLFW 3.3.10 and ImGui `b61e56346a92cfcaf1f43a545ca37b0b32239654`. CI and local builds should use one pinned source.
- No independent reviewer has rerun the combined candidate. The 001–020 schedule marks implemented work **In review** and 007/015/020 **Blocked**; nothing is marked Accepted.

## Follow-on repair branch

The hashes and failure counts above describe the historical candidate build only; they are not evidence for the subsequent release-repair branch. The repair branch is based on the verified candidate tip and addresses the documented blockers with scoped fixes: explicit metre-default sketch preview depths plus explicit millimetre units, native bridge unit normalization, authoritative network errors, Node sketch forwarding, toast lifecycle/accessibility, dashboard type narrowing, executable-relative sample data, candidate-owned state paths, build-tree UI packaging, and installer content/checksum validation.

The repair adds a Git-tracked runtime allowlist, a separate exact-CAD and mesh-only environment, downloaded-tarball route/browser checks, isolated installer A/A/B/rollback tests, and full-desktop smoke deadlines. The exact repair SHA, rerun results, artifact digest, and Actions links are recorded in the stacked draft repair PR; this historical report intentionally does not pin a moving branch tip.

## Recommendation

Keep this as a review branch, not a release or mainline promotion. Assignments 007/015/020 remain blocked pending their separate acceptance evidence. Obtain independent review before merge. The repair branch does not close PR #44 or alter Agent A’s branch; only the release owner may approve promotion.

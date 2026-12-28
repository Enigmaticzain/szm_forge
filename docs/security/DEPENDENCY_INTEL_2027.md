# Supply-chain campaign intel (verified 2026-12-27)

Authoritative sources used, with the indicator families encoded in
`security/security-policy.json` → `shai_hulud`:

| Source | What it contributed |
| --- | --- |
| CISA alert, 2025-09-23 (npm ecosystem compromise) | original Shai-Hulud behaviour, credential harvesting, dependency-review guidance |
| Microsoft Security, Shai-Hulud 2.0 guidance | preinstall hook, Bun runtime, `setup_bun.js`/`bun_environment.js`, self-hosted runner registration |
| CSA Singapore advisory AD-2026-009 (2026-08-06) | CHAINDROP wave, affected versions (keyv, cacheable, flat-cache, cache-manager, …), IOCs |
| Snyk analysis, 2026-05-11 | Mini Shai-Hulud / TanStack, `pull_request_target` + cache poisoning + OIDC extraction, forged SLSA provenance |
| Public wave timeline (Nov 2026 retrospective) | TanStack (May 2026), AntV (May 2026), Miasma (June 2026), CHAINDROP (Aug 2026), September 2026 resurgence |

Indicators tracked automatically:

- affected package versions (exact list in the policy file);
- compromised namespaces (`@tanstack/`, `@mistralai/`, `@uipath/`, `@squawk/`,
  `@draftlab/`, `@draftauth/`) — any version is an error;
- watch-list namespaces (`@tanstack/`, `@mistralai/`, `@cacheable/`) — reported
  for provenance review;
- git/codeload-resolved npm dependencies (the fork-based delivery pattern);
- persistence file names: `setup_bun.js`, `bun_environment.js`,
  `router_runtime.js`, `math_init.js`, `Math_Symbol.js`; paths
  `.claude/setup.mjs`, `.claude/router_runtime.js`;
- network indicators: `npm-cache.com`, `pypi-get.com`, `js-mirror.com`,
  `eth-mainnet.nodereal.io`, `go.getblock.io`, `eth.llamarpc.com`.

## Comparison result for this repository

| Area inspected | Result |
| --- | --- |
| 7 active `package-lock.json` files | **No matching evidence** — no affected versions, no compromised namespaces, no git-resolved dependencies |
| `codes/` vendored snapshots | contain historical `keyv`/`flat-cache`/`file-entry-cache`/`cacheable-request` versions; **not installed, not executed**; excluded by policy |
| Persistence filenames/paths in tracked files | none found |
| Network indicators in `scripts/` and `.github/` | none found |
| `.claude/settings.json` hooks | reviewed: two `code-review-graph` hooks, no network calls, no `setup`/`router_runtime` artefacts |
| Python dependency definitions | no index overrides, no URL/VCS dependencies |

Classification for this repository as of 2026-12-27:
**No matching evidence in inspected material** for the packages we can see, and
**insufficient evidence** for anything that ran outside this environment (local
laptops, CI history before this audit, SZM_AI). Absence of indicators is not proof
of safety.

## Refresh procedure

1. Re-read the four sources above (dates change; new waves appear).
2. Update `affected_versions`, namespaces, persistence names and network
   indicators in `security/security-policy.json`, including `verified_on`.
3. Re-run `python3 scripts/security/security_check.py shai-hulud`.
4. If a new indicator applies to a package you use, follow
   [INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md) instead of just editing the file.
5. Record the new verification date here.

# Dependency policy

Applies to npm/JavaScript, Python and C++/CMake dependencies in SZM Forge, and to
SZM_AI where the same tooling applies. Enforced by
`scripts/security/security_check.py` (rules NPM*, PY*, CMAKE*).

## Universal rules

1. One dependency source per ecosystem: `https://registry.npmjs.org/` and
   `https://pypi.org/simple`. Any other index, git URL, tarball URL or `file:`
   path is an error unless an expiring exception exists.
2. A lockfile is committed for every active package manifest. Installs in CI use
   `npm ci` / hash-verified `pip install`.
3. New install-time code execution (npm lifecycle scripts, Python build steps that
   fetch content, CMake downloads) needs a recorded decision in
   `security/security-policy.json` or `security/exceptions.json`.
4. A dependency update is a reviewable change: the PR must show what changed and
   why, not just "bump".
5. Vendored reference trees (`codes/`, `external*/`, `archive/`) are **not**
   dependencies. They are never installed, never built, and excluded from policy
   checks and from the incident indicator scan (documented in the policy file).

## npm / JavaScript

Active trees audited: `new ui/`, `webui/`, `webui/backend/`,
`src/WebViewer/react-app/`, `experimental/autonomous-ai-ui/`,
`experimental/visualization-ui/`, `webui/website/`. All have a committed
`package-lock.json` (checked each gate run).

| Rule | Meaning |
| --- | --- |
| NPM001 | active manifest without a lockfile |
| NPM003 | dependency resolved from a git/http source outside the trusted registry |
| NPM004 | package with an install script that is not on the reviewed allowlist |
| NPM005 | lockfile too old / missing integrity metadata |
| NPM006 | resolved package without an integrity hash |
| NPM007 (info) | direct dependency declared with a floating range (the lockfile still pins it) |

### Controlled acquisition procedure

```bash
cd "new ui"                       # or the workspace you are changing
npm ci --ignore-scripts           # deterministic; no dependency code executes
npm audit --package-lock-only --audit-level=high
# Inspect what would be added before accepting anything:
npm install --package-lock-only <pkg>@<exact-version>
git diff -- "new ui/package-lock.json"   # review every added/changed entry
```

Rules of thumb:

- Prefer the standard library, then an existing dependency, then a maintained
  package with a real maintainer history.
- Never add a dependency whose install script you have not read. When a package
  genuinely needs one (`esbuild`, `fsevents`, `puppeteer` today), add it to
  `dependency_lifecycle_allowlist` with the reason, and install it in an isolated
  job (`PUPPETEER_SKIP_DOWNLOAD=1`, native binaries from the registry).
- `npm ci` (not `npm install`) in CI; never commit `node_modules`.
- Dependabot alerts and dependency review must be resolved or explicitly
  deferred before a release.

### Known runtime specifics

- `new ui` uses `puppeteer` (browser download) and `esbuild` (platform binary).
  Both are allowlisted; a new one is not.
- `fsevents` is macOS-only and never executes on Linux CI.

## Python / scientific stack

Definitions: `ai_service/requirements*.txt`, `ai_service/requirements/*.txt`,
`ai_service/pyproject.toml`, `cad_service/requirements*.txt`.

| Rule | Meaning |
| --- | --- |
| PY001 | untrusted index (`--extra-index-url`, `--index-url`, `--trusted-host`) |
| PY002 | URL/VCS/editable dependency |
| PY003 (warning) | requirement not exactly pinned (`==`) |
| PY005 | `-r` reference to a missing file |

### Reproducible environments

```bash
python3 -m venv .venv-isolated
. .venv-isolated/bin/activate
python3 -m pip install --upgrade pip
# Resolve once, then pin every version (and hashes where practical):
python3 -m pip install -r ai_service/requirements/base.txt
python3 -m pip freeze --all > ai_service/requirements/locks/base.lock.txt
python3 -m pip download -r ai_service/requirements/base.txt -d /tmp/wheels
sha256sum /tmp/wheels/* > ai_service/requirements/locks/base.hashes.txt
```

Guidance:

- `base.txt` / `cad_service/requirements.txt` are the supported runtime sets; pin
  those first when touching versions.
- GPU/CUDA group files contain platform-specific pins; freeze them per platform
  and record the platform in the lock header.
- Separate solver stacks: FEA/CFD/optimisation environments are created on their
  own (see `scripts/verify_stack.py`), never merged into one global interpreter.
- Native wheels are accepted only from the trusted index; a wheel built locally
  must come from a reviewed source tree.
- `pip-audit` runs weekly and at release (`.github/workflows/security-gate.yml`).

## C++ / CMake / native

| Rule | Meaning |
| --- | --- |
| CMAKE001 | `FetchContent`/`ExternalProject`/`file(DOWNLOAD)` without an integrity hash |
| CMAKE002 | git dependency pinned to a branch or tag instead of a commit SHA |
| CMAKE003 | download piped into a shell |
| CMAKE004 (warning) | binary download without a nearby checksum |

Current state (`CMakeLists.txt`):

- `nlohmann/json` v3.11.3 and `cpp-httplib` v0.14.3 are fetched from immutable tag
  archives with `URL_HASH SHA256=…`. Hashes were computed on 2026-12-27 from those
  exact archives; recompute with `curl -fsSL <url> | sha256sum` after an
  intentional upgrade and record both URL and hash in the same commit.
- Submodules `external/glfw` and `external/imgui` must be pinned to commit SHAs by
  their own repositories; verify with `git submodule status` before a release.
- Prefer distribution packages (`libeigen3-dev`, `libglm-dev`) where the version in
  the target distribution is acceptable; document the version.

Compiler/linker hardening flags are evaluated separately from dependency policy;
do not enable ABI-changing flags without a full build validation.

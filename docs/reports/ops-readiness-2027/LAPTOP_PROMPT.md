# Prompt for the laptop agent

Paste everything below into an agent with a terminal on the reference Linux laptop.

---

You are running SZM Forge acceptance work on my Linux laptop. Repository: https://github.com/Enigmaticzain/szm_forge. Some of this work only counts when it runs on real hardware.

## Rules

- `AGENTS.md` in the repository governs this work. Read it first.
- Work only in the folders named below. Do not touch my existing SZM Forge installation, its launchers or its data.
- Ask me before using `sudo`, installing a toolchain, downloading more than about 500 MB, or deleting anything. Virtual environments, pinned requirements and `npm ci` are already approved.
- Never delete branches, force-push, squash, approve your own work or edit acceptance records.
- Never record a skipped, blocked or unrun check as passed. Never fill a reviewer row (`[Cn] … reviewer …`) for your own work.
- If your terminal is a Snap app, first run `unset LD_LIBRARY_PATH GTK_PATH GIO_MODULE_DIR`.

## 1. Check the machine

```sh
uname -m; lsb_release -ds; free -h; df -h ~
glxinfo -B; python3.12 --version; node --version; gh auth status
```

Needed: x86_64, an OpenGL core profile of 4.5 or later, Python 3.12, Node 22 and a signed-in `gh`. Ask me before installing anything missing. The system packages are usually `xvfb xauth mesa-utils python3.12-venv libgl1 libgtk-3-0 libwebkit2gtk-4.1-0`. Record the real hardware in every report.

## 2. Save the test package first: it expires on 17 January 2027, 20:43 UTC

```sh
git clone --filter=blob:none --no-checkout https://github.com/Enigmaticzain/szm_forge.git ~/szm-acceptance
cd ~/szm-acceptance
git sparse-checkout init --no-cone
printf '%s\n' '/*' '!/codes/' '/codes/entt-main/' > .git/info/sparse-checkout
git checkout main
gh run download 50378905011 --repo Enigmaticzain/szm_forge --name szm-forge-linux-x86_64 --dir ~/szm-package-b820db30
gh run download 50378905011 --repo Enigmaticzain/szm_forge --name szm-forge-resource-bench --dir ~/szm-bench-b820db30
bash docs/reports/10B.001/replay.sh ~/szm-package-b820db30
```

The script checks all three digests, the build identity, reinstall, a damaged archive and rollback. Keep a second copy of the package folder on another disk. The script writes evidence to a private folder under `/tmp`: copy it somewhere permanent. If any digest differs, stop and tell me.

The tested product is commit `b820db30d80e690c9a2c93386ebfff835a00dc05`. The Set 11 development source is `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`. Keep the two identities separate.

## 3. Install a private copy

```sh
P=~/szm-acceptance-app
bash scripts/install_desktop_linux.sh ~/szm-package-b820db30/szm-forge-linux-x86_64.tar.gz --prefix "$P" --no-desktop-entry
"$P/current/run-web.sh" --install-only
ss -ltn | grep -E ':(8000|8010)\b'
```

The last command must print nothing. If a port is busy, find out what owns it and ask me. A stale server can answer for the candidate.

## 4. Start the app

The desktop does not start the CAD service. In one terminal:

```sh
P=~/szm-acceptance-app
cd "$P/profile/data"
SZM_CAD_DOCUMENT_DIR="$P/profile/data/cad-documents" PYTHONPATH="$P/current:$P/current/ai_service" \
  "$P/profile/venvs/cad-exact/bin/uvicorn" cad_service.main:app --host 127.0.0.1 --port 8010
```

In another:

```sh
~/szm-acceptance-app/current/run-desktop.sh
```

Then confirm the identity:

```sh
curl -s http://127.0.0.1:8000/api/status | python3 -m json.tool
```

The commit must be `b820db30…`, and `same_commit_as_native` and `manifest_matches_served_bytes` must be `true`. If the AppImage cannot mount, run it with `--appimage-extract` and use `squashfs-root/AppRun`.

## 5. Run the Set 11 laptop jobs, one at a time

Order: **11.022, 11.001, 11.024, 11.023, 11.003**. Get each brief from the dispatcher and follow it:

```sh
cd ~/szm-acceptance
git fetch --no-tags origin main && git show FETCH_HEAD:scripts/resume.sh | bash -s -- 11.022
```

Existing PRs: #133 (11.022), #128 (11.024), #137 (11.023), #134 (11.003). Read their comments and returns, then continue that branch; do not open a duplicate. Ask me if its owner still seems active. 11.001 has nothing on GitHub: first look for an unfinished local checkout or `docs/reports/11.001` on this laptop and preserve it.

One job means one branch, one PR and one `docs/reports/<ID>/return.json`. Follow `docs/reports/README.md`. Offline or fixture results do not prove live-provider or hardware results.

## 6. Evidence and reporting

For every check record the command, exit code, measured values with units, the failing control and the product SHA. Remove home paths, user names and tokens before committing.

Where a brief has a reviewer row, it stays `not-run` until a different agent or person replays it, so the return may have to stay `working`. That is expected.

Finish by telling me, per job: the PR link, what passed, what failed, what was not run, and what you need from me.

## Optional, only if I ask: check the dev-mode fix

This needs a local build of PR #152 or of `main` after it merges (a full toolchain: ask first; see `docs/development/QUICKSTART.md` section 4, which limits the build to two jobs). Start another Vite server on a different port, run `SZM_UI_DEV=1 ./build-final/SZM_Forge`, close the app, and confirm that the other server is still running and port 5173 is free.

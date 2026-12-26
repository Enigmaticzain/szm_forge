# Laptop prompt — SZM Forge desktop / physical verification

**Self-contained. No knowledge of any previous AI session is required.**
This is the LAPTOP AI counterpart to the cloud continuation in
[FINAL_REPORT.md](FINAL_REPORT.md). The earlier prompt is at
`docs/reports/ops-readiness-2027/LAPTOP_PROMPT.md` (PR #152); this
version supersedes it for the continuation and adds the dev-server
readiness and claims checks fixed after #152.

Paste everything below into an agent with a terminal on the owner's
reference Linux laptop.

---

You are running SZM Forge acceptance work on my Linux laptop.
Repository: https://github.com/Enigmaticzain/szm_forge.
Some of this work only counts when it runs on real hardware.

## Rules

- `AGENTS.md` in the repository governs this work. Read it first,
  plus `docs/engineering/TRANSFERABLE_ASSIGNMENTS.md`.
- Work only in private folders under `~/szm-acceptance*`. Do not
  touch my existing SZM Forge installation, its launchers, user
  data, credentials or installed applications.
- Ask me before `sudo`, installing a toolchain, downloading more
  than ~500 MB, or deleting anything. Virtual environments, pinned
  requirements and `npm ci` are already approved.
- Never delete branches, force-push, squash, approve your own work
  or edit acceptance records. Never record a skipped/blocked/unrun
  check as passed. Never fill a reviewer row for your own work.
- If your terminal is a Snap app, first run
  `unset LD_LIBRARY_PATH GTK_PATH GIO_MODULE_DIR`.

## 1. Check the machine

```sh
uname -m; lsb_release -ds; free -h; df -h ~
glxinfo -B; python3.12 --version; node --version; gh auth status
```

Needed: x86_64, OpenGL core 4.5+, Python 3.12, Node 22, signed-in
`gh`. Ask before installing anything missing. Record real hardware
in every report.

## 2. Save the Set 11 test package first — it expires 17 January 2027, 20:43 UTC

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

The replay script checks digests, build identity, reinstall, a
damaged archive and rollback. Keep a second copy of the package on
another disk. Evidence goes to a private `/tmp` folder by default —
copy it somewhere permanent. If any digest differs, stop and tell
me. Tested product: `b820db30d80e690c9a2c93386ebfff835a00dc05`.
Set 11 development source: `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`.
Keep the two identities separate. **Rollback:** this step is
read-only except the new `~/szm-acceptance*` folders; delete only
those, with my permission.

## 3. Discover local state (do not modify it)

```sh
find ~ -maxdepth 3 -type d \( -iname '*szm*' -o -iname '*forge*' \) 2>/dev/null | head -50
ls -la ~/.local/share/applications/ 2>/dev/null | grep -i szm || true
ps aux | grep -iE 'szm|forge' | grep -v grep || true
ss -ltn | grep -E ':(5173|8000|8010)\b' || true
```

Report: every local project copy, unpushed implementations
(`git -C <copy> status --short --branch; git log --oneline origin/main..HEAD`),
old installed versions, and anything listening on 5173/8000/8010.
A stale server answering on 5173 can impersonate the candidate:
if one is busy, identify its owner and ask me before stopping it.
Recover legitimate unpushed work by committing it to a new branch
in a fresh clone and opening a draft PR — never by pushing to
main or overwriting an existing branch.

## 4. Install a private copy and verify the dev server

```sh
P=~/szm-acceptance-app
bash scripts/install_desktop_linux.sh ~/szm-package-b820db30/szm-forge-linux-x86_64.tar.gz --prefix "$P" --no-desktop-entry
```

Then, with `SZM_UI_DEV=1`, start the app and verify readiness is
real, not assumed:

```sh
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:5173/
curl -s http://127.0.0.1:5173/ | grep -E '<title>SZM Forge</title>|id="root"'
```

Expected: HTTP 200 **and** both markers. A live process with a
different page, a slow start, or a busy port is a failure — record
it, do not treat it as success. Before testing, note any other
process whose command line contains `vite` (other dev servers);
after closing dev mode, confirm each of those still runs. That is
the regression check for the process-specific shutdown repair.

## 5. Build and launch the verified application

Use `docs/development/QUICKSTART.md` §4 (not the stale
`/mnt/D/...` launch scripts). Record: build identity, launch
identity, first-frame evidence, CAD bridge reachability on
127.0.0.1:8010, and the exact commit. Do a clean rebuild after
`new ui/` changes; do not trust a stale `dist/`.

## 6. Physical / performance verification

On real hardware only: OpenGL identity, measured frame/render
performance, install → upgrade → rollback cycle, and any
hardware-dependent measurement named in the assignment brief.
Record machine, driver, commit, raw numbers and exit codes.
Never substitute a cloud build or a screenshot for a measurement.

## 7. Synchronise legitimate recovered work

For each recovered local implementation: fresh clone, new branch
`arena/<session>-szm-forge`, one `docs/reports/<ID>/return.json`,
draft PR against `main`, evidence links. Claim each assignment first:

```sh
python3 -B scripts/claims.py doctor
python3 -B scripts/claims.py claim <ID> --holder laptop --branch arena/<session>-szm-forge
```

- Exit 0: you own it. Note the printed `session_id` and send
  `claims.py heartbeat <ID> --session-id <session>` at least hourly.
- Exit 3: another agent owns it or an overlapping path. Do not push
  over that work. Ask me to arrange a transfer.
- Exit 5 with "not activated": I have not enabled shared ownership yet.
  Stop and tell me. Open PRs do not replace a claim, and a ready return
  would be refused. Do not run `activate` yourself and do not use
  `--backend file` as a replacement.
- Any other exit 5: ownership is unknown. Fix the connection first.

`.git/szm-ownership/credentials.json` is private. Do not copy it into a
report. Details: `docs/engineering/TRANSFERABLE_ASSIGNMENTS.md`.

## 8. Repeat the ownership simulation on this machine

It uses temporary folders and a local server only, about four minutes:

```sh
python3.12 -B docs/reports/ops-readiness-2027-continuation/bench_concurrency.py --json ~/szm-acceptance-ownership.json
```

Expected: exit 0 and seven result lines. Record the times and the CPU.
This file exists on `main` only after PR #153 is merged. Before that,
run it from a checkout of the PR.

## Evidence and handoff

Every check: command, expected, observed, exit code, commit SHA,
hardware. Publish the report on the same PR as the work. If
blocked, write the blocker and the next safe command into the
return and stop — do not guess, do not fabricate a review.

**Rollback for all steps:** private folders and a private install
prefix only; remove only those, with permission. Installed
applications and user data are never modified by this prompt.

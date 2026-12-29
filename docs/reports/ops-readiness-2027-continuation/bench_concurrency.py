#!/usr/bin/env python3
"""Measured ownership simulation. 50 agents, each a separate process in its own clone.

Every clone runs its own copy of ``scripts/claims.py`` against one temporary
bare remote. The last scenario uses smart HTTP and a server that drops
requests and replies at random. Nothing outside a temporary directory is
written and no production remote is contacted.

Run: python3 -B docs/reports/ops-readiness-2027-continuation/bench_concurrency.py [--json FILE]
"""
import argparse
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import random
import statistics
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from scripts import claims  # noqa: E402

AGENTS = 50
ENV = {k: v for k, v in os.environ.items() if not k.startswith("SZM_OWNERSHIP_")}


def git(*args, cwd=None, data=None):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, input=data).stdout


class World:
    def __init__(self, folder, name, url=None):
        self.folder = Path(folder) / name
        self.folder.mkdir()
        self.bare = self.folder / "remote.git"
        git("init", "-q", "--bare", "-b", "main", str(self.bare))
        seed = self.folder / "seed"
        git("init", "-q", "-b", "main", str(seed))
        # The working copy of the tooling, so the simulation tests exactly this revision.
        subprocess.run(["cp", "-r", str(ROOT / "scripts"), str(ROOT / "agent_plans"), str(seed)], check=True)
        subprocess.run(["find", str(seed), "-name", "__pycache__", "-prune", "-exec", "rm", "-r", "{}", "+"], check=True)
        git("add", "-A", cwd=seed)
        git("-c", "user.name=Sim", "-c", "user.email=sim@example.org", "commit", "-qm", "tools", cwd=seed)
        git("push", "-q", str(self.bare), "main", cwd=seed)
        self.clones = []
        for i in range(AGENTS):
            clone = self.folder / f"agent{i}"
            git("clone", "-q", "--no-local", str(self.bare), str(clone))
            if url:
                git("remote", "set-url", "origin", url(self.bare), cwd=clone)
            self.clones.append(clone)

    def start(self, i, *args, ttl=None):
        began = time.perf_counter()
        extra = ["--ttl-seconds", str(ttl)] if ttl else []
        proc = subprocess.Popen([sys.executable, "-B", "scripts/claims.py", *extra, *map(str, args)],
                                cwd=self.clones[i], env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        result = {}

        def wait():
            result["out"], result["err"] = proc.communicate()
            result.update(code=proc.returncode, seconds=time.perf_counter() - began)
        thread = threading.Thread(target=wait)
        thread.start()
        return thread, result

    def together(self, calls, **kw):
        began = time.perf_counter()
        running = [self.start(i, *args, **kw) for i, args in calls]
        for thread, _ in running:
            thread.join()
        return [r for _, r in running], time.perf_counter() - began

    def claim(self, i, key, *files):
        args = ["claim", key, "--holder", f"agent-{i}", "--branch", f"arena/{i}", "--session-id", f"s-{i}"]
        for file in files:
            args += ["--file", file]
        return i, args

    def ledger(self):
        return json.loads(git("show", f"{claims.LEDGER_REF}:{claims.LEDGER_FILE}", cwd=self.bare))["claims"]

    def leaks(self, results):
        """Private tokens found in any object on the remote or in any output."""
        tokens = [t for c in self.clones for f in [c / ".git/szm-ownership/credentials.json"] if f.is_file()
                  for t in json.loads(f.read_text()).values()]
        names = git("cat-file", "--batch-all-objects", "--batch-check=%(objectname) %(objecttype)", cwd=self.bare)
        text = "".join(r["out"] + r["err"] for r in results)
        for line in names.splitlines():
            name, kind = line.split()
            if kind in ("blob", "commit"):
                text += subprocess.run(["git", "cat-file", kind, name], cwd=self.bare, check=True,
                                       capture_output=True).stdout.decode("utf-8", "replace")
        return sum(token in text for token in tokens), len(tokens)


def measured(results, wall):
    times = sorted(r["seconds"] for r in results)
    names = {0: "ok", 3: "conflict", 4: "rejected", 5: "unavailable"}
    return {"results": dict(Counter(names.get(r["code"], f"exit {r['code']}") for r in results)),
            "wall_seconds": round(wall, 2), "median_seconds": round(statistics.median(times), 2),
            "slowest_seconds": round(times[-1], 2)}


def overlaps(ledger):
    keys = sorted(ledger)
    return sum(claims.paths_overlap(a, b) for i, x in enumerate(keys) for y in keys[i + 1:]
               for a in ledger[x]["files"] for b in ledger[y]["files"])


def check(condition, message):
    if not condition:
        raise SystemExit(f"FAILED: {message}")


def same_assignment(folder):
    w = World(folder, "same")
    results, wall = w.together([w.claim(i, "11.009") for i in range(AGENTS)])
    row = measured(results, wall)
    check(row["results"] == {"ok": 1, "conflict": AGENTS - 1} and len(w.ledger()) == 1, row)
    return row


def overlapping_files(folder):
    w = World(folder, "overlap")
    results, wall = w.together([w.claim(i, f"demo-{i}", f"src/m{i // 2}" if i % 2 else f"./src//M{i // 2}/a.cpp")
                                for i in range(AGENTS)])
    row = measured(results, wall)
    ledger = w.ledger()
    row["overlapping_active_scopes"] = overlaps(ledger)
    check(row["results"] == {"ok": AGENTS // 2, "conflict": AGENTS // 2} and not overlaps(ledger), row)
    return row


def separate_files(folder):
    w = World(folder, "separate")
    results, wall = w.together([w.claim(i, f"demo-{i}", f"src/m{i}") for i in range(AGENTS)])
    row = measured(results, wall)
    check(row["results"] == {"ok": AGENTS} and len(w.ledger()) == AGENTS, row)
    beats, wall = w.together([(i, ["heartbeat", f"demo-{i}", "--session-id", f"s-{i}"]) for i in range(AGENTS)])
    row["heartbeats"] = measured(beats, wall)
    check(row["heartbeats"]["results"] == {"ok": AGENTS}, row)
    found, total = w.leaks(results + beats)
    row["tokens_found_in_shared_data"] = f"{found} of {total}"
    check(total == AGENTS and not found, row)
    return row


def transfers(folder):
    """25 owners hand over while the same owners also heartbeat. Then every old owner tries again."""
    w, half = World(folder, "transfer"), AGENTS // 2
    results, _ = w.together([w.claim(i, f"demo-{i}", f"src/m{i}") for i in range(half)])
    check(all(r["code"] == 0 for r in results), "setup")
    offers, _ = w.together([(half + i, ["prepare", f"demo-{i}", "--session-id", f"s-{half + i}"]) for i in range(half)])
    moves = [(i, ["transfer", f"demo-{i}", "--session-id", f"s-{i}", "--to-session-id", f"s-{half + i}",
                  "--to-holder", f"agent-{half + i}", "--to-verifier", json.loads(offers[i]["out"])["verifier"]])
             for i in range(half)]
    beats = [(i, ["heartbeat", f"demo-{i}", "--session-id", f"s-{i}"]) for i in range(half)]
    mixed, wall = w.together(moves + beats)
    row = {"transfers": measured(mixed[:half], wall), "racing_heartbeats": measured(mixed[half:], wall)}
    check(row["transfers"]["results"] == {"ok": half}, row)
    stale, wall = w.together([(i, [mode, f"demo-{i}", "--session-id", f"s-{i}"])
                              for i in range(half) for mode in ("heartbeat", "release")])
    row["stale_owner_retries"] = measured(stale, wall)
    check(row["stale_owner_retries"]["results"] == {"rejected": 2 * half}, row)
    fresh, wall = w.together([(half + i, ["heartbeat", f"demo-{i}", "--session-id", f"s-{half + i}"])
                              for i in range(half)])
    row["new_owner_heartbeats"] = measured(fresh, wall)
    restored = sum(c["session_id"] != f"s-{half + int(k[5:])}" for k, c in w.ledger().items())
    row["old_owners_restored"] = restored
    check(row["new_owner_heartbeats"]["results"] == {"ok": half} and not restored, row)
    return row


def expiry(folder):
    """One abandoned claim, 49 agents want it when its lease ends, and the old owner comes back."""
    w = World(folder, "expiry")
    ttl = 4
    first, _ = w.together([w.claim(0, "11.009")], ttl=ttl)
    check(first[0]["code"] == 0, "setup")
    early, _ = w.together([w.claim(1, "11.009")])
    until = w.ledger()["11.009"]["expires_at"]
    time.sleep(max(0, until + ttl * 0.05 - time.time()) + 0.1)
    results, wall = w.together([w.claim(i, "11.009") for i in range(1, AGENTS)]
                               + [(0, ["heartbeat", "11.009", "--session-id", "s-0"])])
    row = measured(results[:-1], wall)
    row.update(before_expiry=measured(early, 0)["results"], old_owner_heartbeat=measured(results[-1:], wall)["results"])
    check(row["results"] == {"ok": 1, "conflict": AGENTS - 2} and row["before_expiry"] == {"conflict": 1}
          and row["old_owner_heartbeat"] == {"rejected": 1}, row)
    return row


class Lossy:
    """git http-backend that sometimes drops a request, or drops the reply after applying it."""

    def __init__(self, folder, rate, seed, delay=0.0):
        self.delay = delay
        self.rate, self.random, self.lock = rate, random.Random(seed), threading.Lock()
        self.dropped = Counter()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def handle_git(self):
                if self.headers.get("Transfer-Encoding"):
                    self.send_error(501)
                    return
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                time.sleep(outer.delay)
                with outer.lock:
                    draw = outer.random.random()
                if draw < outer.rate / 2:
                    outer.dropped["request"] += 1
                    return
                path, _, query = self.path.partition("?")
                env = dict(ENV, GIT_PROJECT_ROOT=str(folder), GIT_HTTP_EXPORT_ALL="1", REMOTE_USER="sim",
                           REQUEST_METHOD=self.command, PATH_INFO=path, QUERY_STRING=query,
                           CONTENT_TYPE=self.headers.get("Content-Type", ""), CONTENT_LENGTH=str(len(body)),
                           HTTP_CONTENT_ENCODING=self.headers.get("Content-Encoding", ""),
                           GIT_PROTOCOL=self.headers.get("Git-Protocol", ""))
                raw = subprocess.run(["git", "http-backend"], input=body, env=env, capture_output=True).stdout
                if draw < outer.rate:
                    outer.dropped["reply to a write" if path.endswith("git-receive-pack") else "reply"] += 1
                    return
                head, _, data = raw.partition(b"\r\n\r\n")
                headers = [line.split(": ", 1) for line in head.decode().split("\r\n") if ": " in line]
                status = next((v for k, v in headers if k == "Status"), "200 OK")
                self.send_response(int(status.split()[0]))
                for k, v in headers:
                    if k != "Status":
                        self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = handle_git

            def log_message(self, *_):
                pass

        class Server(ThreadingHTTPServer):
            daemon_threads, request_queue_size = True, 256

            def handle_error(self, *_):
                pass
        self.server = Server(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def url(self, bare):
        return f"http://127.0.0.1:{self.server.server_port}/{bare.parent.name}/{bare.name}"


def slow_network(folder, delay=0.3):
    """Separate files over smart HTTP with 300 ms added to every exchange."""
    net = Lossy(folder, 0, seed=1, delay=delay)
    w = World(folder, "slow", net.url)
    git("config", "http.receivepack", "true", cwd=w.bare)
    w.together([(0, ["activate", "--authorized-by", "Simulation"])])
    alone, wall = w.together([w.claim(0, "demo-0", "src/m0")])
    row = {"one_agent_alone": measured(alone, wall)}
    results, wall = w.together([w.claim(i, f"demo-{i}", f"src/m{i}") for i in range(1, AGENTS)])
    row.update(measured(results, wall))
    ledger = w.ledger()
    row["overlapping_active_scopes"] = overlaps(ledger)
    check(set(row["results"]) <= {"ok", "unavailable"} and not overlaps(ledger)
          and len(ledger) == 1 + row["results"].get("ok", 0), row)
    net.server.shutdown()
    return row


def interrupted(folder, rate=0.2):
    """Overlapping pairs over smart HTTP while 20% of all exchanges are cut."""
    net = Lossy(folder, 0, seed=2027)
    w = World(folder, "network", net.url)
    git("config", "http.receivepack", "true", cwd=w.bare)
    refused, _ = w.together([w.claim(0, "demo-0", "src/m0")])
    active, _ = w.together([(0, ["activate", "--authorized-by", "Simulation"])])
    check(refused[0]["code"] == 5 and active[0]["code"] == 0, (refused, active))
    net.rate = rate
    calls = [w.claim(i, f"demo-{i}", f"src/m{i // 2}/{i % 2 and 'a.cpp' or ''}") for i in range(AGENTS)]
    results, wall = w.together(calls)
    row = measured(results, wall)
    ledger = w.ledger()
    told = {f"demo-{i}" for i, r in enumerate(results) if r["code"] == 0}
    unsure = {f"demo-{i}" for i, r in enumerate(results) if r["code"] == 5}
    row.update(dropped=dict(net.dropped), claimed_but_missing=len(told - set(ledger)),
               recorded_but_reported_as_conflict=len(set(ledger) - told - unsure),
               overlapping_active_scopes=overlaps(ledger))
    net.rate = 0
    # Agents that could not get an answer repeat the same command when the network is back.
    if unsure:
        again, _ = w.together([call for call in calls if call[1][1] in unsure])
        row["repeat_after_recovery"] = measured(again, 0)["results"]
        results += again
    ledger = w.ledger()
    found, total = w.leaks(results)
    row.update(final_claims=len(ledger), tokens_found_in_shared_data=f"{found} of {total}")
    check(not row["claimed_but_missing"] and not row["recorded_but_reported_as_conflict"] and not overlaps(ledger)
          and len(ledger) == AGENTS // 2 and not found and sum(net.dropped.values()), row)
    net.server.shutdown()
    return row


SCENARIOS = {"one assignment, 50 agents": same_assignment, "50 assignments, 25 overlapping pairs": overlapping_files,
             "50 assignments, separate files": separate_files, "25 transfers against stale owners": transfers,
             "abandoned claim, 49 takeovers": expiry,
             "49 separate assignments, 300 ms per exchange": slow_network,
             "25 overlapping pairs, 20% of exchanges cut": interrupted}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    out = {"agents": AGENTS, "python": platform.python_version(), "git": git("--version").strip(),
           "cpus": os.cpu_count(), "scenarios": {}}
    for name, scenario in SCENARIOS.items():
        with tempfile.TemporaryDirectory() as folder:
            out["scenarios"][name] = scenario(folder)
        print(name, json.dumps(out["scenarios"][name]), flush=True)
    if args.json:
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

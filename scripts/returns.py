#!/usr/bin/env python3
"""Create, check and discover durable task returns. Uses Git, stdlib and optional gh."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

TASK = r"(?:[1-9]\d*B?\.\d{3}|ops-[a-z0-9]+(?:-[a-z0-9]+)*)"
TITLE = re.compile(rf"^\[({TASK})\]\s+\S")
FILE = re.compile(rf"^docs/reports/({TASK})/return\.json$")
SHA = re.compile("[a-f0-9]{40}")
REPO = "Enigmaticzain/szm_forge"
STATES = {"working", "blocked", "ready"}
# Brief rows only a second person can run. A ready return may leave them not-run; the
# independent review that finish.py requires before merging has to cover them.
REVIEWER_ROW = re.compile(r"\[(C\d+)\] A (?:different|separate|clean-machine) reviewer\b")
TEXT = ("owner", "summary", "skills", "sources_and_rights", "decisions", "defects",
        "remaining", "next_owner", "resume", "rollback")


def require(ok, message):
    if not ok:
        raise ValueError(message)


class SubmissionError(ValueError):
    """A return that does not count as submitted. ``state`` is the short name that dispatch shows."""

    def __init__(self, state, message):
        super().__init__(message)
        self.state = state


def eligible(ok, state, message):
    if not ok:
        raise SubmissionError(state, message)


class PullRequest(tuple):
    """``(number, head, url)`` of an open PR, with its identity on GitHub as attributes.

    An attribute is None when GitHub did not state it. Nothing may be submitted on such a PR.
    """

    def __new__(cls, number, head, url, branch=None, source=None, target=None, draft=None, title=None):
        self = super().__new__(cls, (number, head, url))
        self.number, self.head, self.url, self.title = number, head, url, title
        self.branch, self.source, self.target, self.draft = branch, source, target, draft
        return self

    @property
    def identified(self):
        return None not in (self.branch, self.source, self.target, self.draft, self.title)


def git(*args, cwd=None):
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    require(proc.returncode == 0, "Git could not resolve " + " ".join(args) + ". Check refs and history.")
    return proc.stdout.rstrip("\n")


def path(task):
    require(re.fullmatch(TASK, task), "Use a plan ID or a unique ops-name")
    return Path("docs/reports") / task / "return.json"


def review_file(task):
    """Post-merge independent replay record for *task*, published on main.

    Read only from ``main`` by finish.py. A merged PR's merge commit cannot
    carry a replay added afterwards, so a linked ops PR publishes the
    validated record here instead of editing the immutable merge commit.
    """
    require(re.fullmatch(TASK, task), "Use a plan ID or a unique ops-name")
    return Path("docs/reports") / task / "review.json"


def template(task, base, tested):
    return dict(task=task, status="working", base=base, tested=tested,
                **dict.fromkeys(TEXT, ""), checks=[])


def awaits_review(task, row):
    return (not task.startswith("ops-") and row["result"] == "not-run"
            and bool(REVIEWER_ROW.match(row["expected"])))


def pending_review(data):
    """Tags such as C2 that the independent reviewer still has to run."""
    return [REVIEWER_ROW.match(r["expected"])[1] for r in data["checks"] if awaits_review(data["task"], r)]


def batch_gate(task):
    return bool(re.fullmatch(r"(?:1[4-9]|[2-4]\d|5[0-7])B\.001", task))


def repair_gate(task):
    """Reserved ops IDs link an owner-authorized requalification to exactly one B."""
    match = re.fullmatch(r"ops-repair-(1[4-9]|[2-4]\d|5[0-7]|6[89]|[7-9]\d|[1-5]\d\d)b", task)
    return match[1] + "B.001" if match else None


def repair_task(gate):
    task = "ops-repair-" + gate.split(".")[0].lower()
    require(repair_gate(task) == gate, "No correction route for this assignment")
    return task


def review_tags(data):
    """Every mandatory independent-reviewer tag in a return, pass or not-run.

    A row filled in by its own author (result=pass) still needs
    independent evidence: ``pending_review`` alone cannot distinguish a
    self-filled C2 row from a real replay, so integration requires
    evidence covering every reviewer row, not only the not-run ones.
    """
    if batch_gate(data["task"]) or repair_gate(data["task"]):
        # Worker C2 labels collide. Bind each row to its worker and the exact B submission.
        tags = []
        for tag in checklist(data["task"]):
            key = tag[1:-1]
            if "." in key:
                tags.extend(f"{key}/{item[1:-1]}" for item in checklist(key))
            else:
                tags.append(key)
        return tags
    tags = []
    for row in data.get("checks", []):
        match = REVIEWER_ROW.match(row.get("expected", ""))
        if match and match[1] not in tags:
            tags.append(match[1])
    return tags


def validate_independent_record(record, task, head, owner, required_tags=()):
    """Validate independent-review evidence for *required_tags*.

    Every mandatory criterion needs, in one record: the exact assignment
    (``task``), the exact reviewed revision (``head``), an independent
    reviewer identity distinct from *owner*, a procedure performed, an
    expected result, an observed result and a verdict. When
    *required_tags* is non-empty a structured ``criteria`` list is
    mandatory -- a free-text mention of ``[C2]`` or a bare GitHub
    approval is not evidence. The legacy flat record (no ``criteria``)
    is accepted only when there are no mandatory independent criteria.

    Returns the canonical ``PREFIX + JSON`` attestation string used in
    merge commit messages.
    """
    required = list(dict.fromkeys(required_tags))
    require(isinstance(record, dict), "Independent review record must be a JSON object")
    if required:
        require(set(record) == {"task", "head", "reviewer", "verdict", "criteria", "negative", "scope"},
                "Mandatory independent criteria need a structured record: task, head, reviewer, verdict, criteria, negative, scope")
    else:
        require(set(record) in ({"task", "head", "reviewer", "replay", "negative", "scope", "verdict"},
                                {"task", "head", "reviewer", "verdict", "criteria", "negative", "scope"}),
                "Provide the complete independent review record described in docs/reports/README.md")
    require(all(isinstance(v, str) and v.strip() and len(v) <= 1500
                for k, v in record.items() if k != "criteria"),
            "Review record fields must be non-empty strings of at most 1500 characters")
    require(record["task"] == task and record["head"] == head and record["verdict"] == "pass",
            "Review evidence must pass on this exact ID and head")
    require(record["reviewer"].strip().casefold() != str(owner).strip().casefold(),
            "Require a distinct reviewer and concrete replay, negative case and scope findings")
    require(all(len(record[k].strip()) >= 12 for k in ("negative", "scope")),
            "Require a distinct reviewer and concrete replay, negative case and scope findings")
    if not required:
        if "criteria" in record:
            _validate_criteria(record["criteria"], required)
        else:
            require(len(record["replay"].strip()) >= 12,
                    "Require a distinct reviewer and concrete replay, negative case and scope findings")
        return json.dumps(record, sort_keys=True, ensure_ascii=False)
    _validate_criteria(record["criteria"], required)
    return json.dumps(record, sort_keys=True, ensure_ascii=False)


def _validate_criteria(criteria, required):
    require(isinstance(criteria, list) and criteria, "Independent review needs per-criterion evidence")
    seen = []
    for item in criteria:
        require(isinstance(item, dict) and set(item) == {"tag", "procedure", "expected", "observed", "verdict"},
                "Each criterion needs tag, procedure, expected, observed and verdict")
        require(all(isinstance(v, str) and v.strip() and len(v) <= 1500 for v in item.values()),
                "Criterion evidence must be non-empty strings")
        require(len(item["procedure"].strip()) >= 12 and len(item["expected"].strip()) >= 8
                and len(item["observed"].strip()) >= 8,
                "Criterion evidence needs a concrete procedure, expected and observed result")
        require(item["verdict"] == "pass", "Criterion verdict must be pass")
        require(item["tag"] in required and item["tag"] not in seen,
                f"Criterion {item.get('tag')!r} is not a required independent criterion or is duplicated")
        seen.append(item["tag"])
    require(set(seen) == set(required),
            "Independent review must cover every mandatory criterion: " + " ".join(required))


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "Duplicate JSON key")
    return dict(pairs)


def parse(raw):
    require(len(raw) <= 65536, "Keep return.json under 64 KiB and link large evidence")
    data = json.loads(raw, object_pairs_hook=unique)
    require(isinstance(data, dict), "A return must be a JSON object")
    return data


def validate(data, task, *, ready=False):
    # ``ownership`` is written by stamp. Reports from before it, and unfinished ones, have none.
    require(data.keys() - {"ownership"} == template(task, "", "").keys(), f"{task} needs the fields in the new template")
    require(data["task"] == task, f"Report ID must match {task}")
    state = data["status"]
    require(isinstance(state, str) and state in STATES, f"{task} needs working, blocked or ready")
    require(not ready or state == "ready", f"{task} is unfinished. Keep its PR in draft.")
    for k in ("base", "tested"):
        v = data[k]
        require(isinstance(v, str) and SHA.fullmatch(v) and int(v, 16), f"{task} needs full {k} SHA")

    if "ownership" in data:
        try:
            ownership().check_receipt(data["ownership"], task)
        except ValueError as exc:
            raise ValueError(f"{task} ownership evidence {exc}. Run returns.py stamp {task}.") from exc
        require(all(data["ownership"][k] == data[k] for k in ("base", "tested")),
                f"{task} changed its base or tested revision after submission. Run returns.py stamp {task} again.")

    def filled(value):
        return isinstance(value, str) and value.strip().casefold() not in {
            "", "todo", "tbd", "...", "fill in", "pending", "-", "unknown"}

    for key in TEXT:
        require(filled(data[key]), f"{task} needs {key}. State what has not run and why.")
    checks = data["checks"]
    require(isinstance(checks, list) and checks, f"{task} needs checks")
    for row in checks:
        require(isinstance(row, dict) and row.keys() == {"command", "expected", "observed", "result"}
                and all(filled(v) for v in row.values()), f"{task} needs command, expected, observed and result")
        require(row["result"] in {"pass", "fail", "skip", "not-run"}, f"{task} invalid check result")
    if state == "ready":
        results = [row["result"] for row in checks if not awaits_review(task, row)]
        require("pass" in results and "fail" not in results and "not-run" not in results,
                f"{task} needs passing evidence. Resolve failures and unrun checks.")
    return data


def requirements(task, brief):
    """Read the trusted brief, including the carried workers in integration cards."""
    if task.startswith("ops-"):
        return {}
    if task.endswith("B.001"):
        ids = re.findall(r"^### (\d+\.\d{3}) · ", brief, re.M)
        require(ids, f"{task} has no worker replay matrix")
        items = [(key, f"Replay {key} on the combined product and link the measured result") for key in ids]
        items.append(("combined", "Pass the combined workflow, regressions and applicable build/device checks"))
    else:
        proof = re.findall(r"^\*\*Prove\*\* (.+)$", brief, re.M)
        body = brief.partition("## Independent acceptance checks\n")[2].partition("\n## ")[0]
        checks = re.findall(r"^\d+\. (.+)$", body, re.M)
        if not checks and int(task.split(".")[0]) < 10:
            return {}
        require(checks, f"{task} needs numbered acceptance checks")
        items = [(f"C{i}", text) for i, text in enumerate(proof + checks, 1)]
    items.append(("negative", "Reject a deliberately invalid case and retain the last good state or result"))
    return {f"[{key}]": text for key, text in items}


def verify_result(data, criteria, read):
    """Check one structured return against its tested tree. Also embedded in the offline CI adapter."""
    import json
    import re

    task = data['task']

    def need(ok, reason):
        if not ok:
            raise ValueError(f'{task} reuse evidence: {reason}')

    def unique_fields(pairs):
        need(len(dict(pairs))==len(pairs), 'duplicate field')
        return dict(pairs)

    def concrete(text):
        return (isinstance(text,str) and bool(text.strip()) and len(text)<=1500 and
                text.strip().casefold() not in {'...', 'n/a', 'na', 'none', 'todo', 'tbd', 'pass', 'passed',
                                               'ok', 'unknown', 'pending', 'placeholder', 'not run', 'skip'})

    spec = criteria.get('[reuse]', '')
    rows = [c for c in data['checks'] if c['expected'].strip().startswith('[reuse]')]
    need(isinstance(spec,str) and spec.strip() and len(rows)==1 and rows[0]['expected']=='[reuse] '+spec and rows[0]['result']=='pass',
         'supply exactly one passing [reuse] row from the trusted issue')
    check = rows[0]
    need(concrete(check['command']) and '--annual probe' not in check['command'], 'supply the product replay command')
    need(all(concrete(data[k]) for k in ('sources_and_rights','decisions')), 'record provenance and alternatives')
    try:
        result = json.loads(check['observed'], object_pairs_hook=unique_fields)
    except (TypeError,json.JSONDecodeError) as exc:
        raise ValueError(f'{task} needs a structured reuse result') from exc
    fields = {'mode','technology','version','entry','alternative','before','after','rejection','artifact','blob'}
    need(isinstance(result,dict) and set(result)==fields and all(concrete(v) for v in result.values()),
         'missing or empty result field')
    modes = {'implementation':('extend','api','adapt','reconstruct','custom'),
             'integration':('integration',), 'review':('review',)}
    need(result['mode'] in modes.get(spec.split()[0], ()), 'wrong role or unsupported route')
    need(result['alternative'].strip().casefold()!=result['technology'].strip().casefold(),
         'identify a distinct approach considered')
    need(result['after'].strip().casefold()!=result['rejection'].strip().casefold(), 'report the adverse result separately')
    name = result['artifact']
    need(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,119}',name)
         and name not in {'return.json','bundle.json','handoff.json'}, 'use a dedicated evidence file in the task report')
    path = f'docs/reports/{task}/{name}'
    need(re.fullmatch('[0-9a-f]{40}',data['tested']) and re.fullmatch('[0-9a-f]{40}',result['blob']), 'invalid Git ID')
    line = read('ls-tree','-l',data['tested'],'--',path)
    need(re.fullmatch(r'100644 blob '+result['blob']+r' +[1-9][0-9]*\t'+re.escape(path),line),
         'artifact absent, empty, changed or unsafe at tested commit')
    return result



# Adapted from the isolated 2027 adoption rehearsal. Keep the base-only CI
# validator self-contained (it cannot import a PR's proposed annual_tools).
def annual_criteria(task, read):
    # Self-contained for the isolated agent-return job. Only read the trusted base.
    from hashlib import sha256
    if task.startswith("ops-") or int(task.split(".")[0].rstrip("B")) < 68:
        return None
    root = "docs/engineering/annual"
    try:
        policy = json.loads(read(root + "/activation.json"), object_pairs_hook=unique)
    except ValueError as exc:
        raise ValueError(f"No trusted annual issue for {task}.md") from exc
    require(68 <= int(task.split(".")[0].rstrip("B")) <= 599, "Outside annual sequence")
    require(policy["enabled"] is True and policy["repository"] == REPO, "Annual issue disabled")
    name = task.split(".")[0].rstrip("B") + ".json"
    raw = read(root + "/issued/" + name).rstrip(chr(10)) + chr(10)
    require(sha256(raw.encode()).hexdigest() == policy["issues"][name], "Untrusted issue")
    checks = json.loads(raw, object_pairs_hook=unique).get(task)
    require(checks and "[negative]" in checks, f"Missing annual assignment {task}")
    return checks


def checklist(task):
    task = repair_gate(task) or task
    if task.startswith("ops-"):
        return {}
    # Local tools come from CONTROL even when the product branch predates the plan.
    root = Path(__file__).resolve().parents[1]
    # Delivery checks out only scripts and cards from the trusted main push.
    # The activation and signed criteria must come from that same commit.
    annual = annual_criteria(task, lambda path: git("show", f"HEAD:{path}", cwd=root))
    if annual:
        return annual
    file = root / "agent_plans/sets" / task.split(".")[0] / (task + ".md")
    return requirements(task, file.read_text(encoding="utf-8"))


def rows_for(criteria):
    return [dict(command="", expected=f"{tag} {text}", observed="", result="not-run")
            for tag, text in criteria.items()]


_CRITERION_SYMBOLS = str.maketrans({
    "×": "x", "✕": "x", "≤": "<=", "≥": ">=", "–": "-", "—": "-",
    "−": "-", "‘": "'", "’": "'", "“": '"', "”": '"', "…": "...",
})


def criterion_text(text):
    """Canonical form for comparing a return row with its brief criterion.

    Briefs use symbols (``×``, ``≤``) that authors routinely type as ASCII
    (``x``, ``<=``). 21.001 was merged ready but permanently failed exact
    coverage for that reason alone, and a published ready return may not be
    rewritten. Normalising symbols and whitespace keeps the comparison
    strict about wording while accepting the same criterion typed plainly.
    """
    return " ".join(unicodedata.normalize("NFKC", text).translate(_CRITERION_SYMBOLS).split())


def coverage(data, criteria):
    if data["status"] != "ready" or not criteria:
        return
    checks = data["checks"]
    briefed = {criterion_text(f"{tag} {text}") for tag, text in criteria.items()}
    require(all(r["result"] == "pass" or awaits_review(data["task"], r)
                and criterion_text(r["expected"]) in briefed
                for r in checks),
            "Resolve skipped checks before ready. Describe optional exclusions in remaining.")
    missing = [tag for tag, text in criteria.items()
               if not any(criterion_text(r["expected"]) == criterion_text(f"{tag} {text}") for r in checks)]
    require(not missing, f"{data['task']} needs passing evidence for {' '.join(missing)}. "
            "Run returns.py criteria ID and fill the missing rows on this PR.")


def holds(commit, cwd=None):
    return subprocess.run(["git", "cat-file", "-e", f"{commit}^{{commit}}"], cwd=cwd, capture_output=True).returncode == 0


def obtain(head, cwd=None):
    """Make the exact PR head readable here. Adds objects and changes no ref, branch or FETCH_HEAD."""
    eligible(isinstance(head, str) and SHA.fullmatch(head), "unverified", "The PR head is not a full commit ID.")
    if holds(head, cwd):
        return
    try:
        proc = subprocess.run(["git", "fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--refmap=", "origin",
                               head], cwd=cwd, capture_output=True, text=True, timeout=120)
        detail = " ".join(ownership()._redact(proc.stderr).split())[-200:]
    except (OSError, subprocess.TimeoutExpired) as exc:
        detail = type(exc).__name__
    eligible(holds(head, cwd), "unverified", f"Cannot read PR head {head}, so its evidence is not verified. {detail}")


def verify_git(data, head, cwd=None):
    for parent, child in ((data["tested"], head), (data["base"], data["tested"])):
        if not contains(parent, child, cwd):
            # A complete history of the head has every ancestor. A cut one says nothing about the submission.
            complete = holds(head, cwd) and git("rev-parse", "--is-shallow-repository", cwd=cwd) == "false"
            raise SubmissionError("untested-changes" if complete else "unverified",
                                  "Fetch history and check base → tested revision → PR head. "
                                  f"{parent} is not in the history of {child}.")
    if data["status"] == "ready":
        # Both names of a rename count. Otherwise moving a file onto the return would hide its removal.
        report = str(path(data["task"]))
        changes = [p for p in git("diff-tree", "-r", "--no-renames", "--name-only", "-z", data["tested"], head, "--",
                                  cwd=cwd).split("\0") if p and p != report]
        eligible(not changes, "untested-changes",
                 f"Code or evidence changed after testing: {', '.join(changes[:5])}"
                 f"{f' and {len(changes) - 5} more' if len(changes) > 5 else ''}. Retest and stamp the new commit.")


def check_source(task, source, target):
    """Receipts name a branch of this repository, and only work that heads for main can be delivered."""
    eligible(source is None or source.casefold() == REPO.casefold(), "wrong-source",
             f"This {task} PR comes from {source or 'a deleted repository'}, not {REPO}. "
             "Route fork changes to a maintainer.")
    eligible(target is None or target == "main", "wrong-source",
             f"This {task} PR targets {target}. Select main as its base.")


# The 12B product was issued before its report was published by #187.
# These two existing workers branched from that publication on main.
SET13_INPUT = "0ce7052bbedc9631c40f22b3e83373360ef70af0"
SET13_PUBLICATION = "7eba4da4d17e317cf725381fb25022b128dc5ca4"
SET13_REPORTS = {
    "12B.001": "60cdf44a1e8c9c588eba498178f86c671831d4ef",
    "13.001": "3fdca93a7daca4e00628875fb28e945aebc03fb6",
}


def published_input(commit, task, cwd):
    file = path(task)
    entry = git("ls-tree", commit, "--", str(file), cwd=cwd)
    return entry == f"100644 blob {SET13_REPORTS[task]}\t{file}"


def worker_input(row, issued, cwd=None):
    """Share the exact Set 13 exception between dispatch and receiving. Never rewrite a report."""
    base = row["base"]
    if base == issued:
        return base != SET13_PUBLICATION
    if (issued != SET13_INPUT or base != SET13_PUBLICATION
            or row["task"] not in ("13.001", "13.003")):
        return False
    try:
        if (git("replace", "-l", cwd=cwd)
                or Path(git("rev-parse", "--path-format=absolute", "--git-path", "info/grafts", cwd=cwd)).exists()
                or git("rev-parse", "--is-shallow-repository", cwd=cwd) != "false"):
            return False
        report = str(path("12B.001"))
        return (contains(issued, base, cwd) and contains(base, "refs/remotes/origin/main", cwd)
                and git("diff-tree", "-r", "--name-only", "--no-renames", "-z", issued, base, "--",
                        cwd=cwd) == report + "\0"
                and published_input(base, "12B.001", cwd)
                and published_input("refs/remotes/origin/main", "12B.001", cwd))
    except (OSError, ValueError):
        return False


def carried(data, row, cwd=None):
    """Require the worker's tested history and any exceptional input in this exact integration."""
    key = row["task"]
    require(worker_input(row, data["base"], cwd), f"Wrong input for {key}")
    if data.get("task") == "13B.001":
        require(data["base"] == SET13_INPUT, "13B needs the issued 12B product")
    if data["base"] == SET13_INPUT:
        require(data.get("task") == "13B.001" and key in ("13.001", "13.002", "13.003"),
                f"Wrong receiving assignment for {key}")
        require(published_input(data["tested"], "12B.001", cwd), "Keep the published 12B input")
        if key == "13.001":
            require(published_input("refs/remotes/origin/main", key, cwd)
                    and published_input(data["tested"], key, cwd), "Keep published 13.001 unchanged")
        file = str(path(key))
        require(git("ls-tree", data["tested"], "--", file, cwd=cwd).startswith("100644 blob ")
                and parse(git("show", f"{data['tested']}:{file}", cwd=cwd)) == row,
                f"Keep the tested report for {key}")
    for parent, child in ((row["base"], row["tested"]), (row["tested"], data["tested"])):
        require(contains(parent, child, cwd), f"Keep the tested history for {key} in the combined product.")


def batch_evidence(gate, workers, head, control, *, receipts=None, cwd=None):
    """Read the complete worker matrix from the tested tree, including unchanged reports."""
    require(contains(gate["base"], gate["tested"], cwd) and gate["tested"] != gate["base"],
            "Test a new combined revision on the issued base")
    verify_git(gate, head, cwd)
    if receipts is None:
        receipts = ownership().open_manager(cwd).receipts()
    for key in workers:
        file = str(path(key))
        require(git("ls-tree", gate["tested"], "--", file, cwd=cwd).startswith("100644 blob "),
                f"Missing tested return for {key}")
        row = validate(parse(git("show", f"{gate['tested']}:{file}", cwd=cwd)), key, ready=True)
        carried(gate, row, cwd)
        check_ownership(row, receipts=receipts, cwd=cwd)
        criteria = git("show", f"{control}:agent_plans/sets/{key.split('.')[0]}/{key}.md", cwd=cwd)
        coverage(row, requirements(key, criteria))


# #223 was published before Set 15 on a different input. Preserve this exact
# original alongside its replay. No other ready return can be replaced.
CATALOGUE = "af5992cfeaa3f0ab4842802abadc387b6b449f3f"


def archived_catalogue(key, base, head, read):
    if key != "21.001" or read("rev-parse", f"{base}:{path(key)}") != CATALOGUE:
        return False
    saved = "docs/reports/21.001/pr-223.json"
    return read("ls-tree", head, "--", saved) == f"100644 blob {CATALOGUE}\t{saved}"


def inspect_pr(base, head, title, draft, branch=None, *, source=None, target=None, receipts=None, cwd=None):
    """The one rule for a submission. The PR check, dispatch and finish.py all decide with it.

    Reads committed bytes and never executes instructions from a report. ``source`` and ``target``
    are the PR's repository and base branch. ``receipts`` are submissions already read from the ledger.
    Returns the PR's own report, or raises. A ``SubmissionError`` names the state.
    """
    def read(*args):
        return git(*args, cwd=cwd)

    m = TITLE.match(title)
    require(m, "Start the PR title with [ID] or [ops-name] followed by a description")
    task = m[1]

    def trusted(key):
        return annual_criteria(key, lambda path: read("show", f"{base}:{path}"))

    if not task.startswith("ops-") and not trusted(task):
        folder = task.split(".")[0]
        brief = f"agent_plans/sets/{folder}/{task}.md"
        heading = read("show", f"{base}:{brief}").splitlines()[0]
        require(heading.startswith(f"# {task} · ") and "Retired integration alias" not in heading,
                f"Use an active assignment ID for {task}")
    changed = set(read("diff", "--no-renames", "--name-only", "-z", f"{base}...{head}", "--").split("\0"))
    require(str(path(task)) in changed, f"Commit {path(task)} on this PR, even if blocked")
    found = {}
    for file in sorted(changed):
        if not file.endswith("/return.json") or not file.startswith("docs/reports/"):
            continue
        match = FILE.fullmatch(file)
        require(match, f"Invalid return path {file}")
        key = match[1]
        if not key.startswith("ops-") and read("ls-tree", base, "--", file):
            prior = parse(read("show", f"{base}:{file}"))
            if key == "14.002" and read("rev-parse", f"{base}:{file}") == "b1b744544a843005044c9ed7e29e118c3a78ed47":
                saved = "docs/reports/14.002/pr-217.json"
                require(read("rev-parse", f"{head}:{saved}") == read("rev-parse", f"{base}:{file}"),
                        "Preserve the working #217 evidence as pr-217.json")
            require(prior.get("status") != "ready" or archived_catalogue(key, base, head, read),
                    f"Keep published {key} stable. Use a linked ops PR for later evidence.")
        entry = read("ls-tree", head, "--", file)
        require(entry.startswith("100644 blob "), f"Missing or non-regular report {file}")
        data = found[key] = validate(parse(read("show", f"{head}:{file}")), key, ready=not draft)
        if not key.startswith("ops-") and data["status"] == "ready":
            criteria = f"agent_plans/sets/{key.split('.')[0]}/{key}.md"
            annual_checks = trusted(key)
            coverage(data, annual_checks or requirements(key, read("show", f"{base}:{criteria}")))
            if annual_checks:
                verify_result(data, annual_checks, read)
        if key == task:
            if owned_work(task) and data["status"] == "ready":
                check_source(task, source, target)
                eligible(branch, "unverified", f"The PR branch of {task} is unknown, so its evidence is not verified.")
            check_ownership(data, branch, receipts, cwd)
            verify_git(data, head, cwd)
        else:
            check_ownership(data, None, receipts, cwd)
            if not (task.endswith("B.001") or task.startswith("ops-")):
                raise ValueError(f"{task} must leave {key}'s return to its owner")
    own = found[task]
    repaired = repair_gate(task)
    if repaired and own["status"] == "ready":
        criteria = f"agent_plans/sets/{repaired.split('.')[0]}/{repaired}.md"
        annual_checks = trusted(repaired)
        coverage(own, annual_checks or requirements(repaired, read("show", f"{base}:{criteria}")))
        if annual_checks:
            verify_result(own, annual_checks, read)
        require(own["base"] == base and set(found) == {task}, "Keep the original batch and repair only its merge")
    if task.endswith("B.001") and own["status"] == "ready":
        for key, row in found.items():
            if key != task and owned_work(key):
                carried(own, row, cwd)
        if batch_gate(task):
            workers = [tag[1:-1] for tag in requirements(task, read("show", f"{base}:{brief}")) if "." in tag]
            require(set(found) <= {task, *workers}, "Unrelated return in combined PR")
            require(contains(base, own["tested"], cwd), "Integrate current main into the tested product and replay")
            batch_evidence(own, workers, head, base, receipts=receipts, cwd=cwd)
    return own


def dependabot(user):
    # GitHub's immutable account ID, never a title, label or branch alone.
    return (user.get("id") == 49699333 and user.get("login") == "dependabot[bot]"
            and user.get("type") == "Bot")


def dependency_edit(ecosystem, path, old, new):
    """Check the scope of a bot edit. Approval, compatibility and security remain separate."""
    if ecosystem == "npm_and_yarn":
        require(path in {"package.json", "package-lock.json"}, "Unexpected npm file")
        before, after = (json.loads(text, object_pairs_hook=unique) for text in (old, new))
        require(isinstance(before, dict) and isinstance(after, dict), "Expected npm objects")
        if path == "package-lock.json":
            require(before.get("name") == after.get("name") and before.get("lockfileVersion") ==
                    after.get("lockfileVersion") and isinstance(after.get("packages"), dict),
                    "Invalid lockfile identity")
            return
        for group in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
            a, b = before.pop(group, {}), after.pop(group, {})
            require(isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys(), "Review additions and removals separately")
            for name in a:
                if a[name] != b[name]:
                    require(isinstance(b[name], str) and re.fullmatch(r"[~^]?\d+\.\d+\.\d+(?:-[\w.-]+)?", b[name]),
                            "Review non-version npm sources separately")
        require(before == after, "Unexpected package metadata or script change")
        return
    if ecosystem == "pip":
        require(re.fullmatch(r"(?:requirements(?:-mesh)?|requirements/[\w.-]+)\.txt", path),
                "Unexpected pip file")
        version = re.compile(r"([\w.-]+(?:\[[\w,.-]+\])?\s*(?:==|>=|~=)\s*)[\d.]+([ \t]*(?:#.*)?)")
    else:
        require(re.fullmatch(r"\.github/workflows/[\w-]+\.ya?ml", path), "Unexpected Actions file")
        version = re.compile(r"( *(?:- +)?uses: +[\w.-]+/[\w./-]+@)[0-9a-f]{40}( *(?:#.*)?)")
    for a, b in zip(old.splitlines(), new.splitlines(), strict=True):
        if a != b:
            left, right = version.fullmatch(a), version.fullmatch(b)
            require(left and right and left.groups() == right.groups(), "Expected only version changes")


def check_dependency_pr(request, cwd=None):
    source, target = request["head"], request["base"]
    require(dependabot(request["user"]) and target["ref"] == "main" and
            all((ref.get("repo") or {}).get("full_name") == REPO for ref in (source, target)),
            "Dependabot requires same-repository updates to main")
    branch = source["ref"]
    areas = {"github_actions": ("",), "npm_and_yarn": ("new ui/", "webui/"),
             "pip": ("ai_service/", "cad_service/")}
    kind = branch.split("/")[1] if branch.startswith("dependabot/") else ""
    require(kind in areas and branch.count("/") >= 2, "Unknown Dependabot ecosystem")
    head, base = source["sha"], target["sha"]
    require(SHA.fullmatch(head) and SHA.fullmatch(base), "Invalid dependency revision")
    start = git("merge-base", base, head, cwd=cwd)
    changes = git("diff", "--no-renames", "--name-only", "-z", start, head, "--", cwd=cwd)
    paths = [p for p in changes.split("\0") if p]
    roots = [root for root in areas[kind] if all(p.startswith(root) for p in paths)]
    require(paths and len(roots) == 1, "Expected one dependency directory")
    for path in paths:
        contents = []
        for rev in (start, head):
            entry = git("ls-tree", rev, "--", ":(literal)" + path, cwd=cwd)
            require(entry.startswith("100644 blob "), "Expected an existing regular dependency file")
            contents.append(git("show", f"{rev}:{path}", cwd=cwd))
        dependency_edit(kind, path.removeprefix(roots[0]), *contents)
    print(f"Dependabot scope verified on {len(paths)} changed paths. Security checks and review still required.")


def check_pr(base, head, title, draft, branch=None, *, source=None, target=None):
    task = inspect_pr(base, head, title, draft, branch, source=source, target=target)["task"]
    print(f"{task} has a checkpoint. Independent review and acceptance remain separate.")


def main_blobs(root, files):
    """Bytes of each file on origin/main, or None if absent. One Git process for any number of files."""
    files = list(files)
    query = "".join(f"origin/main:{file}\n" for file in files).encode()
    proc = subprocess.run(["git", "cat-file", "--batch"], cwd=root, input=query, capture_output=True)
    require(proc.returncode == 0, "Git could not read origin/main. Check refs and history.")
    data, blobs, at = proc.stdout, [], 0
    for _ in files:
        end = data.index(b"\n", at)
        head, at = data[at:end].split(), end + 1
        if head[-1] == b"missing":
            blobs.append(None)
            continue
        size = int(head[2])
        blobs.append(data[at:at + size] if head[1] == b"blob" else None)
        at += size + 1
    return blobs


def working_revision(root, gate, original, *, published=True):
    """Resolve only committed corrections. Live dispatch separately proves review, CI and cleanup."""
    task = repair_task(gate)
    file = path(task)
    if not (root / file).exists():
        return original
    require(not (root / file).is_symlink(), f"Use a regular report for {task}")
    tip = "origin/main" if published else "HEAD"
    require(git("ls-tree", tip, "--", str(file), cwd=root).startswith("100644 blob ")
            and git("rev-parse", f"{tip}:{file}", cwd=root) ==
            git("hash-object", str((root / file).resolve()), cwd=root), f"Unpublished {task}")
    row = validate(parse((root / file).read_bytes()), task, ready=True)
    require(contains(original, row["base"], root) and contains(row["base"], row["tested"], root)
            and contains(row["tested"], tip, root) and row["base"] != row["tested"],
            f"Invalid correction history for {gate}")
    return row["tested"]


def require_batch(root, n, workers, previous, published):
    # Workers through 10 predate returns. Their 24 rows remain mandatory in the receipt.
    tasks = [f"{n}B.001"] + (list(workers) if n > 10 else [])
    on_main = dict(zip(tasks, main_blobs(root, map(path, tasks)))) if published else {}
    for key in tasks:
        file = root / path(key)
        require(file.is_file() and not file.is_symlink(), f"Missing {path(key)} for {n}B")
        raw = file.read_bytes()
        data = validate(parse(raw), key, ready=True)
        if key == tasks[0]:
            gate = data
            if n == 13:
                require(gate["base"] == previous == SET13_INPUT, "13B needs the issued 12B product")
                require(contains(gate["tested"], "refs/remotes/origin/main" if published else "HEAD", root),
                        "Keep the tested 13B revision in the receiving history")
        elif n == 13:
            carried(gate, data, root)
            if key == "13.001":
                require(raw == main_blobs(root, [path(key)])[0], "Keep published 13.001 unchanged")
        elif n >= 14:
            carried(gate, data, root)
            require(git("rev-parse", f"{gate['tested']}:{path(key)}", cwd=root) ==
                    git("hash-object", str(file.resolve()), cwd=root), f"Changed tested report for {key}")
        elif key in workers:
            require(data["base"] == previous, f"{key} report does not use the batch input")
        if published:
            require(on_main[key] == raw, f"Unpublished {key} return")


def pull_requests():
    output = subprocess.check_output(
        ["gh", "api", "--paginate", f"repos/{REPO}/pulls?state=open&per_page=100",
         "--jq", ".[] | [.number,.title,.head.sha,.html_url,.head.ref,.head.repo.full_name,.base.ref,.draft] | @json"],
        text=True)
    found = {}
    for line in output.splitlines():
        number, title, sha, url, *rest = json.loads(line)
        # Include legacy dotted-ID PRs with nonstandard titles, e.g. evidence/10B.
        m = TITLE.match(title) or re.search(r"(?<![\w.])(\d+B?\.\d{3})(?![\d.])", title)
        if m:
            branch, source, target, draft = rest or [None] * 4
            # GitHub reports no repository for a deleted fork. That is a known source, and not this one.
            source = "" if rest and source is None else source
            found.setdefault(m[1], []).append(PullRequest(number, sha, url, branch, source, target, draft, title))
    return found


def show(task, online):
    """Display data, never run a command from another agent."""
    file = path(task)
    if file.is_file():
        data = validate(parse(file.read_bytes()), task)
        print(f"Local {file}")
        print(json.dumps(data, indent=2))
    elif file.with_name("draft.json").is_file():
        print(f"Unfinished evidence at {file.with_name('draft.json')}. No dispatch approval.")
        if file.with_name("progress.md").exists():
            print(f"Resume from {file.with_name('progress.md')}")
    else:
        print(f"No local return at {file}. Check open PRs and branches.")
    if online:
        for _, sha, url in pull_requests().get(task, []):
            print(f"Open {url} at {sha}")
            result = subprocess.run(["gh", "api", f"repos/{REPO}/contents/{file}?ref={sha}",
                                     "-H", "Accept: application/vnd.github.raw+json"], capture_output=True)
            if result.returncode:
                print("Return unavailable. Inspect the PR and comments before assigning.")
            else:
                print(json.dumps(validate(parse(result.stdout), task), indent=2))
    print("Review PR comments, diffs and commands before acting. Missing evidence never implies completion.")


def ownership():
    """The ownership module beside this file, also when Python runs isolated with -I."""
    if __package__:
        from . import claims
        return claims
    if "claims" not in sys.modules:
        import importlib.util
        spec = importlib.util.spec_from_file_location("claims", Path(__file__).resolve().with_name("claims.py"))
        sys.modules["claims"] = module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return sys.modules["claims"]


def owned_work(task):
    """Numbered plan work needs a claim. Maintenance IDs are reviewed by a maintainer instead."""
    return not task.startswith("ops-")


def require_owner(task, *, ready=False):
    """Return ``(manager, session)`` of the live claim held here, or ``(None, None)``.

    A ready numbered assignment always needs that claim. Diagnostics claim nothing, so a
    working or blocked report may be written without one, even while ownership is down.
    Nobody may stamp over an assignment that another session holds.
    """
    needed = ready and owned_work(task)
    claims = ownership()
    rule = (f"A ready {task} needs live ownership. Reserve it with plan.py --launch {task} or claims.py claim. "
            "Until then keep the return working or blocked.")
    if not needed and subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True).returncode \
            and not default_sessions(claims, task) and not any(name.startswith("SZM_OWNERSHIP_") for name in os.environ):
        print("Ownership not checked. This repository has no origin and holds no claim.", file=sys.stderr)
        return None, None
    try:
        manager = claims.open_manager()
        claim = manager.active_claims().get(task)
    except claims.StoreError as exc:
        require(not needed, f"{rule} Ownership is unavailable: {exc}")
        print(f"Ownership is unknown, so this report proves nothing about it. {exc}", file=sys.stderr)
        return None, None
    session = manager.held_here(task) if claim else None
    require(not claim or session,
            f"{task} is held by {claim['holder']}, session {claim['session_id']}. Do not stamp over that work. "
            "Preserve this branch and ask the owner for a transfer." if claim else "")
    if not claim and default_sessions(claims, task):
        message = f"Your claim on {task} expired or was closed. Claim it again before reporting results."
        require(not needed, f"{message} {rule} {claims.notice(manager.store)}".rstrip())
        print(message, file=sys.stderr)
    require(session or not needed, f"{rule} {claims.notice(manager.store)}".rstrip())
    return (manager, session) if session else (None, None)


def default_sessions(claims, task):
    return claims.default_keyring().sessions(task)


def contains(ancestor, commit, cwd=None):
    return subprocess.run(["git", "merge-base", "--is-ancestor", ancestor, commit], cwd=cwd,
                          capture_output=True).returncode == 0


def submit(data, manager, session, replaces=None):
    """Record a ready result in the ledger and copy the receipt into the return."""
    branch = subprocess.run(["git", "symbolic-ref", "--quiet", "--short", "HEAD"], capture_output=True, text=True)
    require(branch.returncode == 0, "Switch to the claimed branch before submitting. HEAD is detached.")
    data["ownership"] = manager.submit(data["task"], session_id=session, branch=branch.stdout.strip(),
                                       base=data["base"], tested=data["tested"], replaces=replaces,
                                       continues=lambda earlier: contains(earlier, data["tested"]))


def check_ownership(data, branch=None, receipts=None, cwd=None):
    """A ready assignment must carry the receipt that the ledger holds for it.

    The receipt was written while its session held the live claim, and stays after release,
    transfer or expiry. ``branch`` is the PR branch, when the return is the PR's own.
    ``receipts`` avoids a second read when the caller already has the recorded submissions.
    """
    task = data["task"]
    if data["status"] != "ready" or not owned_work(task):
        return
    evidence = data.get("ownership")
    eligible(evidence, "unowned", f"{task} has no ownership evidence. Claim it, then run returns.py stamp {task} on "
             "the claimed branch. A blocked or working report needs none.")
    eligible(branch is None or evidence["branch"] == branch, "wrong-branch",
             f"{task} was submitted from branch {evidence['branch']}, not {branch}. Continue the original PR, or claim "
             "and stamp on this branch.")
    note = ""
    if receipts is None:
        claims = ownership()
        try:
            manager = claims.open_manager(cwd)
            receipts, note = manager.receipts(), claims.notice(manager.store)
        except claims.StoreError as exc:
            raise SubmissionError("unverified",
                                  f"Cannot verify ownership of {task}, so it is not accepted. {exc}") from exc
    recorded = receipts.get(task)
    eligible(recorded, "unowned", f"The shared ledger has no submission of {task}. {note}".rstrip())
    eligible(recorded == evidence, "unowned",
             f"The ownership evidence of {task} is not the recorded submission. The ledger has {recorded['tested']} "
             f"from branch {recorded['branch']} by {recorded['holder']}. Reconcile on that submission."
             if recorded else "")


def published(task, raw):
    """True when exactly these bytes are already on main, such as a report from before ownership."""
    try:
        return main_blobs(Path.cwd(), [path(task)]) == [raw]
    except ValueError:
        return False


def board(number, online):
    if __package__:
        from . import plan
    else:
        import plan
    plan.verify_checkout()
    jobs, record = plan.load()
    batches = plan.cycle.execution_batches(jobs)
    trail = plan.working_products(jobs)
    claims = ownership()
    try:
        manager, held = plan.active_claims()
    except claims.StoreError as exc:
        manager, held = None, {}
        print(f"OWNERSHIP UNKNOWN. Do not assign work from this board. {exc}")
    else:
        if manager.store.inactive:
            print(f"DO NOT ASSIGN WORK FROM THIS BOARD. {claims.notice(manager.store)}")
    route, _, rows = plan.next_stage(jobs, trail, live=online, claims=held,
                                  receipts=manager.receipts if manager else None)
    print(f"Next: {route or 'finished'}. Working source: {trail[max(trail)]}. Owner review is separate.")
    if not route and number is None:
        return
    n = number if number is not None else int(route.rstrip("B"))
    require(n in batches, f"Select a batch from 10 to {max(batches)}")
    print(f"Batch {n}, {len(batches[n])} workers. Reports describe submissions, never approval.")
    if n == 10:
        print("Legacy worker evidence: docs/engineering/reviews/SET_10.md")
    try:
        found = pull_requests() if online else {}
    except (OSError, ValueError, subprocess.SubprocessError):
        found, online = {}, False
    if not online:
        print("Local reports only. Use --github or inspect open PRs before assigning.")
    for task in [*batches[n], f"{n}B.001"]:
        file = plan.ROOT / path(task)
        state = "legacy" if n == 10 and task in jobs else "no merged return"
        if file.exists():
            data = validate(parse(file.read_bytes()), task)
            state = f"{data['status']} → {data['next_owner']} ({file.relative_to(plan.ROOT)})"
        if task in record["accepted"]:
            state += " | owner receipt"
        if (file.parent / "draft.json").is_file() and not (file.parent / "handoff.json").exists():
            state += f" | unfinished draft at {file.with_name('draft.json').relative_to(plan.ROOT)}"
        if task.endswith("B.001") and n in trail:
            state += " | working revision available"
        if task in held:
            state += f" | claimed by {held[task]['holder']}, session {held[task]['session_id']}"
        print(f"{task:9s} {state}")
        prs = found.get(task, [])
        if len(prs) > 1:
            print("  Multiple candidates. Reconcile before assigning.")
        for num, sha, url in prs:
            print(f"  Open {url} at {sha} · inspect docs/reports/{task}/ on that head")
        if prs and task in rows:
            print(f"  Submission: {rows[task]['state']}. {rows[task].get('reason', '')}".rstrip())
    if route:
        print("Run python3 -B scripts/plan.py --next --live on clean main. Resume existing work first.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(required=True, dest="mode")
    new = commands.add_parser("new", help="Write a blank return from the task worktree, never overwrite")
    new.add_argument("task")
    new.add_argument("--base", required=True)
    criteria = commands.add_parser("criteria", help="Print the evidence rows for an existing report without editing it")
    criteria.add_argument("task")
    for mode in ("check", "stamp"):
        cmd = commands.add_parser(mode, help="Check the file" if mode == "check" else "Record the current tested commit")
        cmd.add_argument("task")
        if mode == "stamp":
            cmd.add_argument("--replaces", metavar="SHA", help="Discard an earlier submission on purpose by naming "
                             "its tested commit. Not needed when this branch contains it")
    view = commands.add_parser("board", help="Show merged reports and optionally open PRs")
    view.add_argument("number", type=int, nargs="?")
    view.add_argument("--github", action="store_true")
    inspect = commands.add_parser("show", help="Read a local return and optionally open PR checkpoints")
    inspect.add_argument("task")
    inspect.add_argument("--github", action="store_true")
    pr = commands.add_parser("pr", help="Validate a pull request against a GitHub event")
    pr.add_argument("event", type=Path)
    args = cli.parse_args()
    if args.mode == "criteria":
        path(args.task)
        print(json.dumps(rows_for(checklist(args.task)), indent=2, ensure_ascii=False))
        return
    if args.mode == "show":
        show(args.task, args.github)
        return
    if args.mode == "board":
        board(args.number, args.github)
        return
    if args.mode == "pr":
        event = json.loads(args.event.read_text())
        request = event["pull_request"]
        if dependabot(request.get("user") or {}):
            require(dependabot(event.get("sender") or {}), "Ask Dependabot to refresh this PR")
            check_dependency_pr(request)
            return
        source = request["head"]
        check_pr(request["base"]["sha"], source["sha"], request["title"], request["draft"], source["ref"],
                 source=(source["repo"] or {}).get("full_name", "") if "repo" in source else None,
                 target=request["base"].get("ref"))
        return
    require(not git("rev-parse", "--show-prefix"), "Run at the root of the task worktree")
    file = path(args.task)
    require(not file.is_symlink() and not any(p.is_symlink() for p in file.parents), "Use a regular report path")
    head = git("rev-parse", "HEAD")
    if args.mode == "new":
        base = git("rev-parse", "--verify", "--end-of-options", args.base + "^{commit}")
        data = template(args.task, base, head)
        data["checks"] = rows_for(checklist(args.task)) or [dict(command="", expected="", observed="", result="not-run")]
        file.parent.mkdir(parents=True, exist_ok=True)
        with file.open("x", encoding="utf-8") as out:
            out.write(json.dumps(data, indent=2) + "\n")
        print(f"Fill {file}. Keep PR [{args.task}] in draft until ready.")
    else:
        raw = file.read_bytes()
        data = parse(raw)
        if args.mode == "stamp":
            manager, session = require_owner(args.task, ready=data.get("status") == "ready")
            data["tested"] = head
            data.pop("ownership", None)
        validate(data, args.task)
        verify_git(data, head)
        if data["status"] == "ready":
            coverage(data, checklist(args.task))
        if args.mode == "check" and not published(args.task, raw):
            # The same branch rule as the PR check, before anything is pushed.
            branch = subprocess.run(["git", "symbolic-ref", "--quiet", "--short", "HEAD"], capture_output=True, text=True)
            check_ownership(data, branch.stdout.strip() or None)
        if args.mode == "stamp":
            # Last, so an incomplete return never leaves a receipt.
            if data["status"] == "ready" and owned_work(args.task):
                submit(data, manager, session, args.replaces)
                validate(data, args.task)
            file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{file}: {data['status']} at {data['tested']}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError, KeyError) as exc:
        sys.exit(f"Report check failed: {exc}")

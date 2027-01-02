"""Read Forge assignment evidence from this checkout. No fetch, scheduling or approval."""
import argparse
import ast
from collections import Counter
import csv
from functools import cache, cached_property
from hashlib import sha1, sha256
from importlib import import_module
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from scripts import plan
from docs.engineering.research import annual, evidence, library, register as reg

# Use the planner owner's public readers, including the later case overrides.
index = import_module("docs.reports.ops-planning-2027.reconstruction.index")
require = reg.check
ISSUED = "f6b546021c9867f46e2c7caabcc4b21e1a46ddd8"
CONTROL = "a975aeca154ea2b882ef85c6f719e2340abcc841"
PRIORITY = ("W01-12", "W01-18", "W03-02", "W03-08")
RULES = {
    "rights": "Comparison only. HOLD all unverified uses, including copying, dependencies, "
              "assets, model weights, data, training and redistribution. Preserve notices.",
    "credit": "None from lookup. Record input and product hashes, installed versions, units, "
              "independent expectation and tolerance, actual result and error, rejection, "
              "limits and independent replay on the candidate before claiming a result.",
    "approval": "No assignment, implementation, dependency or release approval.",
}


def check_file(pin, path, revision):
    """Local, already authorized bytes only. A match never changes rights."""
    require(revision == pin["revision"], "incompatible revision for " + pin["id"])
    require(pin["permission"].startswith("research only"), "unexpected rights decision")
    require(path.is_file() and path.stat().st_size == pin["inspection"]["bytes"],
            "changed source bytes for " + pin["id"])
    data = path.read_bytes()
    blob = sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    require(blob == pin["blob"] and sha256(data).hexdigest() == pin["inspection"]["sha256"],
            "changed source bytes for " + pin["id"])


def reference(item):
    pin = item["pin"]
    return dict(id=pin["id"], symbol=pin["symbol"], source=pin["url"], revision=pin["revision"],
                blob=pin["blob"], permission=pin["permission"],
                terms=pin["terms"], compare=item["compare_only"],
                limit=item["insufficient_for"], fallback=item["alternative"])


def comparisons():
    items = index.materials()
    links = plan.source_index()
    guide = (ROOT / plan.REFERENCES).read_text(encoding="utf-8")
    require(len(items) == len(links) == 107, "missing source pin")
    for key, item in items.items():
        pin = item["pin"]
        url = pin["url"]
        require(links.get(url) in pin["evidence"] and f"]({url}) | `{pin['blob']}`" in guide
                and pin["blob"] == pin["inspection"]["git_blob"]
                and f"/blob/{pin['revision']}/{pin['file']}#" in url and pin["symbol"],
                "missing or mismatched source, terms or version " + key)
    return {item["pin"]["url"]: reference(item) for item in items.values()}


def test_command(tests):
    if tests[0].endswith(".cpp"):
        return ('out=$(mktemp -d) && g++ -std=c++20 -I src tests/' + tests[0]
                + ' -o "$out/fit" && "$out/fit"')
    return "python3.12 -B -m pytest -q -p no:cacheprovider " + " ".join("tests/" + t for t in tests)


@cache
def python_symbols(path):
    return {node.name for node in ast.walk(ast.parse((ROOT / path).read_text(encoding="utf-8")))
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))}


@cache
def location(ref):
    path, symbol = ref.split(":")
    if path.endswith(".py"):
        found = symbol in python_symbols(path)
    else:
        text = (ROOT / path).read_text(encoding="utf-8")
        found = re.search(r"\b" + re.escape(symbol) + r"\s*\([^;]*\)\s*(?:const\s*)?\{", text)
    require(found, "missing caller " + ref)
    return ref


def decision(key, status, row, case):
    """Keep the 645 archived decisions open until the planner accepts new evidence."""
    if status == "partial":
        return None
    if status == "held":
        reason = row["hold_reason"]
        action = "Replace rejected comparison"
    elif status == "candidate":
        reason = "Planner candidate still needs independent replay, rights and device checks."
        action = "Replay proposal"
    elif row["implementations"]:
        reason = "Advisory reviewed in #158 only. Planner still reports a gap."
        action = "Submit advisory for planner review"
    else:
        reason = "No case-specific implementation or registered experiment in the reviewed library."
        action = "Investigate"
    require(reason, "unexplained decision " + key)
    return dict(case=key, priority=PRIORITY.index(key) + 1 if key in PRIORITY else None,
                planner=status, action=action, reason=reason,
                next_check=dict(input=case["inputs"], expected=case["expected"], negative=case["reject"]))


class Lookup:
    def __init__(self):
        self.pins = comparisons()
        self.examples = reg.read("batch14.json")
        self.jobs = plan.read_jobs()
        self.manifest = reg.read(library.MANIFEST)

    @cached_property
    def annual_index(self):
        return index.Index()

    @cached_property
    def records(self):
        return reg.register(reference=CONTROL)

    @cached_property
    def replay(self):
        prior = evidence.approved(CONTROL)
        cases = evidence.definitions()
        now = evidence.inventory(cases)
        require(cases.keys() == prior["results"].keys(), "review changed experiment inventory")
        affected = {}
        for key, (suite, case) in cases.items():
            status = evidence.classify(key, suite, case, now, prior)
            if status != "valid":
                affected[key] = status
        return dict(reference=CONTROL, affected=affected,
                    status="outdated — review changed inputs and replay" if affected
                    else "recorded inputs match, no live result credited")

    @cached_property
    def context(self):
        return annual.context(self.records)

    def worker(self, key):
        job = self.jobs[key]
        refs = [self.pins[url] for url in re.findall(plan.SOURCE, job.text) if url in self.pins]
        out = dict(id=key, title=job.title, brief="agent_plans/" + job.path,
                   comparisons=refs, research=self.manifest["assignments"].get(key, []))
        if job.group > 1:
            require(refs and len(refs) == job.text.count(" · [terms]("), key + " missing comparison pins")
        if key in self.examples:
            ex = self.examples[key]
            out.update(ex, example_command=test_command(ex["tests"]), issued=ISSUED, control=CONTROL)
            for ref in ex["callers"]:
                location(ref)
            for name in ex["tests"]:
                path, *symbols = name.split("::")
                require((ROOT / "tests" / path).is_file() and
                        all(s in python_symbols("tests/" + path) for s in symbols), "missing test " + name)
            del out["tests"]
            out["related"] = {i: library.subset(self.records[i], "name command rights limits")
                              for i in ex["related"]}
        elif job.group == 1:
            out.update(limit="Historical review only. No selected implementation.",
                       fallback="Read the original review input and pinned comparison in the brief.")
        else:
            def field(name):
                return re.search(r"^\*\*" + name + r"\*\* (.+)$", job.text, re.M)[1]
            out.update(inspect=job.scope, reuse=field("Integration"), proof=field("Prove"),
                       limit="Inspect scope on the issued product. A brief can name future paths.",
                       fallback=refs[0]["fallback"])
        out["research"] = {cap: self.manifest["capabilities"][cap]["name"] for cap in out["research"]}
        if out["research"]:
            out["background"] = "Use library.py packet " + key + " for related studies only."
            out["model_screening"] = {
                code: self.records[code]["commercial"] for cap in out["research"]
                for code in self.manifest["capabilities"][cap]["model_ids"]
            }
        return out

    def combined(self):
        keys = plan.set_keys(14, self.jobs)
        require(set(keys) == self.examples.keys(), "recheck batch 14 membership")
        return dict(id="14B.001", issued=ISSUED, control=CONTROL,
                    brief="agent_plans/sets/14B/14B.001.md",
                    reuse="Reconcile 14.001 and 15.001 once in cad_service/standard_parts.py "
                          "and webui/src/components/CadWorkbench.tsx. Replay all four on one SHA.",
                    example="Edit M8 pitch, reopen and compare family identity, cache key and thread "
                            "section. Recheck seat limits independently and keep supplier rights locked.",
                    negative="Reject stale geometry, reversed limits and missing layer rights. "
                             "One owned occurrence cannot qualify two real supplier instances.",
                    fallback="Keep the last valid product. Route failures back to the same IDs.",
                    workers=[self.worker(key) for key in keys])

    def case(self, key):
        book = self.annual_index
        case = book.case(key)
        name = case["case"]
        packet = library.packet(self.records, self.manifest, key, self.context)
        row = packet["annual_case"]
        require(row["case"] == name and row["title"] == case["title"], "case drift " + key)
        choice = case["current_selection"]
        status = choice["status"]
        selected = case["scoped_comparison"]
        sources = []
        for code in row["implementations"]:
            src = packet["evidence"][code]
            require(src["version"] in src["source"] and src["version"] in src["terms"]
                    and reg.SHA.fullmatch(src["blob"]), "incompatible source " + code)
            if status != "gap":
                require(src["source"] in choice["text"] and src["symbol"] in choice["text"],
                        "reconcile current module " + name)
            sources.append(dict(id=code, role="advisory only" if status == "gap" else status,
                                **library.subset(src, "source symbol version blob terms license commercial "
                                                      "obligations method limits tests alternatives")))
        if status == "held":
            require(not (sources or selected or row["experiments"]), "withdraw held comparison " + key)
        tests = {i: packet["evidence"][i]["command"] for i in row["experiments"]}
        worker = next((w for w in book.cases[name] if w["id"] == key), book.cases[name][0])
        result = dict(id=key, case=name, title=case["title"], planner=status,
                      research=row["status"], phase=row["phase"],
                      callers=[location(ref) for ref in dict.fromkeys([worker["anchor"], worker["adapter"]])],
                      reuse=choice["text"], prior_exclusion=case["upstream_hold"],
                      comparison=reference(selected) if selected else None,
                      implementation_studies=sources, experiments=tests,
                      datasets={i: self.records[i]["name"] for i in row["datasets"]},
                      example=case["inputs"], expected=case["expected"], negative=case["reject"],
                      adjacent_test=index.semantics.regression(worker),
                      fallback=case["independent_reference"], limit=case["limitation"],
                      decision=decision(name, status, row, case))
        if not (sources or selected):
            result["source_gap"] = "No usable source selected. Use the independent control."
        if status == "gap" and sources:
            path = "knowledge/rehearsal/" + name + ".json"
            advisory = reg.read(path)
            require(advisory["case"] == name and advisory["worker"] != advisory["reviewer"]
                    and advisory["report"]["decision"] == "accept", "recheck advisory " + name)
            result["advisory"] = reg.PREFIX + "/" + path
        if result["decision"]:
            stale = {k: self.replay["affected"][k] for k in tests if k in self.replay["affected"]}
            if stale:
                result["decision"]["replay_required"] = stale
        return result

    def queue(self):
        rows = [self.case(name)["decision"] for name in self.annual_index.cases]
        return sorted(filter(None, rows), key=lambda r: (r["priority"] or 5, r["case"]))

    def check(self):
        book = self.annual_index
        book.check()
        lines = (reg.HERE / "REGISTER.md").read_text(encoding="utf-8").splitlines()
        prior = {r["origin"]: r for r in reg.read("registry/leads.json")
                 if r["origin"].startswith("PR120 line ")}
        for lead in book.leads.values():
            line = lines[lead["line"] - 1]
            archived = prior.pop("PR120 line " + str(lead["line"]))
            require(lead["revision"] in line and lead["project"] in line
                    and lead["revision"] == archived["revision"]
                    and lead["reported_terms"] == archived["terms_reported"]
                    and lead["research_commercial"] == archived["commercial"], "changed #120 lead")
        require(not prior, "unmatched #120 lead")
        registry = (ROOT / "agent_plans/annual/registry.jsonl").read_text(encoding="utf-8").splitlines()
        workers = set()
        for entry in map(json.loads, registry):
            name, key = entry["requirement"], entry["id"]
            if not annual.CASE_ID.fullmatch(name):
                continue
            row = annual.lookup(self.records, key, self.context)
            require(key not in workers and book.workers[key] == row["case"] == name
                    and row["phase"] == entry["phase"] and row["planning_pins"] == entry["pins"],
                    "changed worker " + key)
            workers.add(key)
        require(workers == book.workers.keys() and len(workers) == 10400, "missing worker")
        queue = self.queue()
        with (reg.HERE / annual.backlog.QUEUE).open(encoding="utf-8", newline="") as stream:
            pending = {r["case"]: r for r in csv.DictReader(stream)}
        require(len(pending) == len(queue) == 645 and pending.keys() == {r["case"] for r in queue},
                "reconcile archived queue")
        for item in queue:
            old = pending[item["case"]]
            require(old["action"] == {"Replace rejected comparison": "replace rejected comparison",
                                      "Investigate": "investigate"}.get(item["action"], "independent review"),
                    "changed decision " + item["case"])
        for key in self.jobs:
            self.worker(key)
        self.combined()
        return dict(annual_cases=len(book.cases), core_workers=len(workers), pending=len(queue),
                    actions=Counter(r["action"] for r in queue), file_pins=len(self.pins),
                    discovery_leads=len(book.leads), briefs=len(self.jobs), approvals=0,
                    replay=self.replay)

    def find(self, key):
        if key == "14B.001":
            result = self.combined()
        elif key in self.jobs:
            result = self.worker(key)
        else:
            result = self.case(key)
        return dict(**result, replay=self.replay, **RULES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("key", nargs="?", help="14.001, 14B.001, 78.002 or W02-02")
    group.add_argument("--queue", action="store_true")
    group.add_argument("--check", action="store_true")
    group.add_argument("--verify", nargs=3, metavar=("PIN", "REVISION", "LOCAL_FILE"))
    args = parser.parse_args()
    try:
        book = Lookup()
        if args.verify:
            key, revision, path = args.verify
            check_file(index.materials()[key]["pin"], Path(path), revision)
            result = dict(match=key, **RULES)
        elif args.check:
            result = book.check()
        elif args.queue:
            result = book.queue()
        else:
            result = book.find(args.key)
        unicode_output = getattr(sys.stdout, "encoding", None) in ("utf-8", "utf8")
        print(json.dumps(result, ensure_ascii=not unicode_output, indent=2, allow_nan=False))
    except (ValueError, KeyError, OSError, ImportError) as exc:
        parser.error(f"{exc}. Check the ID and checkout inputs. Reconcile changed pins before use.")


if __name__ == "__main__":
    main()

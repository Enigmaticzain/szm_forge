"""Offline shape and prompt checks. All advice stays inert."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from itertools import product
from pathlib import Path
from statistics import median
from time import perf_counter

from scripts import annual, annual_runtime as runtime, returns
from .lab import planner

KINDS = ("sources", "skills", "checks")
require = returns.require


def validate(row, kind, answer):
    fixed = dict(schema=1, id=row["id"], case=row["requirement"], phase=row["phase"], kind=kind)
    prefix = f"{row['id']} {kind}: "
    require(type(answer) is dict and set(answer) == {*fixed, "status", "steps", "evidence", "limits"}
            and all(type(answer[k]) is type(v) and answer[k] == v for k, v in fixed.items()),
            prefix + "wrong shape or stale identity")
    status = answer["status"]
    require(status in ("available", "partial", "gap", "hold"), prefix + "bad status")
    for name in ("steps", "evidence", "limits"):
        values = answer[name]
        require(type(values) is list and len(values) <= 32 and
                all(type(s) is str and s.strip() and len(s.encode()) <= 4096 for s in values),
                prefix + "invalid or oversized " + name)
    require(answer["steps"] and (status == "available" or answer["limits"])
            and (status in ("gap", "hold") or answer["evidence"]), prefix + "missing guidance or evidence")
    return answer


def advice(row, kind, provider):
    original = deepcopy(row)
    a = validate(row, kind, provider(original))
    require(row == original, "Provider mutated " + row["id"])
    frozen = runtime.encoded(a)
    b = validate(row, kind, provider(original))
    require(original == row and frozen == runtime.encoded(b), "Unstable guidance " + row["id"])
    return a


def synthetic(row, kind):
    step = dict(sources="Check rights separately against the pinned reference",
                skills=f"Read the forge-{row['track']} failure control",
                checks="Reproduce the adverse case and compare with the saved state")[kind]
    return dict(schema=1, id=row["id"], case=row["requirement"], phase=row["phase"],
                kind=kind, status="partial", steps=[step], evidence=["scripts/annual.py"],
                limits=["Synthetic fixture only"])


def panel(row, providers, *, rights, integration):
    items = [advice(row, kind, fn) for kind, fn in providers.items()]
    if rights is not True or any(a["status"] == "hold" for a in items):
        return "hold"
    if not integration or set(providers) != set(KINDS):
        return "missing"
    return "guidance only"


def combinations(row):
    results = Counter()
    for mask in product((False, True), repeat=4):
        providers = {k: (lambda r, kind=k: synthetic(r, kind))
                     for k, present in zip(KINDS, mask[1:], strict=True) if present}
        status = panel(row, providers, rights=True, integration=mask[0])
        require(status == ("guidance only" if all(mask) else "missing"), "Missing module counted")
        results[status] += 1
    broken = [dict(id="stale"), dict(phase=row["phase"]+1), dict(case="stale"),
              dict(steps=[]), dict(evidence=[]), dict(limits=[]), dict(schema=True), dict(extra=1)]
    for change in broken:
        try:
            advice(row, "sources", lambda r: synthetic(r, "sources") | change)
        except ValueError:
            continue
        raise AssertionError("Malformed provider accepted")
    providers["sources"] = lambda r: synthetic(r, "sources") | dict(status="available", limits=[])
    require(panel(row, providers, rights=False, integration=True) == "hold", "Example overrode denial")
    return dict(masks=results, rejected=len(broken), denied="hold", synthetic=True)


def samples(groups):
    picks = {}
    for group in groups:
        for row in group[:-1]:
            role = annual.tools.role(row)
            if row["phase"] <= 10:
                picks.setdefault((row["track"], role, row["side"]), (group, row))
            elif row["environment"] == annual.LAPTOP:
                picks.setdefault("laptop", (group, row))
    require(len(picks) == 37, "Need nine tracks, both roles, both sides and a laptop")
    return [*picks.values(), (groups[0], groups[0][-1])]


def contract(groups):
    digest = sha256()
    for group in groups:
        for row in group:
            digest.update(runtime.encoded([row, runtime.criteria(group, row)]))
    return digest.hexdigest()


def probe(root, groups, providers):
    counts, times, sizes, details = Counter(), [], [], []
    for group, row in samples(groups):
        key = row["id"]
        start = perf_counter()
        text = planner(root, "--annual", "prompt", key)
        times.append(perf_counter()-start)
        sizes.append(len(text.encode()))
        expected = runtime.brief(group, row)
        require("PREVIEW ONLY" in text and row["environment"] in text and key in text and
                returns.requirements(key, text) == returns.requirements(key, expected), "Changed brief " + key)
        core = row is not group[-1] and row["phase"] <= 10
        signals = dict(caller=row["anchor"] in text, source=any(p in text for p in row["pins"]),
                       skill=f"forge-{row['track']}" in text and "steps" in text,
                       control=(annual.semantics.regression(row) in text or
                                (row["phase"] == 11 and "unittest scripts.test_workshop_identity" in text)) and
                       (not core or row["negative"] in text),
                       handoff="## Handoff" in text and "docs/reports/README.md" in text,
                       explicit_return="returns.py" in text or "return.json" in text)
        if core:
            for kind, provider in providers.items():
                answer = advice(row, kind, provider)
                signals[kind + "_linked"] = any(step in text for step in answer["steps"])
        if row.get("requirement") == "W02-02":
            path, symbol = row["anchor"].split(":")
            require(f"def {symbol}(" in (root/path).read_text(encoding="utf-8")
                    and (root / annual.semantics.regression(row)).is_file()
                    and (root / f".agents/skills/forge-{row['track']}/SKILL.md").is_file()
                    and "returns.py" in (root / "docs/reports/README.md").read_text(encoding="utf-8")
                    and all(signals[name] for name in ("caller", "source", "skill", "control", "handoff")),
                    "Broken worker trail at " + key)
        counts.update(signals)
        details.append(dict(id=key, track=row["track"], role=annual.tools.role(row),
                            side=row.get("side"), bytes=sizes[-1], missing=[k for k,v in signals.items() if not v]))
    return dict(samples=details, hits=counts, bytes=[min(sizes), median(sizes), max(sizes)],
                seconds=[round(median(times), 4), round(max(times), 4)])


def all_rows(groups, providers):
    counts = Counter()
    seen = set()
    # Recompute the two-start thread witness separately from the advice.
    thread = next(r for g in groups for r in g[:-1] if r["requirement"] == "W02-02")
    annual.physical_control(thread)
    try:
        annual.physical_control(thread | {"target": "4.5 mm within 1 μm with starts offset 180 degrees"})
    except ValueError as exc:
        require("W02-02" in str(exc), "Unexpected negative result")
    else:
        raise AssertionError("Single-start result passed for a two-start thread")
    for group in groups:
        if group[0]["phase"] > 10:
            continue
        for row in group[:-1]:
            require(row["id"] not in seen, "Duplicate worker")
            seen.add(row["id"])
            for kind, provider in providers.items():
                answer = advice(row, kind, provider)
                counts[kind + "/" + answer["status"]] += 1
    require(len(seen) == 10400, "Incomplete core coverage")
    return dict(core=len(seen), outcomes=counts, thread="9 mm, rejected 4.5 mm")


def reviewed(root, reference):
    # Only the explicitly reviewed CONTROL interpreter reaches these imports.
    from docs.engineering.research import brief_sources, brief_skills, brief_checks
    providers = dict(sources=brief_sources.advise, skills=brief_skills.advise, checks=brief_checks.advise)
    for module in (brief_sources, brief_skills, brief_checks):
        require(Path(module.__file__).resolve().is_relative_to(root / "docs/engineering/research"),
                "Unexpected import origin")
    groups = list(annual.generate())
    require(contract(groups) == reference, "Planner row or acceptance drift")
    annual.check_graph(groups)
    annual.validate_prompts(groups)
    prompts = probe(root, groups, providers)
    result = all_rows(groups, providers)
    result.update(prompts=prompts, evidence="reviewed controls only")
    if (any(prompts["hits"][k+"_linked"] != 36 for k in KINDS)
            or any(prompts["hits"][k] != 38 for k in ("caller", "source", "control", "handoff"))):
        result["evidence"] = "partial: verify provider rendering in the actual prompt"
    return result

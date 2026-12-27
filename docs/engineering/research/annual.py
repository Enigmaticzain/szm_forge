"""Read-only evidence matrix for the planning and architecture previews."""

from collections import Counter, defaultdict
import csv
from hashlib import sha256
import io
import json
import re

if __package__:
    from . import register as reg, backlog
else:
    import register as reg
    import backlog

check = reg.check
ARCH = "0b025df5bba1f5231579585f610ba5debab4b39b"
SNAPSHOT = "planning-interface/annual-inputs.json"
MATRIX = "planning-interface/coverage.csv"
SUMMARY = "planning-interface/coverage.json"
CASE_ID = re.compile(r"W\d\d-\d\d")
WORKER_ID = re.compile(r"([1-9]\d*)\.0(\d\d)")


def from_git():
    """Reconstruct the compact join keys from the two immutable upstream commits."""
    plan = "agent_plans/annual/"

    def read(path):
        return reg.catalog.git("show", reg.ANNUAL + ":" + path)

    registry = read(plan + "registry.jsonl")
    rows = [json.loads(line) for line in registry.splitlines()]
    names = defaultdict(list)
    for file in ("first", "middle", "last"):
        for line in read(plan + file + ".txt").splitlines():
            title = line.split("|")[0]
            if title.startswith("@"):
                week = "W" + title[1:]
            else:
                fields = line.split("|")
                check(len(fields) == 4 and all(fields), week + " case criteria")
                names[week].append(fields)
    routes = read(plan + "routes.txt").splitlines()
    arch = reg.catalog.git("show", ARCH + ":docs/engineering/core-architecture/capabilities.json")
    boundaries = json.loads(arch)["capabilities"]
    refs = json.loads(read("docs/reports/ops-planning-2027/research/verified.json"))
    fields = "name repository revision file symbol url blob evidence terms permission".split()
    pins = {row["id"]: {k: row[k] for k in fields} for row in refs}
    check(len(pins) == len(refs) == 107, "planner source identities")
    return join(rows, names, routes, pins, boundaries)


def join(rows, names, routes, pins, boundaries):
    check(len(rows) == len({r["id"] for r in rows}) == 10980, "annual row identities")
    check(len(routes) == len(names) == 52, "week inputs")
    sets = defaultdict(dict)
    groups = {}
    workers = set()
    counts = Counter()
    for row in rows:
        case = row["requirement"]
        if not CASE_ID.fullmatch(case):
            if re.fullmatch(r"gate-[0-9]+", case):
                counts["gate"] += 1
            else:
                check(case.startswith("M"), "unclassified planning row")
                counts["migration"] += 1
            continue
        counts["worker"] += 1
        key, index = case.split("-")
        phase = row["phase"]
        check(key == f"W{row['week']:02}" and 1 <= int(index) <= 20 and 1 <= phase <= 10, case)
        check((case, phase) not in workers, case + " repeated phase")
        workers.add((case, phase))
        m = WORKER_ID.fullmatch(row["id"])
        check(m and m[2] == index, case + " assignment suffix")
        start = int(m[1])
        check(sets[key].setdefault(phase, start) == start, case + " phase set")
        check(
            groups.setdefault(case, row["pins"]) == row["pins"]
            and row["pins"]
            and set(row["pins"]) <= pins.keys(),
            case + " inconsistent planner sources",
        )
    check(counts == dict(worker=10400, gate=532, migration=48), "annual partition")
    weeks = {}
    for i, route in enumerate(routes, 1):
        key = f"W{i:02}"
        start = sets[key][1]
        check(len(names[key]) == 20 and sets[key] == {j: start + j - 1 for j in range(1, 11)}, key)
        weeks[key] = dict(
            first=start,
            route=route.split("|")[2],
            cases=[
                dict(
                    title=title,
                    requirement=req,
                    comparator=proof,
                    negative=challenge,
                    pins=groups[f"{key}-{n:02}"],
                )
                for n, (title, req, proof, challenge) in enumerate(names[key], 1)
            ],
        )
    return dict(
        annual=reg.ANNUAL,
        architecture=ARCH,
        counts=dict(counts),
        weeks=weeks,
        pins=pins,
        boundaries={
            k: {field: v[field] for field in ("boundary", "api", "next")}
            for k, v in boundaries.items()
        },
    )


SCIENCE = "trials/discovery/science.json"


def science(records, review):
    data = reg.read(SCIENCE)
    check(
        data["runner"] == reg.fingerprint(reg.HERE / "trials/discovery/compare.py")
        and data["environment"] == reg.fingerprint(reg.HERE / "trials/environment.json"),
        "supplemental runner drift",
    )
    check(
        data["command"] == "python -B -m docs.engineering.research.trials.discovery.compare",
        "science command",
    )
    for key, entry in data["cases"].items():
        wk, num = key.split("-")
        source = records[entry["repository_id"]]
        check(
            entry["repository_id"] in review[wk]["cases"][num]
            and entry["version"] == source["version"],
            key + " supplemental source",
        )
        pin = source["repository"] + "/blob/" + source["version"] + "/"
        for label, digest in [("source", "blob"), ("tests", "test_blob")]:
            check(
                entry[label].startswith(pin) and reg.SHA.fullmatch(entry[digest]),
                key + " supplemental " + label,
            )
        reg.required(entry, ["symbol", "observed", "method", "limits"])
        check(entry["installed_source_matches"] is True, key + " installed module")
    return data


def context(records):
    inputs = reg.read(SNAPSHOT)
    review = reg.read("registry/annual.json")
    check(inputs["annual"] == reg.ANNUAL and inputs["architecture"] == ARCH, "mapping version")
    check(
        inputs["weeks"].keys() == review.keys() == {f"W{i:02}" for i in range(1, 53)},
        "annual weeks",
    )
    index = {}
    for week, entry in inputs["weeks"].items():
        case = review[week]
        reg.required(case, ["topic", "check", "architecture"])
        check(case["architecture"] in inputs["boundaries"], week + " architecture")
        check(
            len(entry["cases"]) == 20 and case["cases"].keys() <= {f"{i:02}" for i in range(1, 21)},
            week,
        )
        for item in entry["cases"]:
            reg.required(item, ["title", "requirement", "comparator", "negative", "pins"])
        for phase in range(10):
            num = entry["first"] + phase
            check(num not in index, week + " set overlap")
            index[num] = (week, phase + 1)
    inputs["planner"] = reg.read(backlog.PLANNER)
    decisions = inputs["planner"]
    check(decisions["annual"] == reg.ANNUAL, "planner review revision")
    check(
        len(decisions["gaps"]) == len(set(decisions["gaps"])) == 635
        and len(decisions["held"]) == 10
        and not set(decisions["held"]).intersection(decisions["gaps"]),
        "planner review partition",
    )
    inputs["science"] = science(records, review)
    return inputs, review, index


def module_source(records, experiment):
    module = records[experiment]["module_review"]
    reg.required(
        module, ["version", "symbol", "source", "blob", "tests", "test_blob", "terms", "terms_blob"]
    )
    candidates = [
        key
        for key, src in records.items()
        if key.startswith("SRC-")
        and src.get("version") == module["version"]
        and module["source"].startswith(src["repository"] + "/blob/" + module["version"] + "/")
    ]
    check(len(candidates) == 1, experiment + " module repository and revision")
    pin = records[candidates[0]]["repository"] + "/blob/" + module["version"] + "/"
    for field, blob in [
        ("source", "blob"),
        ("tests", "test_blob"),
        ("terms", "terms_blob"),
        ("drive", "drive_blob"),
    ]:
        if field in module:
            check(
                module[field].startswith(pin) and reg.SHA.fullmatch(module[blob]),
                experiment + " module " + field,
            )
    return candidates[0]


def coverage(records, ctx, key):
    inputs, review, _ = ctx
    week, num = key.split("-")
    group = inputs["weeks"][week]
    spec = review[week]
    case = group["cases"][int(num) - 1]
    refs = spec["cases"].get(num, [])
    check(
        len(refs) == len(set(refs)) and set(refs) <= records.keys(),
        key + " missing or duplicate reference",
    )
    check(all(i[:3] in ("CAP", "SRC", "EXP") for i in refs), key + " evidence type")
    caps = [i for i in refs if i.startswith("CAP-")]
    src = [i for i in refs if i.startswith("SRC-")]
    exp = [i for i in refs if i.startswith("EXP-")]
    check(not refs or caps, key + " capability")
    planner_status = backlog.state(inputs["planner"], key)
    if planner_status == "held":
        check(not refs and key not in inputs["science"]["cases"], key + " planner hold")
    for source in src:
        if "annual_case" in records[source]:
            check(records[source]["annual_case"] == key, key + " source mismatch")
    for test in exp:
        if "annual_case" in records[test] and test.startswith("EXP-031"):
            check(records[test]["annual_case"] == key, key + " early case mismatch")
    impl = [i for i in src if records[i]["maturity"] >= "R2"]
    pending = [i for i in src if i not in impl]
    for experiment in exp:
        if "module_review" in records[experiment]:
            check(module_source(records, experiment) in impl, key + " module omitted")
    prs = [records[i]["prototype"] for i in exp if "prototype" in records[i]]
    check(case["pins"] and set(case["pins"]) <= inputs["pins"].keys(), key + " planning pins")
    # A bounded comparison can inform a case, but cannot qualify every phase.
    return dict(
        case=key,
        title=case["title"],
        first_worker=f"{group['first']}.0{num}",
        last_worker=f"{group['first'] + 9}.0{num}",
        topic=spec["topic"],
        architecture=spec["architecture"],
        capabilities=caps,
        planning_pins=case["pins"],
        implementations=impl,
        candidates=pending,
        experiments=exp,
        prototypes=prs,
        supplemental_comparison=key in inputs["science"]["cases"],
        status="partial" if impl or exp else "gap",
        planner_status=planner_status,
        missing_implementation=not impl,
        missing_experiment=not exp,
        rights_review=[i for i in src if records[i]["commercial"] != "conditional"],
        special_terms=[
            i for i in src if re.search("GPL|NASA|LicenseRef|NonCommercial", records[i]["license"])
        ],
        missing_target_hardware=True,
    )


def lookup(records, request, ctx=None):
    if not (WORKER_ID.fullmatch(request) or CASE_ID.fullmatch(request)):
        return None
    ctx = ctx or context(records)
    inputs, review, index = ctx
    phase = None
    if m := WORKER_ID.fullmatch(request):
        if int(m[1]) not in index:
            return None
        week, phase = index[int(m[1])]
        num = m[2]
    else:
        week, num = request.split("-")
    if week not in review or not 1 <= int(num) <= 20:
        return None
    row = coverage(records, ctx, week + "-" + num)
    criteria = inputs["weeks"][week]["cases"][int(num) - 1]
    selected = row["implementations"]
    tests = row["experiments"]
    specific = {module_source(records, t): "R2" for t in tests if "module_review" in records[t]}
    supplemental = inputs["science"]["cases"].get(row["case"])
    if supplemental:
        specific[supplemental["repository_id"]] = "R3"
        row["supplemental"] = dict(supplemental, command=inputs["science"]["command"])
    boundary = inputs["boundaries"][row["architecture"]]
    # Planner criteria are acceptance targets, never observations. Only the
    # explicitly selected case edges provide a module or reproducible evidence.
    row.update(
        hold_reason=inputs["planner"]["held"].get(row["case"], {}).get("reason"),
        requirement=criteria["requirement"],
        comparator=criteria["comparator"],
        negative=criteria["negative"],
        implementation=selected[0] if selected else None,
        alternatives=selected[1:],
        procedure=(
            "Work on a revision-pinned copy. "
            + criteria["requirement"]
            + ". "
            + review[week]["check"]
            + " "
            + boundary["next"]
        ),
        verification="Compare independently. "
        + criteria["comparator"]
        + ". Challenge the result. "
        + criteria["negative"]
        + ".",
        limitations=(
            "Coverage is limited to the cited methods and fixtures. "
            + ("No reviewed module for this case. " if not selected else "")
            + ("No registered experiment. " if not tests else "")
            + "Confirm rights, units, applicability, target cost and hardware before adoption."
        ),
        methods=[k for i in tests for k in records[i]["links"] if k.startswith("ALG-")],
        skills=sorted(
            {
                k
                for i in tests
                + [v for v in selected if records[v].get("annual_case") == row["case"]]
                for k in records[i]["links"]
                if k.startswith("SKL-")
            }
        ),
        datasets=sorted({k for i in tests for k in records[i]["links"] if k.startswith("DAT-")}),
        evidence_levels={
            i: specific.get(i, records[i]["maturity"]) for i in selected + row["candidates"]
        },
        planning_scope="Upstream context only. No research credit, license clearance or execution inferred from a planning pin.",
        phase=phase,
        check=review[week]["check"],
        route=inputs["weeks"][week]["route"],
        boundary=inputs["boundaries"][row["architecture"]],
        planning_references={p: inputs["pins"][p] for p in row["planning_pins"]},
        annual_revision=inputs["annual"],
        architecture_revision=inputs["architecture"],
    )
    return row


def documents(records):
    ctx = context(records)
    rows = [
        coverage(records, ctx, f"{week}-{i:02}") for week in sorted(ctx[1]) for i in range(1, 21)
    ]
    csvfile = io.StringIO(newline="")
    writer = csv.DictWriter(csvfile, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: " ".join(v) if isinstance(v, list) else v for k, v in row.items()})
    text = csvfile.getvalue()
    used = set().union(*(row["planning_pins"] for row in rows))
    repos = {r["repository"].lower(): k for k, r in records.items() if k.startswith("SRC-")}
    repos["https://github.com/safetensors/safetensors"] = "SRC-0302"
    summary = dict(
        annual=reg.ANNUAL,
        architecture=ARCH,
        inputs=SNAPSHOT,
        matrix=MATRIX,
        comparisons=SCIENCE,
        comparison_sha256=reg.fingerprint(reg.HERE / SCIENCE),
        criteria_sha256=reg.fingerprint(reg.HERE / SNAPSHOT),
        selection_sha256=reg.fingerprint(reg.HERE / "registry/annual.json"),
        sha256=sha256(text.encode()).hexdigest(),
        cases=len(rows),
        phases_per_case=10,
        rows=ctx[0]["counts"],
        pins_used=len(used),
        repository_overlap={
            k: repos.get(ctx[0]["pins"][k]["repository"].lower()) for k in sorted(used)
        },
        overlap_scope="Repository identity only. Check revision, file, method and rights independently.",
        status={s: sum(row["status"] == s for row in rows) for s in ("full", "partial", "gap")},
        cases_with={
            k: sum(bool(row[k]) for row in rows)
            for k in (
                "implementations",
                "missing_implementation",
                "candidates",
                "experiments",
                "missing_experiment",
                "supplemental_comparison",
                "rights_review",
                "special_terms",
                "missing_target_hardware",
                "prototypes",
            )
        },
    )
    return {
        **backlog.documents(records, ctx[0], rows),
        MATRIX: text,
        SUMMARY: json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
    }

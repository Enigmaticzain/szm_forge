"""Independent structural replay against planner prompts and published pages."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import unquote

from docs.engineering.research import brief_skills as skills
from scripts import annual, annual_semantics as semantics


class Routes(unittest.TestCase):
    def test_every_core_row(self):
        counts, unresolved, week_changes, reviews = Counter(), Counter(), Counter(), Counter()
        ids, cases, laptop = set(), set(), []
        fields = set("schema id case phase kind status steps evidence limits".split())
        for group in annual.generate():
            laptop.extend(row["id"] for row in group if row["environment"] == annual.LAPTOP)
            if group[0]["phase"] == 11:
                continue
            page = (annual.BASE / f"library/{group[0]['set']}.md").read_text(encoding="utf-8")
            for row in group[:-1]:
                key, case, phase, track = (row[k] for k in ("id", "requirement", "phase", "track"))
                self.assertNotIn(key, ids)
                self.assertNotIn((case, phase), cases)
                ids.add(key)
                cases.add((case, phase))
                before = deepcopy(row)
                advice = skills.advise(row)
                self.assertEqual(row, before)
                self.assertEqual(set(advice), fields)
                self.assertEqual(advice, json.loads(json.dumps(advice, allow_nan=False)))
                self.assertEqual([advice[k] for k in ("schema", "kind", "id", "case", "phase")],
                                 [1, "skills", key, case, phase])
                decision = semantics.decision(row)
                partial = bool(decision["quarantine"] or row["selection"]["status"] == "held")
                self.assertEqual(advice["status"], "partial" if partial else "available", (key, advice))
                counts[track, phase] += 1
                unresolved[track, phase] += partial
                week_changes[track] += track != group[-1]["track"]
                for field in ("steps", "evidence", "limits"):
                    self.assertTrue(0 < len(advice[field]) <= 12)
                    for item in advice[field]:
                        self.assertTrue(item.strip() and len(item.encode()) <= 256)
                for path in advice["evidence"]:
                    self.assertTrue((skills.ROOT / path).is_file(), path)
                text = "\n".join(advice["steps"])
                self.assertIn(f"## {key} · {row['title']}", page)
                self.assertEqual(row["environment"], annual.CLOUD)
                self.assertIn(f"{row['environment']} · {row['role']}", page)
                self.assertIn(f"{case} · forge-{track}", page)
                self.assertIn(f".agents/skills/forge-{track}/SKILL.md", advice["evidence"])
                self.assertIn(f"forge-{track} step ", text)
                for ref in ("anchor", "adapter"):
                    annual.implementation(row[ref])
                for field in ("environment", "role", "anchor", "adapter", "title", "method",
                              "target", "negative", "witness"):
                    self.assertIn(row[field], text, (key, field))
                for value in row["inputs"] + row["scope"]:
                    self.assertIn(value, text)
                if phase >= 3:
                    self.assertIn(row["trial_case"], text)
                    self.assertIn("Read-only peer " + row["inputs"][-1], text)
                if phase == 10:
                    self.assertEqual(row["scope"], [f"docs/reports/{key}"])
                    self.assertIn("Report only, no code edits", text)
                    self.assertIn("outside the author group", text)
                    self.assertNotIn("Writes confined", text)
                else:
                    self.assertIn("Writes confined", text)
                if phase == 2:
                    self.assertIn("without production calls", text)
                if not row["track_action"]:
                    self.assertTrue(any(len(x) > 80 and x in row["action"] for x in advice["steps"]))
                procedure = semantics.PROCEDURES[decision["procedure"]]
                reviews[track] += track != procedure[0]
                self.assertIn(f"Independent forge-{procedure[0]} steps 3–4", text)
                self.assertIn(f"independent forge-{procedure[0]} specialist", semantics.review(row))
                self.assertIn(procedure[1], text)
                deliverable = semantics.DELIVERABLES[phase][row["side"] if phase >= 3 else 0]
                self.assertIn(deliverable, text)
                self.assertIn(deliverable, semantics.instruction(row))
                self.assertIn(semantics.SAFETY[track], advice["limits"])
                self.assertIn("laptop", advice["limits"][0])
        self.assertEqual(len(ids), 10400)
        self.assertEqual(len({c for c, p in cases}), 1040)
        self.assertEqual((sum(week_changes.values()), sum(reviews.values())), (2440, 3550))
        self.assertEqual((len(laptop), laptop[-1]), (13, "599B.001"))
        for track in annual.SPECIALIST:
            pairs = [(counts[track, p], unresolved[track, p]) for p in range(1, 11)]
            self.assertEqual(len(set(pairs)), 1)
            print(track, "each phase (total, partial)", pairs[0],
                  "all phases mixed/review", week_changes[track], reviews[track])
        print(len(ids), "routes,", sum(unresolved.values()), "partial,", len(laptop), "laptop rows excluded")

    def test_inventory_links(self):
        root = skills.ROOT
        research = root / "docs/engineering/research"
        text = (research / "INDEX.md").read_text(encoding="utf-8")
        records = re.findall(r"^- (SKL-\d+) .*?\(([^)]+/SKILL.md)\)", text, re.M)
        self.assertEqual(len(dict(records)), 23)
        references = {(research / p).resolve() for _, p in records}
        self.assertEqual(references, set((research / "skills").glob("*/SKILL.md")))
        for track in annual.SPECIALIST:
            path = root / f".agents/skills/forge-{track}/SKILL.md"
            body = path.read_text(encoding="utf-8")
            self.assertIn(f"replay.py --track {track}", body)
            entry = re.search(r"Start at `([^`]+)`", body)
            self.assertIsNotNone(entry)
            self.assertTrue((root / entry[1]).is_file())
            self.assertIn("## Failure handling", body.split("## Worked control")[1])
            self.assertEqual(re.findall(r"^(\d+)\. ", body, re.M), list("1234"))
            references.add(path)
        references.add(Path(__file__).with_name("README.md"))
        for path in references:
            body = path.read_text(encoding="utf-8")
            for link in re.findall(r"\]\((?!https?://)([^)#]+)", body):
                target = (path.parent / unquote(link)).resolve()
                self.assertTrue(target.is_relative_to(root) and target.exists(), (path, link))

    def test_key_decisions(self):
        phrases = {"W02-02": "lead", "W10-01": "clearance", "W27-01": "revision before ranking",
                   "W36-01": "no translation", "W44-01": "unique picks"}
        for row in skills.core():
            case = row["requirement"]
            if case in phrases:
                self.assertIn(phrases[case], " ".join(skills.advise(row)["steps"]), row["id"])

    def test_substitutions_and_independence(self):
        worker = next(skills.core())
        reviewer = next(r for r in skills.core() if r["phase"] == 10)
        for row, changes in [(worker, dict(track="solver")), (worker, dict(phase=2)),
                             (worker, dict(environment=annual.LAPTOP)), (worker, dict(role="Approver")),
                             (worker, dict(adapter="../other.py:run")), (worker, dict(inputs=[])),
                             (reviewer, dict(scope=worker["scope"])),
                             (reviewer, dict(action="Edit production and approve"))]:
            advice = skills.advise(dict(row, **changes))
            self.assertEqual(advice["status"], "hold")
            self.assertFalse(advice["evidence"])
            self.assertIn("Stop", advice["steps"][0])
        for group in annual.generate():
            if group[0]["phase"] == 11:
                self.assertEqual(skills.advise(group[-2])["status"], "hold")
                self.assertEqual(skills.advise(group[-1])["status"], "hold")
                break

    def test_fresh_inputs_and_broken_guide(self):
        row = next(skills.core())
        expected = skills.advise(row)
        self.assertEqual(expected["status"], "available")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "SKILL.md"
            with patch.object(skills, "_skill", return_value=str(path)):
                self.assertEqual(skills.advise(row)["status"], "hold")
                path.write_text("---\nname: wrong\n---\n2. Other\n")
                self.assertIn("Wrong specialist", skills.advise(row)["limits"][0])
                path.write_text(f"---\nname: {path.parent.name}\n---\n3. Compare\n4. Report\n")
                self.assertIn("ambiguous step 2", skills.advise(row)["limits"][0])
            with patch.object(skills, "_INPUTS", (path,)):
                self.assertIn("inputs changed", skills.advise(row)["limits"][0])
        altered = expected["steps"].copy()
        expected["steps"].clear()
        self.assertEqual(skills.advise(row)["steps"], altered)

    def test_read_only_consumer(self):
        # An unfinished neighbor supplies no reference or check. Neither fixture
        # may be imported, run as a command, or determine skill availability.
        row = next(skills.core())
        results = []
        for kind in ("sources", "skills", "checks"):
            if kind == "skills":
                results.append(skills.advise(row))
            else:
                results.append(dict(schema=1, id=row["id"], case=row["requirement"],
                                    phase=row["phase"], kind=kind, status="gap", evidence=[],
                                    steps=["Withhold unsupported claims."], limits=["fixture"]))
        self.assertEqual([r["status"] for r in results], ["gap", "available", "gap"])
        self.assertEqual(len({tuple(sorted(r)) for r in results}), 1)
        self.assertEqual(results, json.loads(json.dumps(results)))

    def test_missing_dependency(self):
        from . import identity
        with patch.dict("os.environ", {"PATH": ""}):
            with self.assertRaisesRegex(RuntimeError, "Partial.*delivery fixture"):
                identity.exercise()

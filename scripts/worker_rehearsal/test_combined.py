"""Exercise the reviewed-tree boundary with four disposable heads from local fixtures."""
import unittest

from scripts.worker_rehearsal import combined, lab

# This fixture appends inert synthetic guidance to CLI previews only.
INSERT = '''
        if sys.argv[2:3] == ["prompt"]:
            sys.path.insert(0, str(ROOT))
            from docs.engineering.research import brief_sources, brief_skills, brief_checks
            original = annual.worker
            def worker(row):
                body = original(row)
                if row["phase"] <= 10:
                    for fn in (brief_sources.advise, brief_skills.advise, brief_checks.advise):
                        body += "\\n" + fn(row)["steps"][0] + "\\n"
                return body
            annual.worker = worker
'''

PROVIDER = '''
def advise(row):
    return dict(schema=1, id=row["id"], case=row["requirement"], phase=row["phase"],
                kind=KIND, status="gap", steps=["Synthetic step for " + KIND + " " + row["id"]],
                evidence=[], limits=["Synthetic guidance, no authority"])
'''


def synthetic_heads(root, base):
    git = lab.git
    plan = git(root, "show", base + ":scripts/plan.py")
    line = "        return annual.cli(sys.argv[2:])"
    if plan.count(line) != 1:
        raise ValueError("Recheck synthetic CLI insertion point")
    sources = {"scripts/plan.py": plan.replace(line, INSERT + line) + "\n"}
    for name in combined.MODULES:
        sources[f"docs/engineering/research/{name}.py"] = PROVIDER.replace("KIND", repr(name[6:]))
    heads = []
    for path, source in sources.items():
        git(root, "read-tree", base)
        blob = git(root, "hash-object", "-w", "--stdin", data=source.encode())
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
        heads.append(lab.commit(root, path, [base]))
    return heads


class Combined(unittest.TestCase):
    def test_reviewed_synthetic_combination(self):
        base = lab.git(lab.ROOT, "rev-parse", "origin/main")
        with combined.isolated() as root:
            heads = synthetic_heads(root, base)
            with self.assertRaisesRegex(ValueError, "four distinct"):
                combined.inspect(root, base, heads[:-1])
            with self.assertRaisesRegex(ValueError, "Missing implementation"):
                combined.inspect(root, base, heads[::-1])
            result = combined.combine(base, heads, source=root)
            self.assertEqual(result["evidence"], "inspection only")
            self.assertEqual(len(result["trees"]), 4)
            with self.assertRaisesRegex(ValueError, "Tree changed"):
                combined.combine(base, heads, base, source=root)
            actual = combined.combine(base, heads, result["tree"], source=root)
            self.assertEqual(actual["core"], 10400)
            self.assertEqual(actual["prompts"]["hits"]["skills_linked"], 36)
            self.assertEqual(actual["tree"], result["tree"])
            self.assertEqual(actual["outcomes"]["checks/gap"], 10400)
            self.assertFalse(lab.git(root, "for-each-ref"))

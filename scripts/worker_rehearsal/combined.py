"""Inspect exact objects first. Materialize only an explicitly reviewed tree."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import returns
from .lab import ROOT, git

require = returns.require
ROLES = ("brief-integration", "source-evidence", "skill-routing", "reference-checks")
MODULES = ("brief_sources", "brief_skills", "brief_checks")
SPARSE = (".agents", ".claude", ".github", "agent_plans", "docs", "scripts", "tests",
          "src", "cad_kernel", "training", "data/knowledge", "cad_service", "ai_service", "new ui/src", "webui/src", "config", "security")


def exact(root, sha):
    require(returns.SHA.fullmatch(sha) and git(root, "cat-file", "-t", sha) == "commit",
            "Supply a locally available full commit ID")
    return sha


@contextmanager
def isolated(source=ROOT):
    require(git(source, "rev-parse", "--is-shallow-repository") == "false", "Need full ancestry")
    with TemporaryDirectory() as scratch:
        root = Path(scratch)
        git(root, "init", "-q")
        objects = git(source, "rev-parse", "--path-format=absolute", "--git-path", "objects")
        (root / ".git/objects/info/alternates").write_text(objects + "\n", encoding="utf-8")
        yield root


def checkout(root, commit):
    # No fetch, shared index, inherited hooks, real ownership backend or PR shell commands.
    exact(root, commit)
    git(root, "update-ref", "--no-deref", "HEAD", commit)
    git(root, "update-ref", "refs/remotes/origin/main", commit)
    git(root, "sparse-checkout", "set", "--cone", *SPARSE)
    git(root, "read-tree", "-mu", commit)
    require(not git(root, "status", "--porcelain"), "Dirty rehearsal checkout")


def join(root, tip, head):
    tree = git(root, "merge-tree", "--write-tree", tip, head)
    require(returns.SHA.fullmatch(tree), "Conflict in proposed tree")
    return git(root, "commit-tree", tree, "-p", tip, "-p", head, "-m", "Synthetic compatibility only")


def inspect(root, base, heads):
    exact(root, base)
    require(len(heads) == 4 and len({base, *heads}) == 5, "Need four distinct companion heads")
    tip = base
    result = dict(base=base, heads={}, trees={})
    for i, (role, head) in enumerate(zip(ROLES, heads, strict=True)):
        exact(root, head)
        require(git(root, "merge-base", base, head) == base, f"Reconcile {role} with reviewed base")
        paths = git(root, "diff", "--no-renames", "--name-only", base, head).splitlines()
        marker = ("scripts/plan.py", "scripts/annual.py", "scripts/brief") if not i else (
            f"docs/engineering/research/{MODULES[i-1]}.py", f"docs/engineering/research/{MODULES[i-1]}/__init__.py")
        require(any(name in marker or (not i and name.startswith("scripts/brief")) for name in paths), "Missing implementation for ops-" + role)
        for name in paths:
            require(name.startswith(("docs/reports/ops-" + role + "/", "docs/engineering/research/",
                                     "scripts/", ".agents/skills/")) and
                    not name.startswith(("scripts/worker_rehearsal/", "scripts/security/")),
                    "Inspect unexpected companion scope: " + name)
            require(git(root, "ls-tree", head, "--", name).startswith(("100644 blob ", "100755 blob ")),
                    "Refuse deletion, link or nonfile: " + name)
        tip = join(root, tip, head)
        result["heads"][role] = dict(head=head, paths=paths)
        result["trees"][role] = git(root, "rev-parse", tip + "^{tree}")
    result.update(tree=git(root, "rev-parse", tip + "^{tree}"), synthetic_commit=tip)
    return result


def combine(base, heads, reviewed_tree=None, outcomes=None, *, source=ROOT):
    import json
    import sys
    from . import guidance
    from .lab import command
    from scripts import annual

    with isolated(source) as root:
        result = inspect(root, base, heads)
        tip = result["synthetic_commit"]
        if outcomes:
            exact(root, outcomes)
            try:
                joined = join(root, tip, outcomes)
                result["outcomes_compatibility"] = dict(head=outcomes, tree=git(root, "rev-parse", joined + "^{tree}"))
            except ValueError:
                result["outcomes_compatibility"] = dict(head=outcomes, hold="Conflict or unavailable objects")
        if reviewed_tree is None:
            result["evidence"] = "inspection only"
            return result
        require(result["tree"] == reviewed_tree, "Tree changed since inspection")
        require(git(ROOT, "rev-parse", "origin/main") == base, "Recheck current main")
        require(not git(ROOT, "diff", "--name-only", base, "--", "agent_plans",
                        "scripts", "docs/engineering", ":(exclude)scripts/worker_rehearsal"),
                "Run from trusted rehearsal checkout for this base")
        checkout(root, tip)
        reference = guidance.contract(list(annual.generate()))
        # Static driver, reviewed modules only. No plug-in paths or commands from evidence.
        driver = """
from pathlib import Path
import json, sys
sys.path[:0] = [str(Path.cwd()), sys.argv[1]]
from scripts.worker_rehearsal.guidance import reviewed
print(json.dumps(reviewed(Path.cwd(), sys.argv[2])))
"""
        raw = command(root, sys.executable, "-IB", "-c", driver, str(ROOT), reference, timeout=600)
        result.update(json.loads(raw))
        if result.get("outcomes_compatibility", {}).get("hold"):
            result["evidence"] = "partial: check #257 separately"
        require(not git(root, "status", "--porcelain"), "Provider changed checkout")
        return result


def skills_only(base, skills, outcomes):
    """Partial compatibility probe of two inspected control changes, never five-way proof."""
    import json
    import sys
    from .lab import command, planner

    require(git(ROOT, "rev-parse", "origin/main") == base, "Recheck main")
    driver = """
from pathlib import Path
import json, sys
sys.path[:0] = [str(Path.cwd()), sys.argv[1]]
from scripts import annual
from scripts.worker_rehearsal.guidance import all_rows, advice
from docs.engineering.research import brief_skills
assert Path(brief_skills.__file__).resolve().is_relative_to(Path.cwd())
groups = list(annual.generate())
r = groups[0][0]
for change in (dict(id='stale'), dict(phase=r['phase']+1), dict(track='incorrect')):
    if brief_skills.advise(r | change)['status'] != 'hold':
        raise ValueError('Skill provider missed altered row')
print(json.dumps(all_rows(groups, {'skills': brief_skills.advise})))
"""
    results = []
    for include_outcomes in (False, True):
        with isolated() as root:
            tip = join(root, exact(root, base), exact(root, skills))
            for head, allowed in (
                (skills, ("docs/engineering/research/brief_skills/", "docs/reports/ops-skill-routing/",
                          ".agents/skills/forge-")),
                (exact(root, outcomes), ("scripts/annual.py", "scripts/annual_outcomes.py",
                                         "scripts/annual_pilot.py", "scripts/test_annual.py",
                                         "docs/reports/ops-annual-outcomes/", "docs/engineering/annual/SHOWCASES.md",
                                         "agent_plans/annual/guide.md")),
            ):
                paths = git(root, "diff", "--name-only", "--no-renames", base+"..."+head).splitlines()
                require(paths and all(p.startswith(allowed) for p in paths), "Review compatibility scope")
            if include_outcomes:
                tip = join(root, tip, outcomes)
            checkout(root, tip)
            result = json.loads(command(root, sys.executable, "-IB", "-c", driver, str(ROOT)))
            result.update(tree=git(root, "rev-parse", "HEAD^{tree}"),
                          outcomes_head=outcomes if include_outcomes else None,
                          prompt_bytes=len(planner(root, "--annual", "prompt", "68.004").encode()))
            results.append(result)
            require(not git(root, "status", "--porcelain"), "Dirty compatibility checkout")
    return dict(evidence="partial, skills only", skills_head=skills, base=base, observations=results)

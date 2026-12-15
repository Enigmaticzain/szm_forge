# 1.004 · Navigation review

Keep main as control. A filename match is insufficient: #50 README:62 links an index with the right name but README:18,28 still assigns December batches. Neither historical tree is a safe navigation overlay.

## Routes and proposed integration edits

- Main: README → AGENTS → agent_plans/README.md; docs index, quick start and repository map link directly. record.json is evidence, not dispatch. Adapters below route via AGENTS so following local copies on #48 or #50 inherits the wrong rules. The resource-sharing skill's TASK-ID is a handoff placeholder, not authorization. Replace ambiguous roadmap wording even on main.
- #50: CONTRIBUTING, AGENT_WORKFLOW, architecture index/overview, current status, development guides, templates and root instructions promote December 7 scope, EXECUTION, gates and December 6 support files. Keep technical content; map contracts, validation, registry and budget to docs/engineering. Replace batch ownership language throughout, including handoff output and test fixtures. Do not import numbered Plan_01–43 or either roadmap. Keep main plan.py and test_plan.py. forge_dev.py:55–57 requires retired docs; :317–376 parses Plan files or **executes a local dispatcher if present**. Thus combining #50 CLI with #48 silently changes authority. Remove tasks registration/handler and fallback, retain unrelated checks. Never run scripts/archive/generate_plans.py (#48 root generate_plans.py): archive placement does not disable writes.
- #48: README:13–18 and AGENTS:5–22 mix 001–150 dispatch and December batches. Do not copy 75-day-plan (including build_kit.py, dispatch.py and test_dispatch.py). Preserve check_sketch.py separately with its dependencies and license after review: smoke_packaged_web.sh:318–319 needs both ports, and main DEFECTS:73 still names the missing script. Until relocated, label that probe product-only. Keep historical reports, Plan04 physics tests, solver inventory, assignment manifests and evidence at their original revisions; never substitute these for dispatch.

### Proposed hunks only (repeat filters under both push and pull_request)

```diff
--- a/.agent-skills.md
+++ b/.agent-skills.md
@@
-Follow the canonical root `AGENTS.md` and the roadmap execution protocol before changing code.
+Follow `AGENTS.md` and [the single plan](agent_plans/README.md) on fetched main only.
--- a/.github/workflows/developer-tooling.yml
+++ b/.github/workflows/developer-tooling.yml
@@
-      - 'agent_plans/roadmap_2026-12-07/**'
+      - 'agent_plans/**'
+      - '**/*.md'
+      - '**/*.mdc'
+      - '.*rules'
+      - '.github/**'
+      - '**/*.py'
@@
+      - run: python3 -B scripts/check_navigation.py HEAD
--- a/scripts/agent_handoff.py
+++ b/scripts/agent_handoff.py
@@
-- Roadmap plan and stable batch ID: [fill in]
+- Job N.XXX from agent_plans/README.md on main: [fill in]
--- a/CONTRIBUTING.md
+++ b/CONTRIBUTING.md
@@
-Use the December roadmap and batch IDs.
+Use [only the current plan](agent_plans/README.md) on clean fetched main.
+Run `python3 -B scripts/plan.py --prompt N.XXX`; stop on refusal.
```

Illustrative replacements, not an apply-ready patch. Main developer-tooling currently has neither plan filter; add rather than replace there. Use the same instruction with depth-adjusted links for nested guides and absolute main links for issue/PR forms. Require independent review of changes to the guard itself.

## Reproducible guard (save as /tmp/checknav)

```python
import subprocess as s, re, posixpath as p, sys
r=sys.argv[1]
def git(*args):return s.check_output(['git',*args],text=True)
files=set(git('ls-tree','-r','--name-only',r).splitlines())
required='README.md AGENTS.md docs/README.md docs/development/QUICKSTART.md docs/development/REPOSITORY_MAP.md'.split()
index='agent_plans/README.md'
bad=[]
for f in required:
    links=re.findall(r'\]\(([^)#]+)',git('show',r+':'+f)) if f in files else []
    if index not in files or not any(p.normpath(p.join(p.dirname(f),l))==index for l in links):bad.append(f)
for f in sorted(files):
    if f.startswith('agent_plans/') and f not in (index,'agent_plans/record.json') and not re.fullmatch(r'agent_plans/sets/(\d+)/\1\.\d{3}\.md',f):bad.append(f)
    if p.basename(f)=='generate_plans.py':bad.append(f)
print(r,len(bad),bad[:6]);sys.exit(bool(bad))
```

This checks required routes and tracked plan layout. Also inspect the following line inventory for mixed destinations, indirect adapters and runnable commands; a direct index link alone cannot pass review. For each adapter require AGENTS on main or an explicit main index link. Reject retired dispatch even beside a valid link. Historical mentions are not automatic failures.

## Line inventory by revision (line numbers grouped by file)

### HEAD
```
.agent-skills.md: 3 17
.continue/rules/szm-forge.md: 5
.cursorrules: 4
.github/code-review-graph.instruction.md: 11
.github/copilot-instructions.md: 3
.kiro/steering/code-review-graph.md: 4
.windsurfrules: 4
AGENTS.md: 5
README.md: 11 15 16 19 53 55 59
docs/README.md: 3
docs/architecture/gearbox-demonstrator.md: 40
docs/architecture/project-file.md: 21
docs/development/AGENT_PORTABILITY.md: 3
docs/development/QUICKSTART.md: 8 11
docs/development/REPOSITORY_HYGIENE.md: 35
docs/development/REPOSITORY_MAP.md: 3 26
docs/development/VALIDATION_AND_HANDOFF.md: 5
scripts/plan.py: 13 141 142 169 170 187 232 269 282 298 302 310 311 312
```
### e9a6a575
```
.agent-skills.md: 3 17
.continue/rules/szm-forge.md: 5
.cursor/rules/szm-forge.mdc: 6
.cursorrules: 4
.github/ISSUE_TEMPLATE/feature_request.yml: 8 10 12
.github/ISSUE_TEMPLATE/task_assignment.yml: 2 12
.github/PULL_REQUEST_TEMPLATE.md: 3
.github/code-review-graph.instruction.md: 11
.github/copilot-instructions.md: 3
.github/workflows/developer-tooling.yml: 10 16 37 43
.kiro/steering/code-review-graph.md: 4
.kiro/steering/szm-forge.md: 7
.qoder/rules/szm-forge.md: 3
.roo/rules/szm-forge.md: 3
.windsurfrules: 4
AGENTS.md: 5 8 17 18
CLAUDE.md: 3
CONTRIBUTING.md: 7 8 9 13 15
GEMINI.md: 3
README.md: 15 18 21 26 28 62 72
docs/README.md: 12 17 31 37
docs/architecture/README.md: 10
docs/architecture/SYSTEM_OVERVIEW.md: 21
docs/architecture/plan-01-project-file-slice.md: 21
docs/architecture/plan-10-gearbox-demonstrator.md: 40
docs/development/AGENT_PORTABILITY.md: 3
docs/development/AGENT_WORKFLOW.md: 3 7 13 17 32
docs/development/QUICKSTART.md: 8 11 36 37 40
docs/development/REPOSITORY_HYGIENE.md: 35
docs/development/REPOSITORY_MAP.md: 5 37 41 46
docs/development/VALIDATION_AND_HANDOFF.md: 5
docs/reports/CURRENT_STATUS.md: 7 8 25 31 48 49
scripts/agent_handoff.py: 33
scripts/archive/generate_plans.py: 60 63 82
scripts/forge_dev.py: 41 55 56 57 289 290 315 316 317 338 342 351 356 357 359 362 366 369 371 375 376 787 789 790
scripts/test_forge_dev.py: 171 177 183 187 212
```
### 86967f4b
```
.agent-skills.md: 3 17
.continue/rules/szm-forge.md: 5
.cursorrules: 4
.github/code-review-graph.instruction.md: 11
.github/copilot-instructions.md: 3
.kiro/steering/code-review-graph.md: 4
.windsurfrules: 4
AGENTS.md: 5 9 12 21 22
README.md: 13 14 15 18 52 54 58
docs/README.md: 3
docs/architecture/plan-01-project-file-slice.md: 21
docs/architecture/plan-10-gearbox-demonstrator.md: 40
docs/development/AGENT_PORTABILITY.md: 3
docs/development/QUICKSTART.md: 8 11 117
docs/development/REPOSITORY_HYGIENE.md: 35
docs/development/REPOSITORY_MAP.md: 3 26
docs/development/VALIDATION_AND_HANDOFF.md: 5
generate_plans.py: 60 63 82
scripts/smoke_packaged_web.sh: 318 319
```

## Mixed-route and adapter regression check

Append this block **before** the `print(r,...)` line of the guard for the extended run. Count one extra violation per source with a retired route or broken adapter chain. Review any new adapter when adding it to this list. Explicit historical evidence directories are outside this live surface.

```python
adapters=set('''.agent-skills.md .continue/rules/szm-forge.md .cursor/rules/szm-forge.mdc
.cursorrules .github/code-review-graph.instruction.md .github/copilot-instructions.md
.kiro/steering/code-review-graph.md .kiro/steering/szm-forge.md .qoder/rules/szm-forge.md
.roo/rules/szm-forge.md .windsurfrules CLAUDE.md GEMINI.md'''.split())
extra=set('''CONTRIBUTING.md docs/architecture/README.md docs/architecture/SYSTEM_OVERVIEW.md
docs/reports/CURRENT_STATUS.md scripts/forge_dev.py scripts/agent_handoff.py
scripts/smoke_packaged_web.sh .github/PULL_REQUEST_TEMPLATE.md'''.split())
retired=re.compile(r'roadmap_2026|75-day-plan|roadmap batch|roadmap plan|forge_dev\.py tasks|dispatch\.py|generate_plans\.py|agent_plans/Plan_',re.I)
for f in sorted(files):
    if f not in adapters | extra | set(required) | {index} and not f.startswith((
        'docs/development/', '.github/ISSUE_TEMPLATE/', '.github/workflows/')):
        continue
    text=git('show',r+':'+f)
    if retired.search(text) or (f in adapters and index not in text and
            ('AGENTS.md' not in text or 'AGENTS.md' in bad)):
        print('review route:', f)
        bad.append(f)
```

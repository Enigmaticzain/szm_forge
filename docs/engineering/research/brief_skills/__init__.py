"""Offline skill advice for a trusted scripts.annual.generate() core row.

Run in the control checkout. No product imports, discovery, commands or writes.
"""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re

from scripts import annual, annual_semantics as semantics

ROOT = Path(__file__).resolve().parents[4]
HERE = "docs/engineering/research/brief_skills"
BASE_SKILL = ".agents/skills/szm-feature-reconstruction/SKILL.md"

# Narrow supplemental exercises. Never use a weekly capability or its first
# SKL hit as evidence of applicability (e.g. solver units for W44-01).
LESSONS = {
    "W02-02": ("thread-inspection", 3, "Contrast one turn of lead with crest spacing. Hold pitch fixed and change starts. Check signed travel and angular offset separately."),
    "W10-01": ("spur-gears", 4, "After pitch sizing, check both installed axes and sweep a tooth pitch for overlap. A scalar center distance cannot establish clearance."),
    "W05-18": ("constraint-rank", 2, "Fix one endpoint. Count free coordinates before and after the length constraint, then repeat it."),
    "W05-19": ("constraint-rank", 3, "Separate a duplicate length from two incompatible lengths by checking residuals as well as rank."),
    "W11-12": ("constraint-rank", 2, "Transfer the rank test to the axial stop. Preserve shaft rotation and compare a duplicate with a displaced stop."),
    "W09-07": ("component-evidence", 1, "Reject the wrong envelope before using a load rating. Hold life until the duty is known."),
    "W03-10": ("material-controls", 2, "Check orthogonality and handedness before transforming directional properties."),
    "W36-01": ("rigid-frame-chain", 3, "Apply only the proper rotation to acceleration, with no translation. Keep sensor identity and reject a reflection."),
}

# Validate even a well-formed but substituted row. Store only digests, never a
# second plan. Stop on changed inputs until a fresh process can also reload
# the planner’s own module-level caches.
_PLANS = annual.REPORT / "research"
_INPUTS = (
    *(annual.BASE / name for name in ("first.txt", "middle.txt", "last.txt", "stages.txt",
                                     "interactions.txt", "routes.txt")),
    *(_PLANS / name for name in ("coverage.csv", "research-links.json", "current.csv",
                                 "current-links.json", "candidates.json", "verified.json")),
    annual.REPORT / "DIRECTIVE.md", semantics.REPORT / "cases.csv",
    ROOT / "docs/engineering/DEFECTS.md", ROOT / "docs/engineering/annual/TRACE.md",
    ROOT / "docs/engineering/annual/DEFECTS.md", annual.tools.MAP,
)


def _stamp(path):
    info = path.stat()
    return path, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _digest(row):
    return sha256(json.dumps(row, sort_keys=True, allow_nan=False).encode()).digest()


def core():
    """Only the existing planner can supply cases, phases and specialists."""
    for group in annual.generate():
        for row in group[:-1]:
            if 1 <= row["phase"] <= 10:
                yield row


@lru_cache(maxsize=1)
def _index():
    stamps = tuple(map(_stamp, _INPUTS))
    return stamps, {r["id"]: _digest(r) for r in core()}


def _skill(track):
    return f".agents/skills/forge-{track}/SKILL.md"


def _check_steps(path, *steps):
    body = (ROOT / path).read_text(encoding="utf-8")
    if not body.startswith(f"---\nname: {Path(path).parent.name}\n"):
        raise ValueError(f"Wrong specialist in {path}")
    numbers = re.findall(r"^(\d+)\. \S", body, re.M)
    for step in steps:
        if numbers.count(str(step)) != 1:
            raise ValueError(f"Missing or ambiguous step {step} in {path}")


def _route(row):
    phase, track, case = row["phase"], row["track"], row["requirement"]
    decision = semantics.decision(row)
    reviewer, observable, _ = semantics.PROCEDURES[decision["procedure"]]
    own, review = _skill(track), _skill(reviewer)
    side = row["side"] if phase >= 3 else 0
    action = semantics.DELIVERABLES[phase][side]
    step = {1: 2, 2: 3, 3: 2, 4: 2, 5: 2, 6: 3, 7: 3, 8: 3, 9: 3, 10: 4}[phase]
    _check_steps(BASE_SKILL, 1, 2, 3)
    _check_steps(own, step)
    _check_steps(review, 3, 4)
    anchor, adapter = row["anchor"], row["adapter"]
    evidence = [own, review, BASE_SKILL, anchor.split(":")[0], adapter.split(":")[0],
                f"agent_plans/annual/library/{row['set']}.md"]
    boundary = ("Independent reviewer outside the author group. Report only, no code edits."
                if phase == 10 else "Only if issued. Writes confined to")
    steps = [
        f"{row['environment']} · {row['role']}. {boundary} {', '.join(row['scope'])}",
        f"Read inputs {', '.join(row['inputs'])} without edits. Trace {anchor} alongside {adapter} using szm-feature-reconstruction steps 1–3.",
        f"forge-{track} step {step}. {action} {observable} for {row['title']}.",
        f"Fixture · {row['method']}",
    ]
    if phase == 2:
        steps.append("Derive the prediction without production calls. Corrupt one plausible output in a copy and require detection.")
    if phase == 10:
        steps.append("Seal predictions before comparing the frozen candidate. Attach a reproducer for the originating worker, never patch the product.")
    if phase >= 3:
        steps.append(f"Read-only peer {row['inputs'][-1]} · {row['trial_case']}")
    if not row["track_action"]:
        # Six named overrides, including confirmation replay. The paired
        # example precedes the override in the issued text.
        text = row["action"]
        override = (text.partition(" Make the independent check")[0] if phase == 2
                    else text.partition(row["trial_case"])[2].strip())
        if not override:
            raise ValueError("Review custom stage instructions")
        steps.append(override)
    if case in LESSONS:
        lesson, number, exercise = LESSONS[case]
        path = f"docs/engineering/research/skills/{lesson}/SKILL.md"
        _check_steps(path, number)
        evidence.append(path)
        steps.append(f"{lesson} step {number}. {exercise}")
    if case == "W10-01":
        evidence.append("cad_service/standard_parts.py")
        steps.append("Trace build_gear_pair in cad_service/standard_parts.py with a fixed line of centers.")
    if case == "W27-01":
        steps.append("Filter document, rights and revision before ranking offline. Abstain on conflicting anchors even if the value matches.")
    if case == "W44-01":
        steps.append("Compare geometry allocation count to unique picks. Edit one occurrence and check that only its geometry leaves the shared batch.")
    steps.extend([
        f"Observe · {row['target']}",
        f"Adverse input or behavior to detect · {row['negative']}. Stop on discrepancy and preserve the last valid state.",
        f"Independent forge-{reviewer} steps 3–4. {row['witness']}",
        "In return.json checks record input SHA, command, units, expected, observed, error and rejection. Return failures to the same ID.",
    ])
    evidence.append(f"{HERE}/replay.py")
    for path in evidence:
        if not (ROOT / path).is_file():
            raise ValueError(f"Missing reference {path}")
    limits = [
        "Guidance only. Follow the full issued brief. Never substitute cloud results for required laptop, installed or device evidence.",
        semantics.SAFETY[track],
        "Unknown rights block reuse. Use an owned local fixture. Missing tools leave the affected check open.",
    ]
    status = "available"
    if row["selection"]["status"] != "partial":
        limits.append("No qualified crosswalk reference. Require an independently reproduced control before claiming accuracy.")
    if row["selection"]["status"] == "held":
        status = "partial"
        limits.append("The selected comparison is held. Keep it out of the trial and record the missing evidence.")
    if decision["quarantine"]:
        status = "partial"
        limits.append("Withdrawn comparison. " + decision["quarantine"] + " Use an independent fixture.")
    return status, steps, list(dict.fromkeys(evidence)), limits


def advise(row):
    """Return JSON data only. A mismatch cannot supply paths or instructions."""
    identity = dict(schema=1, id=row.get("id"), case=row.get("requirement"),
                    phase=row.get("phase"), kind="skills")
    try:
        stamps, index = _index()
        if stamps != tuple(map(_stamp, _INPUTS)):
            raise ValueError("Planner inputs changed. Restart in clean CONTROL")
        if index.get(row["id"]) != _digest(row):
            raise ValueError("Not an unchanged core planner row")
        status, steps, evidence, limits = _route(row)
        if (max(map(len, (steps, evidence, limits))) > 12
                or any(len(s.encode("utf-8")) > 256 for s in steps + evidence + limits)):
            raise ValueError("Recheck instruction size")
    except (KeyError, TypeError, ValueError, OSError, RuntimeError) as exc:
        reason = str(exc) if isinstance(exc, ValueError) and not isinstance(exc, UnicodeError) else type(exc).__name__
        reason = reason.encode("utf-8", "replace")[:200].decode("utf-8", "ignore")
        status, evidence, limits = "hold", [], [f"Cannot verify route. {reason}"]
        steps = ["Stop. Restore the trusted control files and regenerate the row in memory with scripts.annual.generate()."]
    return dict(**identity, status=status, steps=steps, evidence=evidence, limits=limits)

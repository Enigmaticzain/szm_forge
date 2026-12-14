"""Build the offline SZM Forge handbook from the same Markdown briefs used on GitHub."""

import re
from datetime import date
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from dispatch import disposition, read_plan
from parallel import brief, review_jobs

ROOT = Path(__file__).resolve().parent
PATCH = "baselines/SZM-Forge-reviewed-CAD.mbox"
REVIEW_FILES = (
    "ASSIGNMENT_BOARD.md", "INTEGRATION_REVIEW.md", "PARALLEL.md", "WORK_SETS.md",
    "DISPATCH_TEXT.md", "SESSION_REPORT_2026-12-14.md", "GLOSSARY.md", "parallel.py", "check_f15.py",
)
GUIDES = ("README", "MISTAKES", "SOURCES")
WAVES = ("Bolted plate", "Gearbox", "Solvers and fan", "Engineering AI", "Advanced engineering and release")
REPO = "https://github.com/Enigmaticzain/szm_forge/blob/main/agent_plans/"
TOKEN = re.compile(r"\[([^\]]+)\]\(([^)]+)\)|`([^`]+)`|\*\*([^*]+)\*\*|(https?://[^\s]+)")


def inline(text):
    """Render the limited inline Markdown used in the kit, escaping all source text."""
    def replace(match):
        caption, link, code, bold, url = match.groups()
        if code:
            return f"<code>{code}</code>"
        if bold:
            return f"<strong>{bold}</strong>"
        href = link or url
        if href == "assignments/":
            return f'<a href="#assignments">{caption}</a>'
        if href in REVIEW_FILES or href.startswith(("https://", "http://", "assignments/", "baselines/", "#p-")) or href in {
            "MISTAKES.md", "SOURCES.md", "schedule.csv", "REPAIR.md", "REVIEW.md", "release.json", "check_sketch.py"
        }:
            return f'<a href="{href}">{caption or url}</a>'
        return caption or url

    return TOKEN.sub(replace, escape(text))


def render(markdown):
    blocks = []
    for block in re.split(r"\n\s*\n", markdown.strip()):
        lines = block.splitlines()
        if block.startswith("#"):
            blocks.append(f"<h3>{inline(block.lstrip('# '))}</h3>")
        elif block.startswith("|"):
            rows = []
            for index, line in enumerate(lines):
                if index == 1:  # Markdown column separator
                    continue
                tag = "th" if index == 0 else "td"
                cells = [inline(cell.strip()) for cell in line.strip("|").split("|")]
                rows.append("<tr>" + "".join(f"<{tag}>{cell}</{tag}>" for cell in cells) + "</tr>")
            blocks.append('<div class="scrolltable"><table>' + "".join(rows) + "</table></div>")
        elif all(re.match(r"^(?:- |\d+\. )", line) for line in lines):
            tag = "ul" if block.startswith("-") else "ol"
            items = [inline(line.split(" ", 1)[1]) for line in lines]
            blocks.append(f"<{tag}>" + "".join(f"<li>{item}</li>" for item in items) + f"</{tag}>")
        else:
            blocks.append(f"<p>{inline(block)}</p>")
    return "\n".join(blocks)


def card(row, markdown, state, pending):
    number = row["Assignment"]
    title = escape(row["Title"])
    owner = escape(row["Implementation owner"])
    filename = escape(row["File"])
    note = f"Missing approvals: {', '.join(pending)}" if pending else "No outstanding numbered inputs"
    label = "Copy assignment" if state == "Ready" else "Copy for reference"
    body = markdown.split("\n\n", 2)[-1]
    body = re.sub(r"(?m)^- (\d{3}) · ", r"- [\1](#p-\1) · ", body)
    return f"""
    <details class="card" id="p-{number}" data-state="{escape(state)}" data-wave="{int(row['Wave'])}" data-day="{int(row['Day'])}">
      <summary>
        <span class="number">{number}</span>
        <span class="ctitle">{title} <span class="state">{escape(state)}</span></span>
        <span class="who">{owner}</span>
      </summary>
      <div class="inside">
        <p><b>{escape(note)}</b></p>
        {render(body)}
        <div class="actions">
          <button class="copy" data-id="{number}">{label}</button>
          <a href="{filename}">Markdown file in kit</a>
        </div>
        <textarea hidden id="md-{number}">{escape(markdown)}</textarea>
      </div>
    </details>"""


def review_panel(archive, cards, release):
    """Allow offline reading after a plan change, but withhold stale job prompts."""
    try:
        jobs, rules = review_jobs(cards, release)
    except (OSError, ValueError) as error:
        return f'<p>Review prompts withheld. {escape(str(error))}</p>'
    blocks = []
    for key, item in jobs.items():
        parent, pr, path, task = item
        prompt = brief(key, item, cards, release, rules)
        archive.writestr(f"review-jobs/{key}.txt", prompt + "\n")
        blocks.append(
            f'<section class="review-job"><div class="actions">'
            f'<button type="button" class="copy" data-id="{key}">Copy {key}</button>'
            f'<strong>{parent} · {pr}</strong><a href="review-jobs/{key}.txt">{escape(path)} brief</a>'
            f'</div><p>{escape(task)}</p><textarea hidden id="md-{key}">{escape(prompt)}</textarea></section>'
        )
    return "".join(blocks)


def build(archive):
    cards_by_id, release = read_plan()
    rows = list(cards_by_id.values())
    states = {n: disposition(row, cards_by_id, release) for n, row in cards_by_id.items()}
    for evidence in sorted((ROOT / "evidence").glob("*.md")):
        archive.write(evidence, evidence.relative_to(ROOT))
    for extra in REVIEW_FILES + ("dispatch.py", "release.json", "REPAIR.md", "REVIEW.md", "check_sketch.py"):
        archive.write(ROOT / extra, extra)
    if release["approved_base"]:
        decision = "Owner-approved revision " + release["approved_base"]
        action = "Verify current status and prerequisite ancestry in the checkout before assigning."
    else:
        decision = "New implementation on hold"
        action = release["reason"]
    counts = {state: sum(mode == state for mode, _ in states.values())
              for state in ("Ready", "In review", "Blocked", "Waiting", "Assigned", "Accepted", "Hold")}
    options_by_state = "".join(f'<option value="{k}">{k} ({v})</option>' for k, v in counts.items() if v)
    overview = " · ".join(f"{v} {k.lower()}" for k, v in counts.items() if v or k == "Ready")
    archive.write(ROOT / "schedule.csv", "schedule.csv")
    archive.write(ROOT / PATCH, PATCH)
    days, options, briefs = [], [], []
    for day in range(1, 76):
        pair = rows[day * 2 - 2:day * 2]
        stamp = date.fromisoformat(pair[0]["Date"])
        options.append(f'<option value="{day}">Day {day:02d} · {stamp:%d %b}</option>')
        cards = []
        for row in pair:
            number = f"{len(briefs) + 1:03d}"
            name = row["File"]
            if row["Assignment"] != number or row["Day"] != str(day) or row["Date"] != stamp.isoformat():
                raise ValueError(f"Unexpected schedule entry for {number}")
            if Path(name).parent != Path("assignments") or not name.startswith(f"assignments/{number}-"):
                raise ValueError(f"Invalid assignment filename for {number}")
            text = (ROOT / name).read_text(encoding="utf-8")
            state, pending = states[number]
            stamp_text = f"**Dispatch snapshot**  {state}. "
            if pending:
                stamp_text += "Missing approvals " + ", ".join(pending) + ". "
            stamp_text += decision + ". Verify the live schedule before assigning."
            title, rest = text.split("\n\n", 1)
            text = title + "\n\n" + stamp_text + "\n\n" + rest
            archive.writestr(name, text)
            standalone = text.replace("](../", "](")
            briefs.append(standalone)
            cards.append(card(row, standalone, state, pending))
        heading = f"<h2><span>Day {day}</span><time>{stamp:%A, %d %B %Y}</time></h2>"
        days.append(f'<section class="day">{heading}{"".join(cards)}</section>')

    values = {
        "REVIEW_JOBS": review_panel(archive, cards_by_id, release),
        "HIDE_RECOVERY": "hidden" if release["approved_base"] else "",
        "DECISION": escape(decision), "ACTION": escape(action), "OVERVIEW": escape(overview),
        "STATE_OPTIONS": options_by_state,
        "DATE_RANGE": rows[0]["Date"] + " – " + rows[-1]["Date"],
        "DAY_OPTIONS": "".join(options),
        "WAVE_OPTIONS": "".join(f'<option value="{i}">{i} · {name}</option>' for i, name in enumerate(WAVES, 1)),
        "DAYS": "\n".join(days),
    }
    for task in ("REPAIR", "REVIEW"):
        text = (ROOT / (task + ".md")).read_text(encoding="utf-8")
        values[task] = render(text.split("\n\n", 1)[1])
        values[task + "_COPY"] = escape(text)
    for guide in GUIDES:
        name = guide + ".md"
        text = (ROOT / name).read_text(encoding="utf-8").replace("](../roadmap_", "](" + REPO + "roadmap_")
        archive.writestr(name, text)
        values[guide] = render(text)

    template = (ROOT / "index.template.html").read_text(encoding="utf-8")
    archive.writestr("index.html", re.sub(r"@@([A-Z_]+)@@", lambda m: values[m[1]], template))
    archive.writestr("all-assignments.md", "\n\n---\n\n".join(briefs))


if __name__ == "__main__":
    target = Path.cwd() / "SZM-Forge-75-day-agent-kit.zip"
    with TemporaryDirectory(dir=target.parent) as temp:
        candidate = Path(temp) / target.name
        with ZipFile(candidate, "w", compression=ZIP_DEFLATED) as output:
            build(output)
        candidate.replace(target)
    print(target)

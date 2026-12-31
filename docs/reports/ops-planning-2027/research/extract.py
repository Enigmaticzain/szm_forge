"""Extract PR120 discovery evidence. Never edit generated records directly."""
import json
import re
import subprocess
from pathlib import Path

ref = "1b3172c70232afc8b42d8c09eb96dd4f125a2ad9:docs/engineering/research/REGISTER.md"
rows = {}
for i, line in enumerate(subprocess.check_output(["git", "show", ref], text=True).splitlines(), 1):
    if line.startswith("## "):
        area = line[3:]
    if not line.startswith("| ["):
        continue
    source, stamp, terms, trial, use = map(str.strip, line.strip("|").split("|"))
    name, url = re.fullmatch(r"\[(.+?)\]\((.+?)\)", source).groups()
    model = "huggingface.co" in url
    pin = re.search(r"/tree/([0-9a-f]{40})", stamp if model else url)[1]
    project = url.split("/tree/")[0]
    key = project.removeprefix("https://").lower()
    assert key not in rows
    rows[key] = dict(source=ref, line=i, name=name, domain=area, project=project,
                     revision=pin, reported_terms=terms, experiment=use,
                     weight_file_size=trial if model else None,
                     trial=None if model else trial,
                     commercial="hold" if trial == "Hold" else "unreviewed",
                     decision="research only")
assert len(rows) == 75 and sum(bool(r["weight_file_size"]) for r in rows.values()) == 8
Path(__file__).with_name("inventory.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")

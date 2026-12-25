"""Triage small GitHub repository responses. Emit leads without changing reviewed records."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, build_opener

if __package__:
    from . import register as reg, verify_links
else:
    import register as reg
    import verify_links

SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}")
MAX_BYTES = 512 * 1024


def normalize(name):
    reg.check(
        isinstance(name, str) and SLUG.fullmatch(name) and ".." not in name, "repository name"
    )
    return name.lower().removesuffix(".git")


def read(stream):
    raw = stream.read(MAX_BYTES + 1)
    reg.check(len(raw) <= MAX_BYTES, "metadata response exceeds budget")
    payload = json.loads(raw, object_pairs_hook=reg.catalog.unique)
    if isinstance(payload, dict):
        payload = payload.get("items", [payload])
    reg.check(isinstance(payload, list) and len(payload) <= 30, "expected at most 30 repositories")
    return payload


def lookup(query, refresh):
    if refresh:
        suffix = "repos/" + normalize(refresh)
    else:
        reg.check(
            bool(re.fullmatch(r"[A-Za-z0-9 +._-]{2,80}", query)), "use a short engineering topic"
        )
        suffix = "search/repositories?" + urlencode(
            {"q": query + " fork:false archived:false", "per_page": 10}
        )
    request = Request(
        "https://api.github.com/" + suffix, headers={"User-Agent": "Forge-research-metadata/1"}
    )
    with build_opener(verify_links.NoRedirect).open(request, timeout=15) as response:
        reg.check(response.status == 200, "metadata request")
        return read(response)


def classify(records, rows):
    names = {}
    ids = {}
    for key, item in records.items():
        if not key.startswith("SRC-"):
            continue
        for candidate in [
            item,
            item.get("prior_inventory", {}),
            item.get("redirected_inventory", {}),
        ]:
            if not candidate:
                continue
            slug = normalize(candidate["repository"].removeprefix("https://github.com/"))
            names[slug] = key
            if rid := candidate.get("github_repository_id"):
                reg.check(
                    ids.setdefault(rid, key) == key, "registered repository identity conflict"
                )
    batch = {}
    for row in rows:
        slug = normalize(row["full_name"])
        rid = row["id"]
        reg.check(
            type(rid) is int
            and rid > 0
            and all(type(row[k]) is bool for k in ("fork", "archived", "private", "disabled")),
            "provider identity and flags",
        )
        reg.check(not row["private"], "public metadata only")
        reg.check(
            row["html_url"].lower() == "https://github.com/" + row["full_name"].lower(),
            "repository URL mismatch",
        )
        stamp = row.get("pushed_at")
        if stamp:
            reg.check(datetime.fromisoformat(stamp).tzinfo is not None, "maintenance timestamp")
        known = ids.get(rid) or names.get(slug)
        if known and (
            (slug in names and names[slug] != known)
            or (known in ids.values() and ids.get(rid) != known)
        ):
            reason = "identity conflict"
        elif row["fork"] or row.get("mirror_url"):
            reason = "fork or mirror"
        elif row["archived"] or row["disabled"]:
            reason = "inactive"
        elif rid in batch or slug in batch.values():
            reason = "duplicate response"
        elif known:
            reason = "registered"
        else:
            reason = "unreviewed lead"
        batch[rid] = slug
        yield dict(
            repository=slug,
            github_repository_id=rid,
            decision=reason,
            existing=known,
            reviewed_revision=(records[known].get("version") or records[known].get("revision"))
            if known
            else None,
            last_push=stamp,
            requires_review=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--file", type=Path)
    group.add_argument("--topic")
    group.add_argument("--refresh", metavar="OWNER/REPO")
    args = parser.parse_args()
    if args.file:
        with args.file.open("rb") as stream:
            rows = read(stream)
    else:
        rows = lookup(args.topic, args.refresh)
    print(json.dumps(list(classify(reg.register(), rows)), indent=2))


if __name__ == "__main__":
    main()

"""Review fixed public pins and provider drift. No checkout, import or registry writes."""

import csv
from decimal import Decimal
from hashlib import sha1, sha256
import io
import json
import re
from urllib.parse import quote
from urllib.request import Request, build_opener

from ... import discover, register as reg, verify_links

check = reg.check


def snapshot(slug, branch):
    check(
        isinstance(branch, str)
        and re.fullmatch(r"[a-zA-Z0-9._/-]{1,120}", branch)
        and ".." not in branch,
        "branch",
    )
    target = (
        "https://api.github.com/repos/"
        + discover.normalize(slug)
        + "/commits/"
        + quote(branch, safe="")
    )
    req = Request(
        target,
        headers={"User-Agent": "Forge-Metadata-Review/1", "Accept": "application/vnd.github.sha"},
    )
    with build_opener(verify_links.NoRedirect).open(req, timeout=12) as response:
        raw = response.read(512001)
        check(response.status == 200 and len(raw) <= 512000, "commit response")
        pin = raw.decode().strip()
        if pin.startswith("{"):
            pin = json.loads(pin, object_pairs_hook=reg.catalog.unique)["sha"]
        check(reg.SHA.fullmatch(pin), "provider head")
        return pin


def classify(source, info, pin):
    known = source["id"]
    result = next(discover.classify({known: source}, [info]))
    check(
        result["decision"] == "registered"
        and result["existing"] == known
        and source["github_repository_id"] == info["id"],
        "unexpected provider identity",
    )
    current = (info.get("license") or {}).get("spdx_id")
    flags = []
    if current != source["provider_license"]:
        flags.append("provider terms changed")
    if current in (None, "NOASSERTION") or current != source["license"]:
        flags.append("inspect primary terms")
    if pin != source["version"]:
        flags.append("new revision")
    return dict(
        id=known,
        head=pin,
        reviewed=source["version"],
        provider_license=current,
        reviewed_license=source["license"],
        decision=source["commercial"],
        review=flags,
    )


def verify(url, blob, size=None, content_hash=None):
    # No redirects, raw.githubusercontent.com only, maximum two MB, no credentials.
    path = url.split("#")[0]
    match = re.fullmatch(r"https://github.com/([\w.-]+/[\w.-]+)/blob/([0-9a-f]{40}/[\w./-]+)", path)
    check(match and ".." not in path and reg.SHA.fullmatch(blob), "pinned source path")
    raw = verify_links.fetch("/" + "/".join(match.groups()))
    check(
        sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest() == blob,
        "Git blob drift",
    )
    if size is not None:
        check(len(raw) == size and sha256(raw).hexdigest() == content_hash, "supplier content")
    return raw


def tables(left, right):
    out = []
    for raw, width in ((left, 11), (right, 8)):
        rows = list(csv.reader(io.StringIO(raw.decode("ascii")), strict=True))
        check(len(rows) == 20 and all(len(row) == width for row in rows), "table layout")
        check(
            all(row[2].isdigit() and all(v == "" or v.isdigit() for v in row[5:8]) for row in rows),
            "voxel field",
        )
        missing = sum(v == "" for row in rows for v in row[5:8])
        check(missing == 5, "missing voxel count")
        volumes = [Decimal(row[2]) * 1000 * 40 / 10**9 for row in rows]
        check(min(volumes) == Decimal("0.0002") and max(volumes) == Decimal("0.04"), "volume range")
        out.append(dict(rows=len(rows), missing=missing, first_mm3=str(volumes[0])))
    check(Decimal(out[0]["first_mm3"]) == Decimal("0.028"), "first fixture")
    return out


def review(records, key):
    row = records[key]
    if key.startswith("SRC-"):
        slug = row["repository"].removeprefix("https://github.com/")
        (info,) = discover.lookup(None, slug)
        metadata = classify(row, info, snapshot(slug, info["default_branch"]))
        fields = ["source", "tests", "docs", "terms", "dependency_manifest"]
        if "build_manifest" in row:
            fields.append("build_manifest")
        for name in fields:
            check(
                row[name].startswith(row["repository"] + "/blob/" + row["version"] + "/"),
                "mixed pin",
            )
            verify(
                row[name], row[{"source": "blob", "tests": "test_blob"}.get(name, name + "_blob")]
            )
        return dict(metadata, checked=fields)
    members = row["supporting_files"]
    if key == "DAT-0019":
        members = [row] + members
    raw = [verify(v["source"], v["blob"], v["bytes"], v["sha256"]) for v in members]
    result = dict(id=key, checked=len(members))
    if key == "DAT-0019":
        result["tables"] = tables(raw[0], raw[1])
    return result


if __name__ == "__main__":
    records = reg.register()
    failed = False
    for record in reg.read("trials/early/src.json") + reg.read("trials/early/external.json"):
        key = record["id"]
        try:
            print(json.dumps(review(records, key)), flush=True)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(json.dumps(dict(id=key, error=str(exc), preserve_prior=True)), flush=True)
            failed = True
    if failed:
        raise SystemExit(1)

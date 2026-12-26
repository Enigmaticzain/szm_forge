"""Optionally recheck a small batch of public implementation blobs. No redirects or payload execution."""

import argparse
from hashlib import sha1, sha256
from urllib.request import build_opener, HTTPRedirectHandler, Request
import json
from pathlib import Path
import re
import time

if __package__:
    from . import register as reg
else:
    import register as reg


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(path):
    request = Request(
        "https://raw.githubusercontent.com" + path,
        headers={"User-Agent": "Forge-Research-Blob-Check/1"},
    )
    with build_opener(NoRedirect).open(request, timeout=12) as res:
        reg.check(res.status == 200, "HTTP " + str(res.status))
        raw = res.read(2_000_001)
        reg.check(len(raw) <= 2_000_000, "over 2 MB")
        return raw


def verify(record, directory, refresh=False):
    url = record.get("source", record.get("evidence", "")).split("#")[0]
    match = re.fullmatch(
        r"https://github.com/([\w.-]+/[\w.-]+)/blob/([0-9a-f]{40}/[\w./%+-]+)", url
    )
    reg.check(match and ".." not in url and record.get("blob"), "expected pinned GitHub blob")
    key = sha256(url.encode()).hexdigest()
    receipt = directory / (key + ".json")
    if receipt.exists() and not refresh:
        info = json.loads(receipt.read_text())
        if info.get("url") == url and info.get("blob") == record["blob"]:
            return dict(info, cached=True)
    try:
        raw = fetch("/" + "/".join(match.groups()))
        blob = sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()
        reg.check(blob == record["blob"], "upstream blob mismatch")
    except (OSError, ValueError) as exc:
        info = dict(url=url, checked=int(time.time()), error=str(exc), retained=receipt.exists())
        with (directory / "failures.jsonl").open("a") as stream:
            print(json.dumps(info), file=stream)
        return info
    info = dict(url=url, blob=blob, checked=int(time.time()), bytes=len(raw))
    tmp = receipt.with_suffix(".tmp")
    tmp.write_text(json.dumps(info))
    tmp.replace(receipt)
    return info


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ids", nargs="+")
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--refresh", action="store_true")
    args = p.parse_args()
    if len(args.ids) > 10 or args.cache.resolve().is_relative_to(reg.ROOT):
        p.error("use an external cache and at most ten IDs")
    args.cache.mkdir(exist_ok=True, parents=True)
    records = reg.register()
    for n, key in enumerate(args.ids):
        if n:
            time.sleep(1)
        if key not in records:
            p.error("unknown ID")
        info = verify(records[key], args.cache, args.refresh)
        print(json.dumps(info))
        if "error" in info:
            raise SystemExit(1)

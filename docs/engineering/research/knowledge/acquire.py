"""Collect a single public repository record or inspect named, pinned text files."""
from hashlib import sha1, sha256
import re
import time

from .. import discover, register as reg, verify_links
from ..trials.early.refresh import snapshot
from . import sources


def repository(name):
    slug = discover.normalize(name)
    root = "https://api.github.com/repos/" + slug
    info = sources.fetch(root)
    lead = next(discover.classify({}, [info]))
    reg.check(lead["decision"] == "unreviewed lead" and lead["repository"] == slug
              and info.get("visibility", "public") == "public", "public active canonical project")
    rev = snapshot(slug, info["default_branch"])
    commit = sources.fetch(root + "/git/commits/" + rev)
    tree = commit["tree"]["sha"]
    reg.check(commit["sha"] == rev and reg.SHA.fullmatch(tree), "immutable repository pin")
    fields = ("full_name", "id", "fork", "private", "disabled", "archived", "html_url",
              "visibility", "last_push", "pushed_at", "default_branch", "license", "mirror_url")
    return dict({k: info[k] for k in fields if k in info}, version=rev, tree=tree,
                maintenance=commit["committer"]["date"], requests=3)


def inspect(name, revision, paths):
    slug = discover.normalize(name)
    reg.check(reg.SHA.fullmatch(revision) and 0 < len(paths) <= 5 and
              len(set(paths)) == len(paths), "one to five unique files at a full commit")
    for path in paths:
        reg.check(re.fullmatch(r"[\w.+-]+(?:/[\w.+-]+)*", path, re.ASCII)
                  and ".." not in path and len(path) <= 250 and "." not in path.split("/"),
                  "relative source file")
        reg.check(path.lower().endswith((".py", ".pyx", ".cpp", ".hpp", ".c", ".h", ".ts",
                                         ".md", ".rst", ".toml", ".txt", ".json", ".license"))
                  or path.split("/")[-1] in ("LICENSE", "COPYING", "NOTICE", "README"), "text role")
    files = []
    for path in paths:
        if files:
            time.sleep(1)
        raw = verify_links.fetch(f"/{slug}/{revision}/{path}")
        reg.check(b"\0" not in raw, "expected text")
        details = sources.describe(path, raw)
        files.append(dict(source=f"https://github.com/{slug}/blob/{revision}/{path}",
                          blob=sha1(f"blob {len(raw)}\0".encode()+raw, usedforsecurity=False).hexdigest(),
                          sha256=sha256(raw).hexdigest(), bytes=len(raw), declarations=details))
    return dict(files=files, requests=len(files), scope="text inspection only, no credit or permission")

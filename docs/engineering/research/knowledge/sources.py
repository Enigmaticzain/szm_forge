"""Public metadata triage and byte checks. No provider code, hooks, archives or models."""
import ast
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import time
import tomllib
from urllib.parse import urlencode
from urllib.request import build_opener, Request

from .. import discover, register as reg, verify_links
from .ledger import check, digest, encode, load

APIS = {
    "github": ("https://api.github.com/search/repositories", "q", "per_page"),
    "gitlab": ("https://gitlab.com/api/v4/projects", "search", "per_page"),
    "dataset": ("https://huggingface.co/api/datasets", "search", "limit"),
    "model": ("https://huggingface.co/api/models", "search", "limit"),
    "zenodo": ("https://zenodo.org/api/records", "q", "size"),
    "openalex": ("https://api.openalex.org/works", "search", "per_page"),
    "crossref": ("https://api.crossref.org/works", "query", "rows"),
}
ROLES = {"source": "blob", "tests": "test_blob", "terms": "terms_blob", "docs": "docs_blob",
         "dependency_manifest": "dependency_manifest_blob"}
RULES = {"CAD": "cad|brep|nurbs|geometry", "materials": "material|modulus|yield|hardness|density",
         "structures": "elastic|stress|stiffness|fea", "heat": "thermal|heat|conduction",
         "flow": "flow|turbulence|reynolds", "controls": "feedback|pid|state.space",
         "uncertainty": r"uncertaint\w*|covariance|correlation", "ML": "transformer|training|inference"}


def classify(text):
    return sorted(k for k, v in RULES.items() if re.search(r"\b(" + v + r")\b", text, re.I))


def license_action(label):
    # Triage only. Never simplify compound expressions or infer distribution permission.
    if label in ("MIT", "BSD-3-Clause", "BSD-2-Clause", "Apache-2.0", "ISC"):
        return "check attribution, notices and transitive terms"
    if isinstance(label, str) and re.fullmatch(r"(?:A|L)?GPL-[23]\.0-(?:only|or-later)", label):
        return "hold for copyleft scope review"
    return "hold for manual rights review"


def fetch(url):
    with build_opener(verify_links.NoRedirect).open(
        Request(url, headers={"User-Agent": "SZM-Research/1"}), timeout=12
    ) as response:
        data = response.read(512001)
        check(response.status == 200 and len(data) <= 512000, "metadata budget")
        return json.loads(data, object_pairs_hook=reg.catalog.unique)


def search(provider, query):
    check(re.fullmatch(r"[\w .+/-]{2,100}", query), "public topic")
    root, name, size = APIS[provider]
    params = {name: query, size: 5}
    if provider == "gitlab":
        params["visibility"] = "public"
    if provider in ("model", "dataset"):
        params["full"] = "true"
    return fetch(root + "?" + urlencode(params))


def card(data):
    info = data.get("cardData") or {}
    check(isinstance(info, dict), "card fields")
    files = [x["rfilename"] for x in data.get("siblings", [])]
    sensitive = (".bin", ".pkl", ".pt", ".pth", ".py", ".ckpt", ".ipynb")
    return dict(license=info.get("license"), base=info.get("base_model"),
                datasets=info.get("datasets"), pipeline=data.get("pipeline_tag"),
                library=data.get("library_name"), gated=data.get("gated", "unknown"),
                files=len(files), risky=sum(f.lower().endswith(sensitive) for f in files),
                rights=license_action(info.get("license")), payload="uninspected")


def leads(provider, data, records):
    if provider == "github":
        values = data["items"] if "items" in data else [data]
        check(len(values) <= 30, "metadata list")
        for item in discover.classify(records, values):
            yield dict(item, provider=provider, key="github:" + str(item["github_repository_id"]),
                       maturity="metadata only")
        return
    rows = [data] if isinstance(data, dict) else data
    if provider == "zenodo":
        rows = data["hits"]["hits"]
    if provider == "openalex":
        rows = data["results"]
    if provider == "crossref":
        rows = data["message"]["items"]
    check(isinstance(rows, list) and len(rows) <= 30, "metadata list")
    for row in rows:
        extra = {}
        if provider in ("model", "dataset"):
            check(not row.get("private"), "public card")
            title = ident = row["id"]
            extra = card(row)
            if reg.SHA.fullmatch(str(row.get("sha"))):
                extra["revision"] = row["sha"]
        elif provider == "gitlab":
            check(row["visibility"] == "public", "public GitLab project")
            title, ident = row["path_with_namespace"], str(row["id"])
            extra["relation"] = ("fork or mirror" if row.get("forked_from_project") or row.get("mirror")
                                 else "inspect origin")
        else:
            meta = row.get("metadata", row)
            title = meta.get("title") or row.get("display_name")
            if isinstance(title, list):
                title = title[0]
            ident = row.get("DOI") or row.get("doi") or meta.get("doi") or row.get("id")
            extra["license"] = meta.get("license")
        check(title and ident, "metadata identity")
        ident = str(ident).casefold().removeprefix("https://doi.org/")
        key = ("doi:" if ident.startswith("10.") else provider + ":") + ident
        yield dict(provider=provider, key=key, title=title, topics=classify(title),
                   maturity="metadata only", **extra)


def changes(current, prior=()):
    previous = {x["key"]: x for x in prior}
    seen = {}
    for item in current:
        key = item["key"]
        old = seen.get(key, previous.get(key))
        state = ("duplicate" if key in seen else "new" if old is None else
                 "unchanged" if digest(item) == digest(old) else "review change")
        if old and old.get("provider") == item["provider"] and digest(old) != digest(item):
            state = "review change"
        seen[key] = item
        yield dict(state=state, previous=digest(old) if old else None, item=item)


def describe(path, raw):
    """Read declarations, never evaluate setup scripts, annotations or build instructions."""
    text = raw.decode("utf8")
    if path.endswith(".py"):
        root = ast.parse(text)
        return {"definitions": {x.name: x.lineno for x in ast.walk(root)
                if isinstance(x, (ast.ClassDef, ast.AsyncFunctionDef, ast.FunctionDef))},
                "imports": sorted({x.module or "." for x in ast.walk(root) if isinstance(x, ast.ImportFrom)}
                                  | {y.name for x in ast.walk(root) if isinstance(x, ast.Import) for y in x.names})}
    if path.endswith("pyproject.toml"):
        doc = tomllib.loads(text)
        project = doc.get("project", {})
        return {"runtime": project.get("dependencies"), "build": doc.get("build-system", {}).get("requires"),
                "optional": sorted(project.get("optional-dependencies", {})),
                "dynamic": project.get("dynamic", []), "license": project.get("license")}
    if path.endswith("package.json"):
        doc = json.loads(text, object_pairs_hook=reg.catalog.unique)
        return {k: doc.get(k) for k in ("dependencies", "peerDependencies", "license")}
    return {"spdx_labels": re.findall(r"SPDX-License-Identifier:\s*([^\r\n]+)", text)[:10]}


def identity(src):
    rev = src["version"]
    check(src["source"].startswith("https://github.com/"), "canonical GitHub URL")
    check(reg.SHA.fullmatch(rev) and reg.SHA.fullmatch(src["tree"]), "pinned commit and tree")
    slug = discover.normalize(src["source"].split("/blob/")[0].removeprefix("https://github.com/"))
    prefix = f"https://github.com/{slug}/blob/{rev}/"
    paths = {}
    for role, field in ROLES.items():
        url = src[role]
        check(url.lower().startswith(prefix) and reg.SHA.fullmatch(src[field]), "pin " + role)
        path = url[len(prefix):]
        check(re.fullmatch(r"[\w./+-]+(?:#L[1-9][0-9]*)?", path, re.ASCII)
              and ".." not in path and not path.startswith("/") and "//" not in path, "file path")
        paths[role] = path.split("#")[0]
    return slug, paths


def cache_verified(path, raw):
    """Only publish complete verified bytes, including when repairing a partial write."""
    check(not path.is_symlink() and len(raw) <= 2_000_000, "unsafe proof")
    if path.exists():
        check(path.is_file(), "unsafe proof")
        if path.stat().st_size == len(raw) and path.read_bytes() == raw:
            return
    with NamedTemporaryFile(dir=path.parent, delete_on_close=False) as tmp:
        tmp.write(raw)
        tmp.close()
        Path(tmp.name).replace(path)


def proof(src, folder, online=False):
    """Cache must belong to the coordinator. Fetch from immutable URLs on first review."""
    slug, paths = identity(src)
    files = {}
    if online:
        folder.mkdir(parents=True, exist_ok=True)
        info = fetch("https://api.github.com/repos/" + slug)
        lead = next(discover.classify({}, [info]))
        check(lead["decision"] == "unreviewed lead" and lead["repository"] == slug
              and info["id"] == src["github_repository_id"], "provider changed")
        commit = fetch(f"https://api.github.com/repos/{slug}/git/commits/{src['version']}")
        check(commit["sha"] == src["version"] and commit["tree"]["sha"] == src["tree"], "source tree")
    for role, field in ROLES.items():
        path = paths[role]
        cached = folder / src[field]
        if online:
            time.sleep(1)
            raw = verify_links.fetch(f"/{slug}/{src['version']}/{path}")
        else:
            check(not cached.is_symlink() and cached.is_file() and cached.stat().st_size <= 2000000,
                  "missing or unsafe proof")
            raw = cached.read_bytes()
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()
        check(blob == src[field] and raw.strip(), role + " blob drift")
        if online:
            cache_verified(cached, raw)
        files[role] = {"path": path, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
        if role == "source":
            symbol = src["symbol"]
            lines = raw.decode("utf8").splitlines()
            check(re.fullmatch(r"[A-Za-z_]\w*", symbol), "short symbol")
            line = src[role].partition("#L")[2]
            candidates = lines[int(line)-1:int(line)] if line else lines
            check(any(re.search(r"\b" + symbol + r"\b", s) for s in candidates), "missing symbol at line")
            if path.endswith(".py"):
                check(symbol in describe(path, raw)["definitions"], "implementation definition")
        if role == "tests" and "#L" in src[role]:
            line = int(src[role].partition("#L")[2])
            check(line <= len(raw.splitlines()) and raw.splitlines()[line-1].strip(), "test line")
        if role == "dependency_manifest":
            files[role]["declared"] = describe(path, raw)
    binding = dict(repository=slug, id=src["github_repository_id"], commit=src["version"],
                   tree=src["tree"], paths=paths, blobs={k: src[k] for k in ROLES.values()})
    seal = folder / (digest(binding) + ".json")
    if online:
        cache_verified(seal, encode(binding).encode("utf-8"))
    check(seal.is_file() and load(seal) == binding, "missing coordinator pin check")
    return dict(files=files, license_action=license_action(src["license"]),
                declaration_scope="direct only, no installation or transitive approval")

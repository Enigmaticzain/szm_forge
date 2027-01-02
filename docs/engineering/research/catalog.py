"""Check research metadata or emit a commit-pinned manifest for the planner."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
UNITS = {None, "1", "m", "m/source-unit", "mm", "kg", "kg/m^3", "kg*m^2", "rad", "MPa", "h",
         "K", "Pa", "J/(kg*K)"}


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate key {key}")
        obj[key] = value
    return obj


def require(condition, field):
    if not condition:
        raise ValueError(f"Invalid research metadata at {field}")


def check(data):
    require(data["format"] == "szm-research-v1", "format")
    records = data["records"]
    require(records and data["assignments"], "references")

    def check_refs(refs, label):
        require(isinstance(refs, list) and refs and len(set(refs)) == len(refs)
                and set(refs) <= records.keys(), label)

    arc = data["architecture_review"]
    require(arc["status"] in {"pending", "reviewed"}, "architecture")
    if arc["status"] == "reviewed":
        require(arc["manifest"] and arc["owners"] and arc["responses"], "architecture review")
        for owner, link in arc["owners"].items():
            check_refs(link["references"], owner)
            require(link["constraint"], owner)
        for request, refs in arc["responses"].items():
            check_refs(refs, request)
    for task, refs in data["assignments"].items():
        require(re.fullmatch(r"[1-9][0-9]*B?\.[0-9]{3}", task), task)
        check_refs(refs, task)
    for key, record in records.items():
        require(re.fullmatch(r"EIL-[A-Z]+-[0-9]{3}", key), key)
        for field in ("technology", "limits", "example_boundary", "evidence"):
            require(isinstance(record[field], str) and record[field].strip(), f"{key}.{field}")
        require(record["dataset"] in data["datasets"], f"{key}.dataset")
        for field in ("required_inputs", "outputs"):
            require(isinstance(record[field], dict) and record[field], f"{key}.{field}")
            for name, spec in record[field].items():
                require(isinstance(spec["type"], str) and spec["type"].strip()
                        and "unit" in spec and spec["unit"] in UNITS, f"{key}.{field}.{name}")
        deps, capabilities = record["dependencies"], record["capabilities"]
        require(isinstance(deps, dict) and deps and isinstance(capabilities, list) and capabilities
                and all(isinstance(v, str) and v.strip() for v in [*deps.values(), *capabilities]), key)
        src, terms = record["source"], record["license"]
        require(src["symbol"] and re.fullmatch("[0-9a-f]{40}", src["git_blob"]), f"{key}.source")
        pin = re.match(r"https://github\.com/[^/]+/[^/]+/blob/[0-9a-f]{40}/", src["url"])
        require(pin and terms["url"].startswith(pin.group()) and terms["id"] and terms["conditions"],
                f"{key}.license")


def git(*args):
    return git_bytes(*args).decode().strip()


def git_bytes(*args):
    if __package__:
        from .history import git as read_git, RESUME
    else:
        from history import git as read_git, RESUME
    try:
        return read_git(*args)
    except ValueError as exc:
        raise ValueError(f"{exc}. For missing history run {RESUME}") from exc


def check_architecture(arc):
    """Compare the research mapping with the owner's fetched Git objects, read-only."""
    prefix, pin = arc["manifest"].split("/blob/")
    revision, path = pin.split("/", 1)
    require(re.fullmatch("[0-9a-f]{40}", revision), "architecture revision")
    requests_path = Path(path).with_name("research.json").as_posix()
    require(arc["requests"] == f"{prefix}/blob/{revision}/{requests_path}", "requests revision")
    raw = git_bytes("show", f"{revision}:{path}")
    require(sha256(raw).hexdigest() == arc["sha256"], "architecture digest")
    upstream = json.loads(raw, object_pairs_hook=unique)
    requests = json.loads(git("show", f"{revision}:{requests_path}"), object_pairs_hook=unique)
    require(arc["version"] == upstream["version"] == requests["version"], "architecture version")
    require(arc["baseline"] == upstream["baseline"], "architecture baseline")
    require(arc["owners"].keys() == upstream["owners"].keys(), "architecture owners")
    require(arc["responses"].keys() == set(requests["requests"]), "research requests")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", action="store_true", help="Write commit-pinned metadata to stdout")
    parser.add_argument("--architecture", action="store_true", help="Verify fetched architecture links")
    args = parser.parse_args()
    data = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"), object_pairs_hook=unique)
    check(data)
    if args.architecture:
        check_architecture(data["architecture_review"])
    if args.export:
        rev = git("rev-parse", "HEAD")
        scope = [HERE.relative_to(ROOT).as_posix(), "ai_service/assets/simready.py",
                 *[Path(d["path"]).parent.as_posix() for d in data["datasets"].values()]]
        if git("status", "--porcelain", "--", *scope):
            parser.error("Commit research and input changes before exporting a revision")
        data["revision"] = rev
        print(json.dumps(data, indent=2, allow_nan=False))
    else:
        print(f"Checked {len(data['records'])} research records and {len(data['assignments'])} mappings")


if __name__ == "__main__":
    main()

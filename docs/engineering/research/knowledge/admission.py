"""Explicit research-only ID allocation. Never execute code carried in a return."""
from hashlib import sha256
import json
import re


def admit(bundle, binding):
    def require(condition):
        if not condition:
            raise ValueError("invalid advisory binding " + str(binding["id"]))

    full = json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode()
    require(sha256(full).hexdigest() == binding["return_sha256"])
    proposal = bundle["submission"]
    encoded = json.dumps(proposal, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                         allow_nan=False).encode()
    doc = proposal["evidence"]
    version = sha256(encoded).hexdigest()
    report = bundle["report"]
    require(bundle["worker"] != bundle["reviewer"] and report["decision"] == "accept")
    require(version == bundle["version"] == report["version"] == binding["version"])
    require(doc["case"] == report["case"] == bundle["case"] == binding["case"])
    require(re.fullmatch(r"SRC-\d{4}", binding["id"]))
    require(report["unit"] == doc["benchmark"]["unit"] and
            report["observed"] == doc["benchmark"]["observed"])
    src = doc["source"]
    require(src["maturity"] == "R2" and src["commercial"] == "review")
    return dict(src, id=binding["id"], annual_case=doc["case"], advisory_digest=version,
                links=binding["links"])

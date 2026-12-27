import pytest
from jsonschema import Draft202012Validator

from experimental.core_engineering.catalog import read, check
from experimental.core_engineering.project import _SCHEMA


def test_manifest():
    Draft202012Validator.check_schema(_SCHEMA)
    data = read("capabilities.json")
    entries = check(data)
    assert len(entries) == 14
    entries["ARC-SOLVER-001"]["boundary"] = "experimental/core_engineering/jobs.py"
    with pytest.raises(ValueError, match="owner mismatch"):
        check(data)


def test_missing_research():
    with pytest.raises(ValueError, match="response"):
        check(read("capabilities.json") | {"researchResponses": {}})

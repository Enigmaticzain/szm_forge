"""Opt-in, compiled-in read-only measurement. No module or file loader."""
from copy import deepcopy
from math import hypot

from cad_service.part_contract import validate_part_contract
from .geometry import dimensions_mm, finite

_DIAGONAL = {
    "id": "forge.box-diagonal", "version": "1.0.0", "applicationVersions": ["0.2.1"],
    "provides": "box.diagonal.v1", "requires": ["part.v1"],
    "dependencies": ["geometry.dimensions_mm"], "permissions": ["read:box-dimensions"],
    "input": "positive (length, width, height) in mm", "output": "positive diagonal in mm",
    "resources": "one local CPU, three dimensions, no I/O",
    "license": "NOASSERTION", "initialization": "explicit opt-in",
    "failure": "reject measurement", "cleanup": "disable in memory",
    "compatibility": "tests/core_engineering/test_extension.py",
}


class Extensions:
    """The host supplies grants and dependency availability, never the project."""

    def __init__(self, application_version, grants, available):
        self._version = application_version
        self._grants = frozenset(grants)
        self._available = frozenset(available)
        self._enabled = False

    def register(self, extension_id, version):
        if extension_id != _DIAGONAL["id"]:
            raise PermissionError("extension outside the trusted built-ins")
        if version != _DIAGONAL["version"] or self._version not in _DIAGONAL["applicationVersions"]:
            raise ValueError("incompatible version")
        if not self._grants.issuperset(_DIAGONAL["permissions"]):
            raise PermissionError("missing permission")
        if not self._available.issuperset(_DIAGONAL["requires"] + _DIAGONAL["dependencies"]):
            raise LookupError("missing dependency")
        self._enabled = True

    def capabilities(self):
        return [deepcopy(_DIAGONAL)] if self._enabled else []

    def disable(self):
        self._enabled = False

    def run(self, capability, parts, definition_id):
        if not self._enabled or capability != _DIAGONAL["provides"]:
            raise LookupError("capability unavailable")
        definitions = validate_part_contract(parts)["definitions"]
        part = next((d for d in definitions if d["definitionId"] == definition_id), None)
        if part is None or "spec" not in part:
            raise ValueError("missing definition geometry")
        dims = dimensions_mm(part)
        try:
            value = finite(hypot(*dims))
            if value <= 0:
                raise ValueError("invalid measurement")
        except (ArithmeticError, ValueError) as error:
            raise RuntimeError("extension failed") from error
        return {"definitionId": definition_id, "shapeRevision": part["shapeRevision"],
                "capability": capability, "version": _DIAGONAL["version"], "value": value, "unit": "mm"}

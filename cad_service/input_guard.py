"""Boundary validation for untrusted engineering input.

The CAD service is a privileged local process that parses formats written by
other tools. Everything arriving from a browser, a project file or a download is
treated as untrusted: it is size-bounded, checked for embedded executable
constructs, and rejected with a clear reason instead of being "repaired".

Pure standard library so it can be imported by tests and workers without pulling
in the CAD kernels. See docs/security/PROJECT_FILE_SECURITY.md.
"""

from __future__ import annotations

import os
from typing import Final

MB: Final = 1024 * 1024

#: Upload limits are configurable for large assemblies but never unbounded.
MAX_DXF_BYTES: Final = int(os.environ.get("SZM_CAD_MAX_DXF_BYTES", 64 * MB))
MAX_PROJECT_JSON_BYTES: Final = int(os.environ.get("SZM_CAD_MAX_PROJECT_BYTES", 64 * MB))
MAX_ENTITY_COUNT: Final = int(os.environ.get("SZM_CAD_MAX_ENTITIES", 500_000))

#: DXF/DWG constructs that can carry executable or externally referenced content.
#: They have no place in a mechanical sketch import.
#: Blocked constructs are unambiguous executable/external-reference carriers.
#: Ordinary entities, text and layer names are never blocked, so normal sketch
#: imports keep working (see tests/security/test_cad_input_guard.py).
FORBIDDEN_DXF_TOKENS: Final[tuple[str, ...]] = (
    "ACAD_PROXY_ENTITY",   # proxy objects can replay custom application code
    "ACAD_PROXY_OBJECT",
    "OLE2FRAME",           # embedded OLE compound documents
    "ACAD_DGNLINESTYLE",   # imports a foreign DGN linestyle payload
)
#: Markers for script/automation payloads embedded in DXF files.
FORBIDDEN_DXF_SCRIPT_MARKERS: Final[tuple[str, ...]] = (
    "(load \"",
    "(vl-file-delete",
    "(vlax-",
    "(vl-load-com",
    "VBA-MACRO",
)


class UntrustedInputError(ValueError):
    """Raised when untrusted input fails boundary validation."""


def _check_size(payload: str | bytes, limit: int, what: str) -> None:
    size = len(payload.encode("utf-8", "ignore")) if isinstance(payload, str) else len(payload)
    if size > limit:
        raise UntrustedInputError(
            f"{what} is {size} bytes which exceeds the {limit} byte limit; split the file or raise "
            f"the configured limit deliberately")


def validate_dxf_text(content: str, *, max_bytes: int | None = None) -> None:
    """Validate DXF text before it reaches the parser.

    Raises :class:`UntrustedInputError` for oversized documents, documents that
    are not DXF text, and documents carrying embedded executables or external
    references.
    """
    if not isinstance(content, str) or not content.strip():
        raise UntrustedInputError("DXF content is empty")
    _check_size(content, max_bytes if max_bytes is not None else MAX_DXF_BYTES, "DXF content")
    if "\x00" in content:
        raise UntrustedInputError("DXF content contains NUL bytes")
    head = content[:4096].upper()
    if "SECTION" not in head and "0\nEOF" not in content.upper():
        raise UntrustedInputError("content does not look like DXF text")
    upper = content.upper()
    for token in FORBIDDEN_DXF_TOKENS:
        if token in upper:
            raise UntrustedInputError(
                f"DXF contains '{token}', which can reference external or executable content; "
                "export a plain geometry DXF instead")
    for marker in FORBIDDEN_DXF_SCRIPT_MARKERS:
        if marker.upper() in upper:
            raise UntrustedInputError(
                f"DXF contains an embedded script marker {marker!r}; scripting is not accepted on import")
    entities = upper.count("\nLWPOLYLINE\n") + upper.count("\nCIRCLE\n") + upper.count("\nPOLYLINE\n")
    if entities > MAX_ENTITY_COUNT:
        raise UntrustedInputError(
            f"DXF declares {entities} entities which exceeds the {MAX_ENTITY_COUNT} entity limit")


def validate_project_payload(payload: bytes, *, max_bytes: int | None = None) -> None:
    """Validate a raw project payload before parsing (size and content type)."""
    _check_size(payload, max_bytes if max_bytes is not None else MAX_PROJECT_JSON_BYTES, "project payload")
    if b"\x00" in payload[:4096]:
        raise UntrustedInputError("project payload contains NUL bytes; refusing to parse")


def entity_budget_exceeded(vertices: int) -> bool:
    """Return True when a tessellated result exceeds the configured vertex budget."""
    limit = int(os.environ.get("SZM_CAD_BOUNDS_MAX_VERTICES", "2000000"))
    return vertices > limit


__all__ = [
    "FORBIDDEN_DXF_SCRIPT_MARKERS",
    "FORBIDDEN_DXF_TOKENS",
    "MAX_DXF_BYTES",
    "MAX_ENTITY_COUNT",
    "MAX_PROJECT_JSON_BYTES",
    "UntrustedInputError",
    "entity_budget_exceeded",
    "validate_dxf_text",
    "validate_project_payload",
]

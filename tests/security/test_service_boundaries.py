"""Regression tests for the local-service and import boundaries.

The CORS resolver is extracted from the service module source with ``ast`` and
executed in isolation, so the test exercises the real code path without starting
FastAPI or loading the CAD kernels.
"""

from __future__ import annotations

import ast
import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from cad_service.input_guard import (  # noqa: E402
    UntrustedInputError,
    validate_dxf_text,
    validate_project_payload,
)

BENIGN_DXF = """0
SECTION
2
ENTITIES
0
LWPOLYLINE
8
0
90
4
70
1
0
ENDSEC
0
EOF
"""


def load_function(module_path: Path, name: str):
    """Execute ``name`` plus the module's literal constants, in isolation.

    The service modules import FastAPI and the CAD kernels, which the boundary
    test must not start. Only the named function and simple literal assignments
    are compiled, so nothing else from the module runs.
    """
    tree = ast.parse(module_path.read_text(encoding="utf-8"))
    body: list[ast.stmt] = []
    found = False
    for node in tree.body:
        if isinstance(node, ast.Assign):
            try:
                ast.literal_eval(node.value)
            except (ValueError, SyntaxError):
                continue
            body.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name == name:
            body.append(node)
            found = True
    if not found:
        raise AssertionError(f"{name} not found in {module_path}")
    module = ast.Module(body=body, type_ignores=[])
    namespace: dict[str, object] = {"os": os}
    exec(compile(module, str(module_path), "exec"), namespace)  # noqa: S102 - trusted repo source
    return namespace[name]


class CorsResolutionTests(unittest.TestCase):
    services = {
        "ai_service": REPO_ROOT / "ai_service" / "main.py",
        "cad_service": REPO_ROOT / "cad_service" / "main.py",
    }

    def test_wildcard_is_never_the_default(self):
        for label, path in self.services.items():
            with self.subTest(service=label):
                resolve = load_function(path, "resolve_cors_origins")
                origins = resolve("")
                self.assertNotIn("*", origins)
                for origin in origins:
                    self.assertRegex(origin, r"^http://(localhost|127\.0\.0\.1):\d+$",
                                     f"{label} default origin is not loopback")

    def test_desktop_app_origin_is_a_loopback_default(self):
        # The packaged desktop app serves its UI on :8000 (smoke_desktop_linux
        # SZM_SMOKE_API_URL); its browser must be able to call the services.
        for label, path in self.services.items():
            with self.subTest(service=label):
                origins = load_function(path, "resolve_cors_origins")("")
                self.assertIn("http://127.0.0.1:8000", origins)
                self.assertIn("http://localhost:8000", origins)

    def test_wildcard_requires_explicit_opt_in(self):
        for label, path in self.services.items():
            with self.subTest(service=label):
                resolve = load_function(path, "resolve_cors_origins")
                self.assertEqual(["*"], resolve("*"))

    def test_explicit_origin_list_is_honoured(self):
        for label, path in self.services.items():
            with self.subTest(service=label):
                resolve = load_function(path, "resolve_cors_origins")
                self.assertEqual(["http://localhost:4173"],
                                 resolve("http://localhost:4173, "))

    def test_source_has_no_wildcard_cors_literal(self):
        for label, path in self.services.items():
            with self.subTest(service=label):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn('allow_origins=["*"]', text)


class LocalBindTests(unittest.TestCase):
    def test_ai_service_defaults_to_loopback(self):
        text = (REPO_ROOT / "ai_service" / "main.py").read_text(encoding="utf-8")
        self.assertIn('os.environ.get("SZM_AI_HOST", "127.0.0.1")', text)
        self.assertNotIn('uvicorn.run(app, host="0.0.0.0"', text)

    def test_engine_bridge_defaults_to_loopback(self):
        text = (REPO_ROOT / "ai_service" / "external_engine_bridge.py").read_text(encoding="utf-8")
        self.assertIn('os.environ.get("SZM_BRIDGE_HOST", "127.0.0.1")', text)

    def test_cad_service_documents_loopback_bind(self):
        text = (REPO_ROOT / "cad_service" / "main.py").read_text(encoding="utf-8")
        self.assertIn("--host 127.0.0.1", text)


class DxfImportGuardTests(unittest.TestCase):
    def test_benign_sketch_is_accepted(self):
        validate_dxf_text(BENIGN_DXF)

    def test_proxy_entities_are_blocked(self):
        hostile = BENIGN_DXF.replace("0\nLWPOLYLINE", "0\nACAD_PROXY_ENTITY")
        with self.assertRaises(UntrustedInputError):
            validate_dxf_text(hostile)

    def test_embedded_ole_object_is_blocked(self):
        hostile = BENIGN_DXF.replace("0\nLWPOLYLINE", "0\nOLE2FRAME")
        with self.assertRaises(UntrustedInputError):
            validate_dxf_text(hostile)

    def test_embedded_script_marker_is_blocked(self):
        hostile = BENIGN_DXF + '(load "startup.lsp")\n'
        with self.assertRaises(UntrustedInputError):
            validate_dxf_text(hostile)

    def test_oversized_payload_is_blocked(self):
        with self.assertRaises(UntrustedInputError):
            validate_dxf_text(BENIGN_DXF, max_bytes=16)

    def test_non_dxf_payload_is_blocked(self):
        with self.assertRaises(UntrustedInputError):
            validate_dxf_text("<!DOCTYPE html><html>not a drawing</html>")

    def test_nul_bytes_are_blocked(self):
        with self.assertRaises(UntrustedInputError):
            validate_dxf_text(BENIGN_DXF + "\x00")

    def test_project_payload_limits(self):
        validate_project_payload(b'{"schema_version": 2}')
        with self.assertRaises(UntrustedInputError):
            validate_project_payload(b"\x00\x00binary")
        with self.assertRaises(UntrustedInputError):
            validate_project_payload(b"{}" + b" " * 4096, max_bytes=128)


if __name__ == "__main__":
    unittest.main()

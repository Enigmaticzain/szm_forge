#!/usr/bin/env python3
"""Independent F11/F12 checks for SZM Forge's transient line-profile API.

From the checkout root, use the qualified CAD environment for --source.
For a running service use --port 8010 (CAD) or --port 8000 (Node).
Requests use synthetic preview sketches and never create saved documents.
"""
import argparse
import http.client
import json
import math
import sys
from pathlib import Path


def cases():
    def plate(unit="mm", factor=1, depth=6, depth_unit="mm"):
        vertices = [[x * factor, y * factor] for x, y in
                    [(0, 0), (100, 0), (100, 60), (0, 60), (0, 0)]]
        lines = [dict(id=str(i), type="line", p1=p, p2=q)
                 for i, (p, q) in enumerate(zip(vertices, vertices[1:]))]
        return {"sketch": {"units": unit, "entities": lines},
                "distance": depth, "distance_unit": depth_unit}

    # Cross the old size threshold and vary the two independent unit tags.
    for depth in (6, 999, 1000, 1001):
        obj = plate(depth=depth / 1000)
        del obj["distance_unit"]
        yield f"legacy_depth_{depth}mm", obj, 100 * 60 * depth / 1e9
    yield "profile_mm", plate(), 0.000036
    yield "profile_m", plate("m", 0.001), 0.000036
    yield "invalid_profile_unit", plate("in"), None
    yield "invalid_depth_unit", plate(depth_unit="in"), None
    yield "numeric_string", plate(depth="6"), None
    obj = plate()
    obj["sketch"]["entities"].pop()
    yield "missing_edge", obj, None
    obj = plate()
    obj["sketch"]["entities"].append(dict(id="4", type="line", p1=[1000, 0], p2=[1100, 0]))
    yield "disconnected_edge", obj, None


def probe(post, routes):
    results = []
    for route in routes:
        for name, payload, reference in cases():
            code, raw = post(route, payload)
            try:
                data = json.loads(raw)
            except (ValueError, UnicodeError):
                data = None
            if not isinstance(data, dict):
                data = {}
            volume = data.get("volume_m3")
            if reference is None:
                # A missing route, service crash or successful fake solid cannot pass.
                detail = data.get("detail")
                ok = (code == 422 and isinstance(detail, dict) and
                      bool(detail.get("code")) and "volume_m3" not in data and
                      data.get("ok") is not True)
            else:
                ok = (code == 200 and data.get("ok") is True and
                      type(volume) in (float, int) and
                      math.isclose(volume, reference, rel_tol=1e-7, abs_tol=1e-12))
            results.append(dict(route=route, case=name, http=code,
                                expected=reference if reference is not None else "422 with detail.code",
                                volume_m3=volume, passed=ok))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source", action="store_true")
    mode.add_argument("--port", type=int, help="HTTP on 127.0.0.1, with no redirects")
    parser.add_argument("--node", action="store_true", help="Use the Node proxy aliases")
    args = parser.parse_args()
    if args.source:
        if args.node or not Path("cad_service/main.py").is_file():
            parser.error("For --source run inside the trusted repository root without --node")
        sys.path.insert(0, str(Path.cwd()))
        from fastapi.testclient import TestClient
        from cad_service.main import KERNEL, app
        client = TestClient(app, raise_server_exceptions=False)
        target = KERNEL

        def post(path, payload):
            response = client.post(path, json=payload)
            return response.status_code, response.content
    else:
        if not 1 <= args.port <= 65535:
            parser.error("Use a local TCP port between 1 and 65535")
        target = f"127.0.0.1:{args.port}"

        def post(path, payload):
            conn = http.client.HTTPConnection("127.0.0.1", args.port, timeout=20)
            try:
                conn.request("POST", path, json.dumps(payload), {"Content-Type": "application/json"})
                response = conn.getresponse()
                return response.status, response.read(1024 * 1024)
            finally:
                conn.close()

    routes = ["/api/sketch/extrude", ("/api" if args.node else "") + "/cad/sketch/extrude"]
    results = probe(post, routes)
    failed = sum(not item["passed"] for item in results)
    print(json.dumps(dict(target=target, failed=failed, total=len(results), cases=results), indent=2))
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())

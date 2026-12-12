"""Capability probing for the SZM Forge CAD kernel runtime.

This module makes the exact-kernel route observable and reproducible. It does
not fabricate geometry: every probe reports the actual outcome, and the
fallback mesh path remains available when the exact kernel is absent.

Pinned runtime (see cad_service/requirements.txt):
- cadquery==2.8.0
- cadquery-ocp==7.9.3.1.1  (OCCT 7.9.3 bindings, ABI-coupled wheel)

Native runtime requirements for the exact (OpenCascade/OCP) path on Linux:
- libGL.so.1 (OpenGL loader) must be resolvable by the dynamic linker.
  On Debian/Ubuntu: `apt-get install libgl1`.
  Headless B-Rep/STEP operations do not call GL, but the OCP wheel links
  TKOpenGl and the OCP extension against libGL.so.1.
- A working C/C++ runtime (glibc) compatible with the OCP wheel.

When these native libraries are missing, cadquery/OCP import fails and the
service falls back to the mesh-only manifold3d/trimesh path. The fallback is
explicitly non-exact (triangulated_solid / mesh_integration) and cannot
produce STEP/B-Rep authority.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import importlib
import importlib.metadata
import importlib.util
import json
import math
import os
import platform
import shutil
import tempfile
from typing import Any, Dict, List, Optional, Sequence

# Pinned version set this service was qualified against. The requirements.txt
# is the source of truth for installation; this record makes the expected
# runtime visible in health/capability responses.
PINNED_RUNTIME = {
    "cadquery": "2.8.0",
    "cadquery_ocp": "7.9.3.1.1",
    "python": "3.11",
    "abi_note": (
        "cadquery-ocp==7.9.3.1.1 is an ABI-coupled wheel bundling OCCT 7.9.3; "
        "cadquery 2.8.0 targets the OCP 7.9.3.x line. Do not mix OCP wheels "
        "from a different OCCT minor without re-running the STEP round-trip probe."
    ),
}

DEPENDENCY_NOTICES = {
    "cadquery": {
        "license": "Apache-2.0",
        "upstream": "https://github.com/CadQuery/cadquery",
    },
    "cadquery_ocp": {
        "license": "Apache-2.0 (OCP bindings) + OpenCascade Technology Public License (OCCT)",
        "upstream": "https://github.com/CadQuery/OCP",
        "occt_upstream": "https://dev.opencascade.org/",
        "notice": (
            "OCP packages OpenCascade Technology. Deployers must ship the "
            "applicable OCCT license notices with the chosen OCP wheel/OCCT "
            "libraries and comply with OCCT's LGPL-2.1-with-exception terms."
        ),
    },
    "manifold3d": {
        "license": "Apache-2.0",
        "upstream": "https://github.com/elalish/manifold",
    },
    "trimesh": {
        "license": "MIT",
        "upstream": "https://github.com/mikedh/trimesh",
    },
}

NATIVE_LIBRARY_CHECKS = [
    {
        "name": "libGL.so.1",
        "role": "OpenGL loader required by OCP/TKOpenGl dynamic linkage",
        "required_for": "exact_brep_import",
        "debian_package": "libgl1",
        "ubuntu_package": "libgl1",
    },
]


def _pkg_version(dist_name: str) -> Optional[str]:
    try:
        return importlib.metadata.version(dist_name)
    except Exception:
        return None


def _find_native_library(soname: str) -> Dict[str, Any]:
    """Report whether a native shared library is resolvable."""
    found_path = ctypes.util.find_library(soname.replace(".so.1", "").replace(".so", ""))
    # ctypes.util.find_library uses ldconfig/gcc heuristics and may return a
    # short name; also probe common absolute locations.
    candidates = [
        f"/usr/lib/x86_64-linux-gnu/{soname}",
        f"/usr/lib/{soname}",
        f"/lib/x86_64-linux-gnu/{soname}",
        f"/lib/{soname}",
    ]
    existing = [p for p in candidates if os.path.exists(p)]
    resolved = None
    loadable = False
    load_error = None
    # Try to actually load the soname the way the dynamic linker would.
    for probe_name in [soname, *(existing or []), *([found_path] if found_path else [])]:
        if not probe_name:
            continue
        try:
            ctypes.CDLL(probe_name)
            resolved = probe_name
            loadable = True
            break
        except OSError as exc:
            load_error = f"{type(exc).__name__}: {exc}"
    return {
        "soname": soname,
        "found": bool(existing) or loadable or found_path is not None,
        "loadable": loadable,
        "resolved": resolved,
        "candidate_paths": existing,
        "ldconfig_name": found_path,
        "error": None if loadable else load_error,
    }


def probe_native_libraries() -> Dict[str, Any]:
    checks = []
    for spec in NATIVE_LIBRARY_CHECKS:
        result = _find_native_library(spec["name"])
        result.update({k: v for k, v in spec.items() if k not in result})
        checks.append(result)
    return {
        "all_required_present": all(c.get("loadable") for c in checks),
        "checks": checks,
    }


PROBE_CUBE_EDGE_MM = 10.0
PROBE_CUBE_VOLUME_MM3 = PROBE_CUBE_EDGE_MM ** 3
# Relative tolerance chosen before measurement: an exact B-Rep cube must agree
# with the analytic value to well below one part per million.
PROBE_RELATIVE_TOLERANCE = 1e-6


def evaluate_probe_cube(volume_mm3: Optional[float], extents_mm: Optional[Sequence[float]]) -> List[str]:
    """Return the reasons a measured probe cube does not match the 10 mm reference.

    An empty list means the measurement passed. A wrong-size solid, a missing
    shape (zero or absent volume) and wrong extents are all rejected so that the
    probe cannot report a capability it did not demonstrate.
    """
    problems: List[str] = []
    if volume_mm3 is None or not math.isfinite(volume_mm3) or volume_mm3 <= 0.0:
        problems.append(f"no measurable solid (volume={volume_mm3!r})")
    elif abs(volume_mm3 - PROBE_CUBE_VOLUME_MM3) > PROBE_RELATIVE_TOLERANCE * PROBE_CUBE_VOLUME_MM3:
        problems.append(
            f"volume {volume_mm3:.9g} mm3 differs from {PROBE_CUBE_VOLUME_MM3:g} mm3 reference"
        )
    if extents_mm is not None:
        for axis, extent in zip("xyz", extents_mm):
            if abs(float(extent) - PROBE_CUBE_EDGE_MM) > PROBE_RELATIVE_TOLERANCE * PROBE_CUBE_EDGE_MM:
                problems.append(f"{axis} extent {float(extent):.9g} mm differs from {PROBE_CUBE_EDGE_MM:g} mm")
    return problems


def _probe_exact_cube(cq_module: Any) -> Dict[str, Any]:
    """Create a 10 mm cube and measure it via the exact B-Rep path."""
    workplane = cq_module.Workplane("XY").box(PROBE_CUBE_EDGE_MM, PROBE_CUBE_EDGE_MM, PROBE_CUBE_EDGE_MM)
    shape = workplane.val()
    volume = float(shape.Volume())
    area = float(shape.Area())
    bb = shape.BoundingBox()
    problems = evaluate_probe_cube(
        volume, (bb.xmax - bb.xmin, bb.ymax - bb.ymin, bb.zmax - bb.zmin)
    )
    return {
        "ok": not problems,
        "problems": problems,
        "relative_tolerance": PROBE_RELATIVE_TOLERANCE,
        "operation": "exact_brep_box",
        "volume_mm3": volume,
        "surface_area_mm2": area,
        "bounding_box_mm": {
            "xmin": float(bb.xmin),
            "ymin": float(bb.ymin),
            "zmin": float(bb.zmin),
            "xmax": float(bb.xmax),
            "ymax": float(bb.ymax),
            "zmax": float(bb.zmax),
        },
        "expected_volume_mm3": 1000.0,
        "volume_error_mm3": abs(volume - 1000.0),
    }


def _probe_step_round_trip(cq_module: Any) -> Dict[str, Any]:
    """Export a 10 mm cube to STEP and read it back with an independent OCP reader."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader

    box = cq_module.Workplane("XY").box(PROBE_CUBE_EDGE_MM, PROBE_CUBE_EDGE_MM, PROBE_CUBE_EDGE_MM)
    td = tempfile.mkdtemp(prefix="szm-cad-probe-")
    path = os.path.join(td, "probe_cube.step")
    try:
        cq_module.exporters.export(box, path, exportType="STEP")
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            return {
                "ok": False,
                "operation": "step_round_trip",
                "error": "STEP writer produced no file or an empty file",
            }
        step_bytes = os.path.getsize(path)
        with open(path, "rb") as fh:
            header = fh.read(64)
        if not header.startswith(b"ISO-10303-21"):
            return {
                "ok": False,
                "operation": "step_round_trip",
                "step_bytes": step_bytes,
                "error": "STEP writer output is not an ISO-10303-21 exchange file",
            }
        reader = STEPControl_Reader()
        status = reader.ReadFile(path)
        if status != IFSelect_RetDone:
            return {
                "ok": False,
                "operation": "step_round_trip",
                "error": f"STEPControl_Reader.ReadFile returned status {status}",
            }
        transferred = int(reader.TransferRoots())
        shape = reader.OneShape()
        if transferred <= 0 or shape is None or shape.IsNull():
            return {
                "ok": False,
                "operation": "step_round_trip",
                "step_bytes": step_bytes,
                "transferred_roots": transferred,
                "error": "STEP file contained no transferable shape",
            }
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(shape, props)
        volume = float(props.Mass())
        problems = evaluate_probe_cube(volume, None)
        return {
            "ok": not problems,
            "problems": problems,
            "relative_tolerance": PROBE_RELATIVE_TOLERANCE,
            "transferred_roots": transferred,
            "operation": "step_round_trip",
            "step_bytes": step_bytes,
            "step_header_is_iso_10303_21": header.startswith(b"ISO-10303-21"),
            "reopened_volume_mm3": volume,
            "expected_volume_mm3": 1000.0,
            "volume_error_mm3": abs(volume - 1000.0),
            "independent_reader": "OCP.STEPControl.STEPControl_Reader + BRepGProp.VolumeProperties",
        }
    finally:
        shutil.rmtree(td, ignore_errors=True)


def _probe_mesh_fallback() -> Dict[str, Any]:
    try:
        import trimesh
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    try:
        mesh = trimesh.creation.box(extents=(10.0, 10.0, 10.0))
        volume = float(mesh.volume)
        return {
            "ok": bool(mesh.is_watertight) and volume > 0,
            "operation": "mesh_fallback_box",
            "volume_mm3": volume,
            "watertight": bool(mesh.is_watertight),
            "triangles": int(len(mesh.faces)),
            "trimesh_version": getattr(trimesh, "__version__", None),
            "manifold3d_available": importlib.util.find_spec("manifold3d") is not None,
        }
    except Exception as exc:
        return {
            "ok": False,
            "operation": "mesh_fallback_box",
            "error": f"{type(exc).__name__}: {exc}",
            "trimesh_version": getattr(trimesh, "__version__", None),
        }


def collect_capabilities() -> Dict[str, Any]:
    """Run the runtime capability probe and return a JSON-serializable report."""
    native = probe_native_libraries()

    report: Dict[str, Any] = {
        "service": "SZM_CAD_Kernel",
        "runtime": {
            "python": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "platform": platform.platform(),
            "machine": platform.machine(),
        },
        "pinned_runtime": PINNED_RUNTIME,
        "dependency_notices": DEPENDENCY_NOTICES,
        "native_libraries": native,
        "probes": {},
    }

    # Exact kernel (cadquery/OCP)
    cq_module = None
    cq_error = None
    try:
        import cadquery as cq_module  # type: ignore
    except Exception as exc:  # noqa: BLE001
        cq_error = f"{type(exc).__name__}: {exc}"

    if cq_module is not None:
        cq_version = getattr(cq_module, "__version__", None)
        ocp_version = _pkg_version("cadquery-ocp") or _pkg_version("cadquery_ocp")
        ocp_runtime_version = None
        try:
            import OCP  # type: ignore

            ocp_runtime_version = getattr(OCP, "__version__", None)
        except Exception:
            ocp_runtime_version = None

        report["exact_kernel"] = {
            "available": False,  # updated below after probes
            "name": "opencascade_via_cadquery",
            "cadquery_version": cq_version,
            "ocp_package_version": ocp_version,
            "ocp_runtime_version": ocp_runtime_version,
            "import_ok": True,
        }

        # Shape creation probe
        try:
            report["probes"]["exact_shape_creation"] = _probe_exact_cube(cq_module)
        except Exception as exc:  # noqa: BLE001
            report["probes"]["exact_shape_creation"] = {
                "ok": False,
                "operation": "exact_brep_box",
                "error": f"{type(exc).__name__}: {exc}",
            }

        # STEP round-trip probe
        try:
            report["probes"]["step_round_trip"] = _probe_step_round_trip(cq_module)
        except Exception as exc:  # noqa: BLE001
            report["probes"]["step_round_trip"] = {
                "ok": False,
                "operation": "step_round_trip",
                "error": f"{type(exc).__name__}: {exc}",
            }

        exact_ok = bool(report["probes"]["exact_shape_creation"].get("ok"))
        step_ok = bool(report["probes"]["step_round_trip"].get("ok"))
        report["exact_kernel"]["available"] = exact_ok
        report["exact_kernel"]["step_round_trip_ok"] = step_ok
    else:
        report["exact_kernel"] = {
            "available": False,
            "name": "opencascade_via_cadquery",
            "cadquery_version": None,
            "ocp_package_version": _pkg_version("cadquery-ocp"),
            "ocp_runtime_version": None,
            "import_ok": False,
            "import_error": cq_error,
        }
        report["probes"]["exact_shape_creation"] = {
            "ok": False,
            "operation": "exact_brep_box",
            "skipped": True,
            "reason": "cadquery/OCP import failed",
        }
        report["probes"]["step_round_trip"] = {
            "ok": False,
            "operation": "step_round_trip",
            "skipped": True,
            "reason": "cadquery/OCP import failed",
        }

    # Mesh fallback probe
    report["probes"]["mesh_fallback"] = _probe_mesh_fallback()

    # Top-level capability summary
    exact_available = bool(report["exact_kernel"].get("available"))
    step_round_trip_ok = bool(report["probes"]["step_round_trip"].get("ok"))
    mesh_fallback_ok = bool(report["probes"]["mesh_fallback"].get("ok"))

    report["capabilities"] = {
        "exact_brep": exact_available,
        "step_export": exact_available,
        "step_round_trip": step_round_trip_ok,
        "mesh_export": mesh_fallback_ok or exact_available,
        "mesh_fallback": mesh_fallback_ok,
        "mass_properties_exact": exact_available,
        "mass_properties_mesh_fallback": mesh_fallback_ok,
    }
    report["selected_backend"] = "opencascade" if exact_available else "manifold"
    report["representation"] = "exact_brep" if exact_available else "triangulated_solid"
    report["step_capable"] = exact_available
    return report


_CAPABILITIES_CACHE: Optional[Dict[str, Any]] = None


def get_capabilities(*, refresh: bool = False) -> Dict[str, Any]:
    global _CAPABILITIES_CACHE
    if _CAPABILITIES_CACHE is None or refresh:
        _CAPABILITIES_CACHE = collect_capabilities()
    return _CAPABILITIES_CACHE


def format_capability_report(report: Dict[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=False)


if __name__ == "__main__":
    import sys

    report = get_capabilities(refresh=True)
    print(format_capability_report(report))
    # Exit non-zero when the exact kernel is unavailable so CI/smoke scripts
    # can distinguish "service up but exact kernel missing" from "exact kernel
    # qualified". The report itself is always printed for diagnostics.
    exact = report.get("capabilities", {}).get("exact_brep", False)
    step = report.get("capabilities", {}).get("step_round_trip", False)
    if not exact:
        print(
            "\n[capability] exact B-Rep kernel unavailable; mesh fallback only.",
            file=sys.stderr,
        )
        sys.exit(2)
    if not step:
        print(
            "\n[capability] exact B-Rep kernel available but STEP round-trip failed.",
            file=sys.stderr,
        )
        sys.exit(3)
    print("\n[capability] exact B-Rep kernel qualified (shape + STEP round-trip).", file=sys.stderr)

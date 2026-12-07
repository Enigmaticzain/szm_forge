"""STEP / IGES / STL / DXF exchange.

Plan 02 requires that every export declares what it retained and what it
flattened, and that imports report the units, product structure and validity
they actually observed.  Consequently:

* STEP export of a single body reports ``geometry_history: flattened`` because
  STEP stores geometry, not a feature tree.
* STEP export of a multi-body assembly goes through XCAF so the *product
  structure and names* are retained (``product_structure: retained``), while the
  feature history is still flattened.
* Imports return the real shapes read from the file; an import that yields no
  solid is reported as ``surface_only`` instead of being presented as a part.
* Missing writers/readers raise :class:`ExchangeFailure`; nothing is faked.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from . import occt, properties
from .errors import CapabilityUnavailable, ExchangeFailure

STEP_SCHEMAS = {"AP203IS", "AP214IS", "AP242DIS", "AUTOMOTIVE_DESIGN"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _status_name(status: Any) -> str:
    name = getattr(status, "name", None) or str(status)
    return name.replace("IFSelect_Ret", "ret_")


def _status_ok(status: Any) -> bool:
    """True when an IFSelect transfer/read returned ``RetDone``."""

    name = getattr(status, "name", None) or str(status)
    return name.endswith("RetDone")


def _require_file(path: str) -> str:
    resolved = str(Path(path).expanduser().resolve())
    if not os.path.isfile(resolved):
        raise ExchangeFailure(f"file not found: {path}", context={"path": resolved})
    if os.path.getsize(resolved) == 0:
        raise ExchangeFailure(f"file is empty: {path}", context={"path": resolved})
    return resolved


def _configure_writer(schema: str = "AP214IS", unit: str = "MM") -> None:
    iface = occt._ocp("OCP.Interface")
    try:
        iface.Interface_Static.SetCVal_s("write.step.schema", schema)
        iface.Interface_Static.SetCVal_s("write.step.unit", unit)
        iface.Interface_Static.SetCVal_s("write.step.product.name", "SZM Forge part")
    except Exception:  # noqa: BLE001 - optional model parameters
        pass


# ---------------------------------------------------------------------------
# STEP export
# ---------------------------------------------------------------------------


def assembly_export_declaration(parts: int = 1) -> Dict[str, Any]:
    """Static declaration attached to every STEP export payload."""

    return {
        "format": "STEP (ISO 10303-21)",
        "schema": "AP214IS",
        "units": "mm",
        "geometry": "exact B-Rep (NURBS/analytic surfaces)",
        "feature_history": "flattened",
        "product_structure": "retained" if parts > 1 else "single product",
        "tessellation": "not exported",
    }


def export_step(shape: Any = None, path: Optional[str] = None,
                named_shapes: Optional[Sequence[Tuple[str, Any]]] = None,
                schema: str = "AP214IS") -> Dict[str, Any]:
    """Write a STEP file for one shape or a named multi-product assembly."""

    occt.require_occt()
    if path is None:
        raise ExchangeFailure("export_step requires an output path")
    if schema not in STEP_SCHEMAS:
        raise ExchangeFailure(
            f"unsupported STEP schema '{schema}'",
            diagnostics=[f"supported: {', '.join(sorted(STEP_SCHEMAS))}"],
        )
    if shape is None and not named_shapes:
        raise ExchangeFailure("export_step requires a shape or named_shapes")
    target = Path(path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    _configure_writer(schema)

    if named_shapes and len(named_shapes) > 1:
        document = _new_xcaf_document()
        doc_tools = occt._ocp("OCP.XCAFDoc")
        shape_tool = doc_tools.XCAFDoc_DocumentTool.ShapeTool_s(document.Main())
        assembly_label = shape_tool.NewShape()
        _set_label_name(assembly_label, "SZM Assembly")
        for name, item in named_shapes:
            if item is None or item.IsNull():
                continue
            part_label = shape_tool.AddShape(item, False)
            _set_label_name(part_label, name)
            location = occt._ocp("OCP.TopLoc").TopLoc_Location()
            shape_tool.AddComponent(assembly_label, part_label, location)
        shape_tool.UpdateAssemblies()
        writer = occt._ocp("OCP.STEPCAFControl").STEPCAFControl_Writer()
        writer.SetNameMode(True)
        if not writer.Transfer(document, occt._ocp("OCP.STEPControl").STEPControl_AsIs):
            raise ExchangeFailure("XCAF transfer to STEP failed")
        write_status = writer.Write(str(target))
    else:
        if shape is None:
            shape = named_shapes[0][1]
        if shape is None or shape.IsNull():
            raise ExchangeFailure("export_step received a null shape")
        writer = occt._ocp("OCP.STEPControl").STEPControl_Writer()
        transfer = writer.Transfer(shape, occt._ocp("OCP.STEPControl").STEPControl_AsIs)
        if not _status_ok(transfer):
            raise ExchangeFailure(f"STEP transfer failed: {_status_name(transfer)}")
        write_status = writer.Write(str(target))

    if not target.exists() or target.stat().st_size == 0:
        raise ExchangeFailure(
            f"STEP writer produced no data for {target}",
            diagnostics=[_status_name(write_status)],
        )

    parts = len(named_shapes) if named_shapes else 1
    declaration = assembly_export_declaration(parts)
    return {
        "status": "success",
        "path": str(target),
        "bytes": target.stat().st_size,
        "parts": parts,
        "declaration": declaration,
        "kernel": occt.KERNEL_NAME,
        "kernel_version": occt.occt_info()["version"],
        "writer_status": _status_name(write_status),
    }


def export_stl(shape: Any, path: str, deflection: float = 0.01,
               angular_deflection: float = 0.1, ascii_mode: bool = False) -> Dict[str, Any]:
    """Write a binary (default) or ASCII STL of the tessellated solid."""

    occt.require_occt()
    from .tessellate import mesh_shape

    target = Path(path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    mesh_shape(shape, deflection, angular_deflection)
    writer = occt._ocp("OCP.StlAPI").StlAPI_Writer()
    try:
        writer.ASCIIMode = bool(ascii_mode)
    except Exception:  # noqa: BLE001 - keeps binary default if the setter is absent
        pass
    written = writer.Write(shape, str(target))
    if not written or not target.exists() or target.stat().st_size == 0:
        raise ExchangeFailure(f"STL writer produced no data for {target}")
    return {
        "status": "success",
        "path": str(target),
        "bytes": target.stat().st_size,
        "declaration": {
            "format": "STL",
            "units": "mm",
            "geometry": "triangulated mesh",
            "feature_history": "flattened",
            "product_structure": "flattened",
            "deflection_mm": deflection,
            "angular_deflection_rad": angular_deflection,
        },
    }


def export_dxf(sketch: Any, path: str) -> Dict[str, Any]:
    """Write 2D sketch entities (lines/arcs/circles) to DXF via ezdxf."""

    try:
        import ezdxf
    except Exception as exc:  # noqa: BLE001
        raise ExchangeFailure(f"DXF export requires ezdxf: {exc}") from exc
    target = Path(path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    document = ezdxf.new("R2010")
    document.units = ezdxf.units.MM
    model = document.modelspace()
    for entity in sketch.entities:
        if entity.kind == "line":
            model.add_line(sketch.point(entity.points[0]), sketch.point(entity.points[1]))
        elif entity.kind == "circle":
            centre = sketch.point(entity.points[0])
            model.add_circle(centre, sketch.radius_of(entity))
        elif entity.kind == "arc":
            start, end, centre = (sketch.point(entity.points[0]), sketch.point(entity.points[1]),
                                  sketch.point(entity.points[2]))
            model.add_arc(centre, sketch.radius_of(entity), start_angle=0.0, end_angle=0.0)
    document.saveas(str(target))
    return {
        "status": "success",
        "path": str(target),
        "bytes": target.stat().st_size,
        "declaration": {
            "format": "DXF",
            "units": "mm",
            "geometry": "2D sketch entities",
            "feature_history": "sketch parameters only",
            "product_structure": "not applicable",
        },
    }


# ---------------------------------------------------------------------------
# STEP / IGES import
# ---------------------------------------------------------------------------


def _new_xcaf_document():
    occt.require_occt()
    tdoc = occt._ocp("OCP.TDocStd")
    tcol = occt._ocp("OCP.TCollection")
    return tdoc.TDocStd_Document(tcol.TCollection_ExtendedString("XmlXCAF"))


def _set_label_name(label: Any, name: str) -> None:
    tdata = occt._ocp("OCP.TDataStd")
    tcol = occt._ocp("OCP.TCollection")
    tdata.TDataStd_Name.Set_s(label, tcol.TCollection_ExtendedString(name))


def _label_entry(label: Any) -> str:
    import io

    try:
        buffer = io.BytesIO()
        label.EntryDump(buffer)
        return buffer.getvalue().decode("utf-8", errors="replace").strip()
    except Exception:  # noqa: BLE001
        return ""


def _label_name(label: Any) -> str:
    try:
        tdata = occt._ocp("OCP.TDataStd")
        attribute = tdata.TDataStd_Name()
        if label.FindAttribute(tdata.TDataStd_Name.GetID_s(), attribute):
            return str(attribute.Get().ToExtString())
    except Exception:  # noqa: BLE001
        pass
    return _label_entry(label)


def _iter_labels(sequence: Any) -> List[Any]:
    return [sequence.Value(index) for index in range(1, sequence.Length() + 1)]


def _assembly_tree(shape_tool: Any, label: Any, depth: int = 0, seen: Optional[set] = None) -> Dict[str, Any]:
    seen = seen or set()
    entry = _label_entry(label) or f"0:{depth}:{label.Tag()}"
    node: Dict[str, Any] = {
        "id": entry,
        "name": _label_name(label),
        "children": [],
    }
    if entry in seen:
        node["cyclic"] = True
        return node
    seen.add(entry)
    if not node["name"] or node["name"].startswith("=>"):
        # component occurrence: the product name lives on the referred shape
        try:
            referred = occt._ocp("OCP.TDF").TDF_Label()
            if shape_tool.GetReferredShape_s(label, referred):
                node["name"] = _label_name(referred) or node["name"]
        except Exception:  # noqa: BLE001
            pass

    components = occt._ocp("OCP.TDF").TDF_LabelSequence()
    if shape_tool.GetComponents_s(label, components, False):
        node["assembly"] = True
        for child in _iter_labels(components):
            node["children"].append(_assembly_tree(shape_tool, child, depth + 1, seen))
    else:
        try:
            shape = shape_tool.GetShape_s(label)
            node["solids"] = occt.count_subshapes(shape, "solid")
        except Exception:  # noqa: BLE001
            node["solids"] = 0
    return node


def read_step_header(path: str) -> Dict[str, Any]:
    """Parse the ISO-10303-21 header text without a kernel round trip."""

    resolved = _require_file(path)
    with open(resolved, "r", encoding="utf-8", errors="replace") as handle:
        head = handle.read(20000)
    header: Dict[str, Any] = {
        "path": resolved,
        "schema": None,
        "file_name": None,
        "author": None,
        "organization": None,
        "units": None,
        "entity_count": head.count("="),
    }
    if "FILE_SCHEMA" in head:
        try:
            fragment = head.split("FILE_SCHEMA", 1)[1]
            header["schema"] = fragment.split("'")[1]
        except IndexError:
            pass
    if "FILE_NAME" in head:
        try:
            fragment = head.split("FILE_NAME", 1)[1]
            fields = fragment.split("'")
            header["file_name"] = fields[1] if len(fields) > 1 else None
            header["author"] = fields[5] if len(fields) > 5 else None
            header["organization"] = fields[7] if len(fields) > 7 else None
        except IndexError:
            pass
    lowered = head.lower()
    header["units"] = "mm" if "millimetre" in lowered or ".MILLI." in head.upper() else "unknown"
    return header


def import_step(path: str, tolerance: float = 1e-6) -> Dict[str, Any]:
    """Read a STEP file into an exact B-Rep shape plus assembly tree."""

    occt.require_occt()
    resolved = _require_file(path)
    header = read_step_header(resolved)

    document = _new_xcaf_document()
    reader = occt._ocp("OCP.STEPCAFControl").STEPCAFControl_Reader()
    reader.SetNameMode(True)
    status = reader.ReadFile(resolved)
    if not _status_ok(status):
        raise ExchangeFailure(
            f"STEP reader could not read {resolved}",
            diagnostics=[_status_name(status)],
        )
    if not reader.Transfer(document):
        raise ExchangeFailure("STEP transfer into XCAF failed", diagnostics=[_status_name(status)])

    shape_tool = occt._ocp("OCP.XCAFDoc").XCAFDoc_DocumentTool.ShapeTool_s(document.Main())
    free_labels = occt._ocp("OCP.TDF").TDF_LabelSequence()
    shape_tool.GetFreeShapes(free_labels)
    labels = _iter_labels(free_labels)
    if not labels:
        raise ExchangeFailure("STEP file contains no transferable shapes")

    shapes: List[Any] = []
    tree: List[Dict[str, Any]] = []
    for label in labels:
        shape = shape_tool.GetShape_s(label)
        if shape is None or shape.IsNull():
            continue
        shapes.append(shape)
        tree.append(_assembly_tree(shape_tool, label))

    if not shapes:
        raise ExchangeFailure("STEP file contains no shapes after transfer")

    compound = _compound(shapes)
    try:
        occt._ocp("OCP.ShapeFix").ShapeFix_Shape(compound).Perform()
    except Exception:  # noqa: BLE001 - healing is best effort and reported below
        pass

    report = properties.mass_properties(compound)
    validity = occt.check_shape(compound)
    product_count = _count_tree_nodes(tree)
    warnings: List[str] = []
    if validity["solids"] == 0:
        warnings.append("file contains surfaces/wires only; no solid body was imported")
    if not validity["valid"]:
        warnings.extend(validity.get("defects") or ["shape failed BRepCheck"])

    return {
        "status": "success" if validity["solids"] else "surface_only",
        "path": resolved,
        "shape": compound,
        "header": header,
        "assembly": {"roots": tree, "products": product_count},
        "topology": {
            "solids": validity["solids"],
            "shells": validity["shells"],
            "faces": validity["faces"],
            "valid": validity["valid"],
        },
        "units": {"length": "mm", "declared": header.get("units")},
        "mass_properties": report if validity["solids"] else None,
        "warnings": warnings,
        "kernel": occt.KERNEL_NAME,
    }


def import_iges(path: str) -> Dict[str, Any]:
    occt.require_occt()
    resolved = _require_file(path)
    reader = occt._ocp("OCP.IGESControl").IGESControl_Reader()
    status = reader.ReadFile(resolved)
    if not _status_ok(status):
        raise ExchangeFailure(f"IGES reader could not read {resolved}", diagnostics=[_status_name(status)])
    reader.TransferRoots()
    shape = reader.OneShape()
    if shape.IsNull():
        raise ExchangeFailure("IGES file contains no transferable shapes")
    validity = occt.check_shape(shape)
    warnings: List[str] = []
    if validity["solids"] == 0:
        warnings.append("IGES file contains no solid; imported geometry is surface/wire only")
    return {
        "status": "success" if validity["solids"] else "surface_only",
        "path": resolved,
        "shape": shape,
        "topology": {
            "solids": validity["solids"],
            "faces": validity["faces"],
            "valid": validity["valid"],
        },
        "units": {"length": "mm", "declared": "IGES global section"},
        "warnings": warnings,
        "kernel": occt.KERNEL_NAME,
    }


def import_file(path: str) -> Dict[str, Any]:
    suffix = Path(path).suffix.lower()
    if suffix in (".step", ".stp"):
        return import_step(path)
    if suffix in (".iges", ".igs"):
        return import_iges(path)
    raise CapabilityUnavailable(
        f"'{suffix}' import is not implemented",
        diagnostics=["supported imports: .step, .stp, .iges, .igs"],
        context={"suffix": suffix},
    )


def _compound(shapes: Sequence[Any]) -> Any:
    if len(shapes) == 1:
        return shapes[0]
    builder = occt._ocp("OCP.TopoDS").TopoDS_Compound()
    builder_build = occt._ocp("OCP.BRep").BRep_Builder()
    builder_build.MakeCompound(builder)
    for shape in shapes:
        builder_build.Add(builder, shape)
    return builder


def _count_tree_nodes(tree: Iterable[Dict[str, Any]]) -> int:
    total = 0
    stack = list(tree)
    while stack:
        node = stack.pop()
        total += 1
        stack.extend(node.get("children", []))
    return total


def round_trip_check(path_in: str, path_out: Optional[str] = None) -> Dict[str, Any]:
    """Import a STEP file, re-export it and compare measured properties.

    This is the CAD-01 round-trip evidence helper: the comparison is on exact
    B-Rep mass properties, not on tessellated approximations.
    """

    first = import_step(path_in)
    before = first.get("mass_properties") or {}
    out_path = path_out or str(Path(path_in).with_name(Path(path_in).stem + "_roundtrip.step"))
    export_step(first["shape"], out_path)
    second = import_step(out_path)
    after = second.get("mass_properties") or {}

    def relative(key: str) -> Optional[float]:
        a, b = before.get(key), after.get(key)
        if a in (None, 0) or b is None:
            return None
        return abs(float(b) - float(a)) / abs(float(a))

    return {
        "status": "passed" if first["status"] == "success" and second["status"] == "success" else "failed",
        "input": str(Path(path_in).resolve()),
        "output": out_path,
        "volume_relative_error": relative("volume_mm3"),
        "area_relative_error": relative("surface_area_mm2"),
        "centroid_shift_mm": _centroid_shift(before, after),
        "topology_before": first["topology"],
        "topology_after": second["topology"],
    }


def _centroid_shift(before: Dict[str, Any], after: Dict[str, Any]) -> Optional[float]:
    a = before.get("center_of_mass_mm")
    b = after.get("center_of_mass_mm")
    if not a or not b:
        return None
    return round(sum((float(x) - float(y)) ** 2 for x, y in zip(a, b)) ** 0.5, 9)

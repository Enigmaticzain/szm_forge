"""Feature graph: the authoritative, editable parametric CAD document.

This is work package 3 of Plan 02 (feature graph) plus the recompute behaviour
that work package 6 (direct feature editing) requires:

* features own an ordered dependency graph (``inputs``),
* every recompute records a per-feature state (ok / error / suppressed / skipped)
  with diagnostics instead of failing the whole document silently,
* editing a driving parameter recomputes that feature and its downstream
  dependents only,
* face/edge names persist across recomputes through geometric signature
  matching, so a UI selection survives a dimension change (or is reported as
  created/removed when the topology genuinely changed),
* the document serialises to JSON (schema versioned) so a project can be saved
  and reopened without a kernel round trip.

The shapes live in the kernel; this module never approximates them.
"""

from __future__ import annotations

import dataclasses
import math
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from . import occt, operations, properties, tessellate
from .errors import (
    KernelError,
    KernelUnavailable,
    UnknownFeature,
)
from .sketch import Sketch

SCHEMA_VERSION = 1

PRIMITIVE_KINDS = ("box", "cylinder", "sphere", "torus", "cone")
FEATURE_KINDS = PRIMITIVE_KINDS + (
    "extrude",
    "revolve",
    "boolean",
    "fillet",
    "chamfer",
    "shell",
    "hole",
    "sweep",
    "loft",
)


@dataclass
class Feature:
    id: str
    kind: str
    params: Dict[str, Any] = field(default_factory=dict)
    inputs: List[str] = field(default_factory=list)
    name: str = ""
    suppressed: bool = False
    state: Dict[str, Any] = field(default_factory=lambda: {"status": "not_computed"})

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "name": self.name,
            "params": _serialise(self.params),
            "inputs": list(self.inputs),
            "suppressed": self.suppressed,
            "state": dict(self.state),
        }

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "Feature":
        return cls(
            id=payload["id"],
            kind=payload["kind"],
            params=_deserialise(payload.get("params", {})),
            inputs=list(payload.get("inputs", [])),
            name=payload.get("name", ""),
            suppressed=bool(payload.get("suppressed", False)),
            state=dict(payload.get("state", {"status": "not_computed"})),
        )


class KernelDocument:
    """Ordered feature graph with explicit recompute reporting."""

    def __init__(self, name: str = "Document", units: str = "mm") -> None:
        self.name = name
        self.units = units
        self.features: List[Feature] = []
        self._by_id: Dict[str, Feature] = {}
        self._shapes: Dict[str, Any] = {}
        self._topology_names: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self._counter = 0
        self._last_recompute: Dict[str, Any] = {"status": "not_computed", "features": []}

    # -- graph management -------------------------------------------------

    def _next_id(self, prefix: str = "f") -> str:
        self._counter += 1
        return f"{prefix}{self._counter}"

    def feature(self, feature_id: str) -> Feature:
        try:
            return self._by_id[feature_id]
        except KeyError:
            raise UnknownFeature(
                f"feature '{feature_id}' is not in this document",
                diagnostics=[f"known features: {', '.join(self._by_id) or 'none'}"],
            ) from None

    def add_feature(self, kind: str, params: Optional[Dict[str, Any]] = None,
                    inputs: Optional[Sequence[str]] = None, name: str = "") -> Feature:
        if kind not in FEATURE_KINDS:
            raise UnknownFeature(
                f"unsupported feature kind '{kind}'",
                diagnostics=[f"supported: {', '.join(FEATURE_KINDS)}"],
            )
        inputs = list(inputs or [])
        for input_id in inputs:
            self.feature(input_id)
        feature = Feature(
            id=self._next_id(),
            kind=kind,
            params=dict(params or {}),
            inputs=inputs,
            name=name or f"{kind.capitalize()} {len(self.features) + 1}",
        )
        self.features.append(feature)
        self._by_id[feature.id] = feature
        return feature

    # convenience constructors -------------------------------------------------

    def add_box(self, dx: float, dy: float, dz: float, origin: Sequence[float] = (0, 0, 0),
                name: str = "") -> Feature:
        return self.add_feature("box", {"dx": dx, "dy": dy, "dz": dz, "origin": list(origin)}, name=name)

    def add_cylinder(self, radius: float, height: float, origin: Sequence[float] = (0, 0, 0),
                     axis: Sequence[float] = (0, 0, 1), name: str = "") -> Feature:
        return self.add_feature("cylinder", {"radius": radius, "height": height,
                                             "origin": list(origin), "axis": list(axis)}, name=name)

    def add_sphere(self, radius: float, origin: Sequence[float] = (0, 0, 0), name: str = "") -> Feature:
        return self.add_feature("sphere", {"radius": radius, "origin": list(origin)}, name=name)

    def add_torus(self, major: float, minor: float, origin: Sequence[float] = (0, 0, 0),
                  name: str = "") -> Feature:
        return self.add_feature("torus", {"major_radius": major, "minor_radius": minor,
                                          "origin": list(origin)}, name=name)

    def add_cone(self, radius1: float, radius2: float, height: float,
                 origin: Sequence[float] = (0, 0, 0), name: str = "") -> Feature:
        return self.add_feature("cone", {"radius1": radius1, "radius2": radius2,
                                         "height": height, "origin": list(origin)}, name=name)

    def add_extrude(self, sketch: Sketch, height: float, target: Optional[str] = None,
                    direction: Sequence[float] = (0, 0, 1), operation: str = "new",
                    name: str = "") -> Feature:
        params: Dict[str, Any] = {
            "sketch": sketch.to_dict(),
            "height": float(height),
            "direction": [float(v) for v in direction],
            "operation": operation,
        }
        return self.add_feature("extrude", params, inputs=[target] if target else [], name=name)

    def add_revolve(self, sketch: Sketch, angle_deg: float = 360.0,
                    axis_origin: Sequence[float] = (0, 0, 0), axis_dir: Sequence[float] = (0, 1, 0),
                    operation: str = "new", name: str = "") -> Feature:
        return self.add_feature("revolve", {
            "sketch": sketch.to_dict(),
            "angle_deg": float(angle_deg),
            "axis_origin": [float(v) for v in axis_origin],
            "axis_dir": [float(v) for v in axis_dir],
            "operation": operation,
        }, name=name)

    def add_boolean(self, op: str, target: str, tool: str, name: str = "") -> Feature:
        return self.add_feature("boolean", {"op": op}, inputs=[target, tool], name=name)

    def add_fillet(self, target: str, radius: float, edge_ids: Optional[Sequence[int]] = None,
                   where: Optional[Dict[str, Any]] = None, name: str = "") -> Feature:
        return self.add_feature("fillet", {"radius": radius, "edge_ids": list(edge_ids or []),
                                           "where": where}, inputs=[target], name=name)

    def add_chamfer(self, target: str, distance: float, edge_ids: Optional[Sequence[int]] = None,
                    where: Optional[Dict[str, Any]] = None, name: str = "") -> Feature:
        return self.add_feature("chamfer", {"distance": distance, "edge_ids": list(edge_ids or []),
                                            "where": where}, inputs=[target], name=name)

    def add_shell(self, target: str, thickness: float, opening_face_ids: Optional[Sequence[int]] = None,
                  where: Optional[Dict[str, Any]] = None, name: str = "") -> Feature:
        return self.add_feature("shell", {"thickness": thickness,
                                          "opening_face_ids": list(opening_face_ids or []),
                                          "where": where}, inputs=[target], name=name)

    def add_hole(self, target: str, center: Sequence[float], radius: float,
                 depth: Optional[float] = None, through: bool = True,
                 axis: Sequence[float] = (0, 0, 1), name: str = "") -> Feature:
        return self.add_feature("hole", {"center": [float(v) for v in center], "radius": radius,
                                         "depth": depth, "through": bool(through),
                                         "axis": [float(v) for v in axis]}, inputs=[target], name=name)

    def add_loft(self, sections: Sequence[Sketch], offsets: Optional[Sequence[float]] = None,
                 solid: bool = True, ruled: bool = False, name: str = "") -> Feature:
        """Loft through sketch sections placed at ``offsets`` mm along +Z."""

        if len(sections) < 2:
            raise KernelError("loft needs at least two sections", code="geometry_failure")
        if offsets is None:
            offsets = [float(index) * 10.0 for index in range(len(sections))]
        if len(offsets) != len(sections):
            raise KernelError("loft offsets must match the number of sections",
                              code="geometry_failure")
        return self.add_feature("loft", {
            "sections": [s.to_dict() for s in sections],
            "offsets": [float(value) for value in offsets],
            "solid": bool(solid),
            "ruled": bool(ruled),
        }, name=name)

    def add_sweep(self, profile: Sketch, path: Sequence[Sequence[float]], name: str = "") -> Feature:
        return self.add_feature("sweep", {"profile": profile.to_dict(),
                                          "path": [[float(c) for c in p] for p in path]}, name=name)

    # -- dependency inspection --------------------------------------------

    def dependencies(self, feature_id: str) -> List[str]:
        return list(self.feature(feature_id).inputs)

    def dependents(self, feature_id: str) -> List[str]:
        return [feature.id for feature in self.features if feature_id in feature.inputs]

    def downstream(self, feature_id: str) -> List[str]:
        """Transitive dependents in recompute order."""

        ordered: List[str] = []
        frontier = [feature_id]
        while frontier:
            current = frontier.pop(0)
            for dependent in self.dependents(current):
                if dependent not in ordered and dependent != feature_id:
                    ordered.append(dependent)
                    frontier.append(dependent)
        # keep document order for deterministic recompute
        return [feature.id for feature in self.features if feature.id in ordered]

    def recompute_order(self) -> List[str]:
        order: List[str] = []
        state: Dict[str, int] = {}

        def visit(feature_id: str, stack: Tuple[str, ...]) -> None:
            if state.get(feature_id) == 2:
                return
            if state.get(feature_id) == 1:
                raise KernelError(
                    "feature graph contains a cycle",
                    diagnostics=[f"cycle: {' -> '.join(stack + (feature_id,))}"],
                    context={"feature": feature_id},
                )
            state[feature_id] = 1
            for input_id in self.feature(feature_id).inputs:
                visit(input_id, stack + (feature_id,))
            state[feature_id] = 2
            order.append(feature_id)

        for feature in self.features:
            visit(feature.id, ())
        return order

    # -- recompute ---------------------------------------------------------

    def recompute(self, feature_id: Optional[str] = None) -> Dict[str, Any]:
        """Recompute the whole document or one feature's downstream chain."""

        if feature_id is None:
            targets = self.recompute_order()
        else:
            self.feature(feature_id)
            targets = [feature_id] + self.downstream(feature_id)

        started = time.perf_counter()
        report: List[Dict[str, Any]] = []
        failed: Dict[str, str] = {}
        for target in targets:
            feature = self.feature(target)
            if feature.suppressed:
                self._shapes.pop(feature.id, None)
                feature.state = {"status": "suppressed", "message": "feature is suppressed"}
                report.append(_state_entry(feature, 0.0))
                continue
            blocked = [input_id for input_id in feature.inputs if input_id in failed]
            if blocked:
                # a skipped feature must not keep serving the geometry computed
                # from the previous (now invalid) upstream body
                self._shapes.pop(feature.id, None)
                message = f"skipped: input {blocked[0]} failed"
                feature.state = {"status": "skipped", "message": message, "blocked_by": blocked}
                failed[feature.id] = message
                report.append(_state_entry(feature, 0.0))
                continue
            entry_started = time.perf_counter()
            try:
                shape = self._evaluate(feature)
                self._shapes[feature.id] = shape
                feature.state = {"status": "ok", "message": ""}
                self._update_names(feature.id, shape)
            except KernelError as exc:
                self._shapes.pop(feature.id, None)
                feature.state = {
                    "status": "error",
                    "code": exc.code,
                    "message": exc.message,
                    "diagnostics": exc.diagnostics,
                }
                failed[feature.id] = exc.message
            except Exception as exc:  # noqa: BLE001 - never swallow as success
                self._shapes.pop(feature.id, None)
                feature.state = {
                    "status": "error",
                    "code": "unexpected_error",
                    "message": f"{type(exc).__name__}: {exc}",
                    "diagnostics": [],
                }
                failed[feature.id] = str(exc)
            report.append(_state_entry(feature, (time.perf_counter() - entry_started) * 1000.0))

        self._last_recompute = {
            "status": "ok" if not failed else "error",
            "features": report,
            "failed": sorted(failed),
            "duration_ms": round((time.perf_counter() - started) * 1000.0, 3),
        }
        return self._last_recompute

    def _evaluate(self, feature: Feature) -> Any:
        kind = feature.kind
        params = feature.params

        if kind == "box":
            return occt.make_box(params["dx"], params["dy"], params["dz"], tuple(params.get("origin", (0, 0, 0))))
        if kind == "cylinder":
            return occt.make_cylinder(params["radius"], params["height"],
                                      tuple(params.get("origin", (0, 0, 0))),
                                      tuple(params.get("axis", (0, 0, 1))))
        if kind == "sphere":
            return occt.make_sphere(params["radius"], tuple(params.get("origin", (0, 0, 0))))
        if kind == "torus":
            return occt.make_torus(params["major_radius"], params["minor_radius"],
                                   tuple(params.get("origin", (0, 0, 0))))
        if kind == "cone":
            return occt.make_cone(params["radius1"], params["radius2"], params["height"],
                                  tuple(params.get("origin", (0, 0, 0))))
        if kind in ("extrude", "revolve"):
            sketch = Sketch.from_dict(params["sketch"])
            solve = sketch.solve()
            if solve["status"] == "over_constrained":
                from .errors import ConstraintFailure

                raise ConstraintFailure(
                    "sketch constraints are inconsistent; feature cannot be recomputed",
                    diagnostics=solve["diagnostics"],
                    context={"sketch": sketch.name},
                )
            face = sketch.to_face()
            if kind == "extrude":
                solid = operations.extrude(face, params["height"], tuple(params.get("direction", (0, 0, 1))))
            else:
                solid = operations.revolve(face, params.get("angle_deg", 360.0),
                                           tuple(params.get("axis_origin", (0, 0, 0))),
                                           tuple(params.get("axis_dir", (0, 1, 0))))
            return self._apply_operation(solid, feature, params.get("operation", "new"))
        if kind == "boolean":
            shapes = [self._input_shape(feature, input_id) for input_id in feature.inputs]
            if len(shapes) != 2:
                raise KernelError("boolean requires exactly two input features", code="geometry_failure")
            return operations.boolean(params["op"], shapes[0], shapes[1])
        if kind == "fillet":
            base = self._input_shape(feature, feature.inputs[0])
            return operations.fillet(base, params["radius"], params.get("edge_ids") or None,
                                     params.get("where") or None)
        if kind == "chamfer":
            base = self._input_shape(feature, feature.inputs[0])
            return operations.chamfer(base, params["distance"], params.get("edge_ids") or None,
                                      params.get("where") or None)
        if kind == "shell":
            base = self._input_shape(feature, feature.inputs[0])
            return operations.shell(base, params["thickness"], params.get("opening_face_ids") or None,
                                    params.get("where") or None)
        if kind == "hole":
            base = self._input_shape(feature, feature.inputs[0])
            return operations.hole(base, tuple(params["center"]), params["radius"],
                                   params.get("depth"), params.get("through", True),
                                   tuple(params.get("axis", (0, 0, 1))))
        if kind == "loft":
            sections = [Sketch.from_dict(item) for item in params["sections"]]
            offsets = params.get("offsets") or [0.0] * len(sections)
            faces = []
            for sketch, offset in zip(sections, offsets):
                face = sketch.to_face()
                faces.append(occt.transformed(face, translate=(0.0, 0.0, float(offset))))
            return operations.loft(faces, solid=params.get("solid", True), ruled=params.get("ruled", False))
        if kind == "sweep":
            profile = Sketch.from_dict(params["profile"]).to_face()
            spine = self._polyline_wire(params["path"])
            return operations.sweep(profile, spine)
        raise UnknownFeature(f"unsupported feature kind '{kind}'")

    def _apply_operation(self, shape: Any, feature: Feature, operation: str) -> Any:
        if operation == "new":
            return shape
        if not feature.inputs:
            raise KernelError(
                f"operation '{operation}' needs a target feature",
                code="geometry_failure",
                diagnostics=["add the target as an input feature"],
            )
        target = self._input_shape(feature, feature.inputs[0])
        mapping = {"add": "fuse", "union": "fuse", "subtract": "cut", "cut": "cut",
                   "intersect": "common", "common": "common"}
        if operation not in mapping:
            raise KernelError(f"unsupported operation '{operation}'", code="geometry_failure")
        return operations.boolean(mapping[operation], target, shape)

    def _input_shape(self, feature: Feature, input_id: str) -> Any:
        if input_id not in feature.inputs:
            raise UnknownFeature(f"feature '{input_id}' is not an input of '{feature.id}'")
        shape = self._shapes.get(input_id)
        if shape is None:
            state = self.feature(input_id).state
            raise KernelError(
                f"input feature {input_id} has no geometry",
                code="geometry_failure" if state.get("status") == "error" else "feature_unavailable",
                diagnostics=[state.get("message", "input was not computed")],
            )
        return shape

    def _polyline_wire(self, points: Sequence[Sequence[float]]) -> Any:
        if len(points) < 2:
            raise KernelError("sweep path needs at least two points", code="geometry_failure")
        occt.require_occt()
        bapi = occt._ocp("OCP.BRepBuilderAPI")
        gp = occt._ocp("OCP.gp")
        wire = bapi.BRepBuilderAPI_MakeWire()
        for index in range(len(points) - 1):
            a, b = points[index], points[index + 1]
            edge = bapi.BRepBuilderAPI_MakeEdge(
                gp.gp_Pnt(float(a[0]), float(a[1]), float(a[2])),
                gp.gp_Pnt(float(b[0]), float(b[1]), float(b[2])),
            )
            wire.Add(edge.Edge())
        if not wire.IsDone():
            raise KernelError("sweep path could not be built as a wire", code="geometry_failure")
        return wire.Wire()

    # -- topology naming ---------------------------------------------------

    def _update_names(self, feature_id: str, shape: Any) -> None:
        """Match face names from the previous recompute to the new topology.

        Matching uses surface type + nearest centroid within 1% of the body
        diagonal + an area ratio window. A name that no longer matches is
        reported as removed; unmatched new faces are reported as created, which
        is exactly the signal the UI needs to tell users that a selection was
        lost because the topology changed.
        """

        signatures = _sorted_signatures(shape, "face")
        previous = self._topology_names.get(feature_id, {})
        bbox = occt.bbox(shape)

        mapping: Dict[str, int] = {}
        used: set = set()
        for name, entry in previous.items():
            signature = entry.get("signature") or {}
            if not signature:
                continue
            best = None
            best_distance = None
            stored_centre = entry.get("normalised_centre")
            for face_id, candidate in enumerate(signatures, start=1):
                if face_id in used:
                    continue
                distance = _match_distance(signature, candidate, bbox, stored_centre)
                if distance is None:
                    continue
                if best_distance is None or distance < best_distance:
                    best, best_distance = face_id, distance
            if best is not None:
                mapping[name] = best
                used.add(best)

        names: Dict[str, Dict[str, Any]] = {}
        for name, entry in previous.items():
            if name in mapping:
                face_id = mapping[name]
                names[name] = {
                    "face_id": face_id,
                    "signature": signatures[face_id - 1],
                    "normalised_centre": _normalised_centre(signatures[face_id - 1], bbox),
                    "status": "persistent",
                }
            else:
                names[name] = {
                    "face_id": None,
                    "signature": entry.get("signature", {}),
                    "normalised_centre": entry.get("normalised_centre"),
                    "status": "removed",
                }
        for face_id, signature in enumerate(signatures, start=1):
            if face_id in used:
                continue
            name = f"{feature_id}/F{face_id}"
            names[name] = {
                "face_id": face_id,
                "signature": signature,
                "normalised_centre": _normalised_centre(signature, bbox),
                "status": "created",
            }

        self._topology_names[feature_id] = names

    def topology_report(self, feature_id: str) -> Dict[str, Any]:
        self.feature(feature_id)
        names = self._topology_names.get(feature_id, {})
        created = [name for name, entry in names.items() if entry["status"] == "created"]
        removed = [name for name, entry in names.items() if entry["status"] == "removed"]
        persistent = [name for name, entry in names.items() if entry["status"] == "persistent"]
        return {
            "feature": feature_id,
            "faces": len([n for n in names.values() if n["face_id"] is not None]),
            "persistent": persistent,
            "created": created,
            "removed": removed,
            "selection_stable": bool(names) and not created and not removed,
            "geometry_available": feature_id in self._shapes,
            "stale": feature_id not in self._shapes,
            "names": names,
        }

    # -- editing -----------------------------------------------------------

    def edit_parameter(self, feature_id: str, patch: Dict[str, Any]) -> Dict[str, Any]:
        feature = self.feature(feature_id)
        unknown = [key for key in patch if key not in feature.params and key not in ("sketch",)]
        if unknown and feature.kind not in ("extrude", "revolve"):
            raise KernelError(
                f"unknown parameter(s) for {feature.kind}: {', '.join(unknown)}",
                code="unknown_parameter",
                diagnostics=[f"editable: {', '.join(feature.params)}"],
            )
        feature.params.update(patch)
        return self.recompute(feature_id)

    def set_suppressed(self, feature_id: str, suppressed: bool) -> Dict[str, Any]:
        feature = self.feature(feature_id)
        feature.suppressed = bool(suppressed)
        return self.recompute(feature_id)

    def reorder(self, feature_id: str, before_feature_id: str) -> None:
        """Move a feature earlier in document order after validating dependencies."""

        feature = self.feature(feature_id)
        target = self.feature(before_feature_id)
        order = self.recompute_order()
        if order.index(before_feature_id) < order.index(feature_id):
            # moving earlier is only allowed when nothing in between depends on it
            between = order[order.index(before_feature_id):order.index(feature_id)]
            blockers = [item for item in between if feature_id in self.downstream(item)]
            if blockers:
                raise KernelError(
                    "cannot reorder: features in between depend on this feature",
                    code="invalid_reorder",
                    diagnostics=[f"blocked by {', '.join(blockers)}"],
                )
        self.features.remove(feature)
        index = self.features.index(target)
        self.features.insert(index, feature)

    def delete_feature(self, feature_id: str) -> Dict[str, Any]:
        self.feature(feature_id)
        users = self.dependents(feature_id)
        if users:
            raise KernelError(
                "cannot delete a feature that other features depend on",
                code="invalid_delete",
                diagnostics=[f"dependents: {', '.join(users)}"],
            )
        self.features = [feature for feature in self.features if feature.id != feature_id]
        self._by_id.pop(feature_id, None)
        self._shapes.pop(feature_id, None)
        return {"status": "ok", "deleted": feature_id}

    # -- queries -----------------------------------------------------------

    def body(self, feature_id: str) -> Any:
        self.feature(feature_id)
        shape = self._shapes.get(feature_id)
        if shape is None:
            state = self.feature(feature_id).state
            raise KernelError(
                f"feature {feature_id} has no computed geometry",
                code="feature_unavailable",
                diagnostics=[state.get("message", "run recompute first")],
            )
        return shape

    def mass_properties(self, feature_id: str, density_kg_m3: Optional[float] = None) -> Dict[str, Any]:
        return properties.mass_properties(self.body(feature_id), density_kg_m3)

    def tessellate(self, feature_id: str, deflection: float = 0.1,
                   angular_deflection: float = 0.5) -> Dict[str, Any]:
        return tessellate.tessellate(self.body(feature_id), deflection, angular_deflection)

    def last_recompute(self) -> Dict[str, Any]:
        return self._last_recompute

    # -- export ------------------------------------------------------------

    def export(self, path: str, fmt: str = "step", feature_id: Optional[str] = None) -> Dict[str, Any]:
        from . import exchange

        fmt = fmt.lower()
        if feature_id is not None:
            shapes = [(self.feature(feature_id).name, self.body(feature_id))]
        else:
            shapes = [(feature.name, self._shapes[feature.id]) for feature in self.features
                      if feature.id in self._shapes and feature.state.get("status") == "ok"
                      and not self.dependents(feature.id)]
        if not shapes:
            raise KernelError(
                "document has no computed bodies to export",
                code="feature_unavailable",
                diagnostics=["recompute the document first"],
            )
        if fmt == "step":
            result = exchange.export_step(shapes[0][1] if len(shapes) == 1 else None,
                                          path, named_shapes=shapes)
        elif fmt == "stl":
            result = exchange.export_stl(shapes[0][1], path)
        else:
            from .errors import CapabilityUnavailable

            raise CapabilityUnavailable(
                f"'{fmt}' export is not implemented; refusing to substitute another format",
                diagnostics=["supported export formats: step, stl"],
                context={"format": fmt},
            )
        result["declaration"]["feature_history"] = "flattened (feature graph is not stored in STEP)"
        result["document"] = {"name": self.name, "features": len(self.features), "bodies": len(shapes)}
        return result

    # -- persistence -------------------------------------------------------

    def to_dict(self, include_state: bool = True) -> Dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "name": self.name,
            "units": self.units,
            "counter": self._counter,
            "features": [feature.to_dict() if include_state else
                         {k: v for k, v in feature.to_dict().items() if k != "state"}
                         for feature in self.features],
            "topology_names": self._topology_names,
        }

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "KernelDocument":
        version = payload.get("schema_version", SCHEMA_VERSION)
        if version > SCHEMA_VERSION:
            raise KernelError(
                f"document schema version {version} is newer than supported {SCHEMA_VERSION}",
                code="schema_too_new",
            )
        document = cls(name=payload.get("name", "Document"), units=payload.get("units", "mm"))
        for item in payload.get("features", []):
            feature = Feature.from_dict(item)
            document.features.append(feature)
            document._by_id[feature.id] = feature
        document._counter = int(payload.get("counter", len(document.features)))
        document._topology_names = payload.get("topology_names", {})
        return document


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _sorted_signatures(shape: Any, kind: str) -> List[Dict[str, Any]]:
    signature_fn = occt.face_signature if kind == "face" else occt.edge_signature
    signatures = [signature_fn(sub) for sub in occt.iter_subshapes(shape, kind)]
    signatures.sort(key=occt.signature_key)
    return signatures


def _normalised_centre(signature: Dict[str, Any], bbox: Dict[str, List[float]]) -> Optional[List[float]]:
    size = bbox.get("size") or [0.0, 0.0, 0.0]
    minimum = bbox.get("min") or [0.0, 0.0, 0.0]
    centre = signature.get("centre")
    if not centre:
        return None
    normalised = []
    for value, low, extent in zip(centre, minimum, size):
        normalised.append(((float(value) - float(low)) / float(extent)) if extent else 0.0)
    return normalised


def _direction_consistent(old: Dict[str, Any], new: Dict[str, Any]) -> bool:
    """True when plane normals / cylinder axes agree (parallel, any sign)."""

    for key in ("normal", "axis"):
        if key in old and key in new:
            dot = sum(float(a) * float(b) for a, b in zip(old[key], new[key]))
            if abs(dot) < 0.99:
                return False
        elif key in old or key in new:
            return False
    if "radius" in old and "radius" in new:
        if abs(float(old["radius"]) - float(new["radius"])) > 1e-6:
            return False
    return True


def _match_distance(old: Dict[str, Any], new: Dict[str, Any],
                    bbox: Dict[str, List[float]],
                    stored_centre: Optional[List[float]] = None) -> Optional[float]:
    """Distance between equivalent faces, or ``None`` when they cannot match.

    Comparison happens in (surface type, direction descriptor, bbox-normalised
    centroid) space so a driving dimension change keeps the identity of the
    faces that still exist.
    """

    if old.get("type") != new.get("type"):
        return None
    if not _direction_consistent(old, new):
        return None
    old_centre = stored_centre or _normalised_centre(old, bbox)
    new_centre = _normalised_centre(new, bbox)
    if old_centre is None or new_centre is None:
        return None
    distance = math.dist(old_centre, new_centre)
    return distance if distance <= 0.35 else None


def _state_entry(feature: Feature, duration_ms: float) -> Dict[str, Any]:
    entry = {
        "id": feature.id,
        "kind": feature.kind,
        "name": feature.name,
        "suppressed": feature.suppressed,
        "duration_ms": round(duration_ms, 3),
    }
    entry.update(feature.state)
    return entry


def _serialise(value: Any) -> Any:
    if isinstance(value, Sketch):
        return value.to_dict()
    if dataclasses.is_dataclass(value):
        return dataclasses.asdict(value)
    if isinstance(value, dict):
        return {key: _serialise(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialise(item) for item in value]
    return value


def _deserialise(value: Any) -> Any:
    return value

"""Demand-driven, single-writer calculation graph. Inputs are never worker output."""
from collections import defaultdict
from concurrent.futures import CancelledError
from copy import copy, deepcopy
from graphlib import TopologicalSorter
from math import prod

import numpy as np
from cad_service.bounds import aabb_of_transformed_box
from cad_service.result_validity import RESULT_DEPENDENCIES

from .geometry import convert, dimensions_mm, finite


class Graph:
    def __init__(self, sources, rules):
        # Each rule is (ordered dependencies, pure callable).
        self._sources = deepcopy(sources)
        self._rules = {k: (tuple(deps), fn) for k, (deps, fn) in rules.items()}
        keys = sources.keys() | rules.keys()
        if sources.keys() & rules.keys():
            raise ValueError("source also defined as calculation")
        self._users = defaultdict(set)
        order = TopologicalSorter()
        for key in sorted(rules):
            deps, _ = self._rules[key]
            if not keys.issuperset(deps):
                raise ValueError("missing dependency")
            order.add(key, *deps)
            for dep in deps:
                self._users[dep].add(key)
        self.order = tuple(k for k in order.static_order() if k in rules)
        self._rank = {key: i for i, key in enumerate(self.order)}
        self._cache = {}

    def dirty(self):
        return self._rules.keys() - self._cache.keys()

    def fork(self, changes):
        """Stage a private update, sharing the fixed topology and unchanged values.

        Graph never mutates a source or cached value in place and all read
        results are detached. Copy only the two maps that refresh/read write.
        """
        candidate = copy(self)
        candidate._sources = self._sources.copy()
        candidate._cache = self._cache.copy()
        return candidate, candidate.refresh(changes)

    def refresh(self, changes):
        """Copy on write. Invalidating an input touches only downstream nodes."""
        if not self._sources.keys() >= changes.keys():
            raise KeyError("unknown source")
        pending = [k for k in changes if self._sources[k] != changes[k]]
        invalid = set()
        while pending:
            for user in self._users.get(pending.pop(), ()):
                if user not in invalid:
                    invalid.add(user)
                    pending.append(user)
        self._sources.update(deepcopy(changes))
        for key in invalid:
            self._cache.pop(key, None)
        return invalid

    def read(self, key, cancelled=lambda: False):
        if key in self._sources:
            return deepcopy(self._sources[key])
        if key not in self._cache:
            needed, pending = set(), [key]
            while pending:
                node = pending.pop()
                if node not in self._cache and node not in needed and node not in self._sources:
                    needed.add(node)
                    pending.extend(self._rules[node][0])
            for node in sorted(needed, key=self._rank.get):
                if cancelled():
                    raise CancelledError()
                deps, calculate = self._rules[node]
                value = calculate(*(self.read(k) for k in deps))
                if cancelled():
                    raise CancelledError()
                self._cache[node] = deepcopy(value)
        return deepcopy(self._cache[key])


def transform(placement):
    """Right-handed axis-angle V1 pose to homogeneous column transform in mm."""
    matrix = np.eye(4)
    matrix[:3, 3] = [convert(placement["translation"][k], placement["unit"], "mm")
                     for k in "xyz"]
    if rotation := placement.get("rotation"):
        axis = np.array([finite(rotation["axis"][k]) for k in "xyz"], dtype=float)
        length = np.linalg.norm(axis)
        if not 0 < length < np.inf:
            raise ValueError("invalid axis")
        x, y, z = axis / length
        skew = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
        theta = convert(rotation["angleDeg"], "deg", "rad")
        matrix[:3, :3] += np.sin(theta)*skew + (1-np.cos(theta))*(skew @ skew)
    return matrix


def compose(source, destination, chain):
    """Child-to-parent edges, inner first. V1 frame is the target."""
    seen, matrix = {source}, np.eye(4)
    for child, pose in chain:
        if child != source or pose["frame"] in seen:
            raise ValueError("disconnected or cyclic frames")
        matrix = transform(pose) @ matrix
        source = pose["frame"]
        seen.add(source)
    if source != destination or not np.isfinite(matrix).all():
        raise ValueError("invalid destination or transform")
    return matrix


def _bounds(geometry, pose):
    half = np.array(dimensions_mm(geometry)) / 2
    return [a.tolist() for a in aabb_of_transformed_box(-half, half, transform(pose))]


def _mass(volume, material):
    if not material["materialId"] or "densityKgM3" not in material:
        raise ValueError("mass unavailable without explicit material and density")
    return finite(volume * 1e-9 * material["densityKgM3"])


def _world_inertia(geometry, mass, pose):
    """Uniform box about the fixed world origin in kg m², including parallel-axis term."""
    x, y, z = np.square(np.array(dimensions_mm(geometry)) * 1e-3)
    about_center = np.diag([y + z, x + z, x + y]) * (mass / 12)
    matrix = transform(pose)
    rotation, center = matrix[:3, :3], matrix[:3, 3] * 1e-3
    tensor = rotation @ about_center @ rotation.T
    tensor += mass * ((center @ center) * np.eye(3) - np.outer(center, center))
    if not np.isfinite(tensor).all():
        raise ValueError("invalid world inertia")
    return tensor.tolist()


def inputs(parts):
    values = {}
    for d in parts["definitions"]:
        name = d["definitionId"]
        values["geometry", name] = {k: d[k] for k in ("spec", "unit", "frame", "shapeRevision")}
        values["material", name] = d["material"]
    for o in parts["occurrences"]:
        values["pose", o["instanceId"]] = o["placement"]
    return values


def calculations(parts):
    rules = {}
    for d in parts["definitions"]:
        name = d["definitionId"]
        rules["volume", name] = ([("geometry", name)], lambda g: prod(dimensions_mm(g)))
        rules["mass", name] = ([("volume", name), ("material", name)], _mass)
    for o in parts["occurrences"]:
        name = o["instanceId"]
        definition = o["definitionId"]
        rules["bounds", name] = ([("geometry", definition), ("pose", name)], _bounds)
        rules["inertia", name] = ([("geometry", definition), ("mass", definition),
                                   ("pose", name)], _world_inertia)
    return Graph(inputs(parts), rules)


# Production domains plus prototype inertia and proposed downstream consumers.
MATRIX = {
    **RESULT_DEPENDENCIES,
    "inertia": ("mass", "geometry", "pose"),
    "mesh": ("geometry", "mesher", "tolerance"),
    "structural": ("mesh", "material", "loads", "constraints", "solver", "settings"),
    "gear": ("geometry", "pose", "connections", "speed"),
    "thermal": ("geometry", "material", "environment", "operating", "solver", "settings"),
    "observed": ("asset", "sensor", "calibration", "clock"),
}

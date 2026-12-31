"""An isolated command boundary around Forge PartContract V1, not an application store."""
import json
from concurrent.futures import CancelledError
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from threading import RLock

from jsonschema import Draft202012Validator, FormatChecker
from ai_service.solvers.contracts import sha256_snapshot
from ai_service.solvers.jobs import utc_now
from cad_service.part_contract import PartContractError, validate_part_contract, update_occurrence_placement

from .dependencies import Graph, calculations, inputs, transform
from .geometry import AXES, convert, dimensions_mm, finite

_SCHEMA = json.loads(Path(__file__).with_name("project.schema.json").read_text())
_VALIDATOR = Draft202012Validator(_SCHEMA, format_checker=FormatChecker())


def index(rows, field="id"):
    result = {row[field]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError("duplicate identity")
    return result


def _wire(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if type(key) is not str:
                raise ValueError("string keys required")
            _wire(item)
    elif isinstance(value, list):
        for item in value:
            _wire(item)
    elif type(value) in (int, float):
        if abs(value) >= 2**53:
            raise ValueError("unsafe number, use strings for large identifiers")
        finite(value)
    elif value is not None and type(value) not in (bool, str):
        raise ValueError("unsupported wire type")


def validate(data):
    _wire(data)
    _VALIDATOR.validate(data)
    if type(data["revision"]) is not int or type(data["version"]) is not int:
        raise ValueError("integer revision and version required")
    parts = data["parts"]
    if validate_part_contract(parts) != parts:
        raise ValueError("lossy PartContract conversion")
    defs = index(parts["definitions"], "definitionId")
    instances = index(parts["occurrences"], "instanceId")
    for d in defs.values():
        if d["frame"] != "definition-local":
            raise ValueError("unsupported local frame")
        dimensions_mm(d)
        mat = d["material"]
        if mat["materialId"] is not None and not mat["materialId"].strip():
            raise ValueError("empty material identity")
        if "densityKgM3" in mat and (not mat["materialId"] or mat["densityKgM3"] <= 0):
            raise ValueError("invalid density or missing material identity")
    for item in instances.values():
        transform(item["placement"])
    pairs = set()
    for joint in data["joints"]:
        ends = frozenset([joint["a"], joint["b"]])
        if len(ends) != 2 or not ends <= instances.keys() or ends in pairs:
            raise ValueError("missing endpoint or conflicting constraints")
        pairs.add(ends)
    owners = {data["id"], *defs, *instances}
    ids = [data["id"], *defs, *instances, *index(data["joints"]), *index(data["records"])]
    if len(ids) != len(set(ids)) or set(ids).intersection(data["retired"]):
        raise ValueError("duplicate or retired identity")
    for row in data["records"]:
        if row["owner"] not in owners or type(row["version"]) is not int:
            raise ValueError("invalid record owner or version")
        payload = row["payload"]
        if row["kind"] == "property":
            from .properties import validate_property
            validate_property(payload)
            if payload["id"] != row["id"] or payload["source"] != row["source"] or payload["kind"] == "density":
                raise ValueError("property identity mismatch or duplicate density authority")
            if "material" in payload:
                if row["owner"] not in defs:
                    raise ValueError("material property requires a definition owner")
                mat = defs[row["owner"]]["material"]
                ref = payload["material"]
                if (ref["id"], ref["revision"]) != (mat["materialId"], mat["revision"]):
                    raise ValueError("material revision mismatch")
        if row["kind"] in ("load", "boundary"):
            if row["owner"] not in instances or payload["frame"] != "world":
                raise ValueError("expected a world-frame occurrence")
            convert(payload["value"], payload["unit"], "N" if row["kind"] == "load" else "mm")
    index(data["audit"])
    if [a["revision"] for a in data["audit"]] != list(range(2, len(data["audit"]) + 2)) or (
        data["revision"] != len(data["audit"]) + 1
    ):
        raise ValueError("broken command history")


def envelope(project_id, parts=None):
    if parts is None:
        parts = dict(contractVersion=1, defaultUnit="mm", worldFrame="world",
                     definitions=[], occurrences=[], results=[])
    return dict(version=1, id=project_id, revision=1, parts=deepcopy(parts),
                joints=[], records=[], audit=[], retired=[])


@dataclass(frozen=True)
class Actor:
    """Supplied by the trusted caller, never decoded from model output."""
    name: str
    grants: frozenset[str]
    proposal_only: bool = False


def _apply(state, op):
    parts = state["parts"]
    defs = index(parts["definitions"], "definitionId")
    occurrences = index(parts["occurrences"], "instanceId")
    kind, target = op["op"], op["id"]
    args = op.keys() - {"op", "id"}
    if kind in ("create", "insert", "joint", "record") and args == {"value"}:
        rows, key = {
            "create": (parts["definitions"], "definitionId"),
            "insert": (parts["occurrences"], "instanceId"),
            "joint": (state["joints"], "id"), "record": (state["records"], "id"),
        }[kind]
        if op["value"][key] != target:
            raise ValueError("target mismatch")
        rows.append(op["value"])
    elif kind == "move" and args == {"placement"}:
        updated = update_occurrence_placement(parts, target, op["placement"])
        if index(updated["occurrences"], "instanceId")[target]["placement"] != op["placement"]:
            raise ValueError("lossy placement")
        state["parts"] = updated
    elif kind == "dimension" and args == {"axis", "value", "unit"} and op["axis"] in AXES:
        d = defs[target]
        d["spec"] = {**d["spec"], op["axis"]: convert(op["value"], op["unit"], d["unit"])}
        dimensions_mm(d)
        d["shapeRevision"] += 1
    elif kind == "material" and args == {"materialId", "value", "unit"}:
        mat = defs[target]["material"]
        density = convert(op["value"], op["unit"], "kg/m^3")
        if density <= 0 or not op["materialId"]:
            raise ValueError("invalid material")
        mat.update(materialId=op["materialId"], densityKgM3=density, revision=mat["revision"]+1)
    elif kind == "editJoint" and args == {"value"}:
        joint = index(state["joints"])[target]
        if op["value"]["id"] != target:
            raise ValueError("joint identity is immutable")
        joint.clear()
        joint.update(op["value"])
    elif kind == "remove" and not args:
        if target in occurrences:
            parts["occurrences"].remove(occurrences[target])
        elif target in defs:
            parts["definitions"].remove(defs[target])
        elif target in index(state["joints"]):
            state["joints"].remove(index(state["joints"])[target])
        else:
            state["records"].remove(index(state["records"])[target])
        state["retired"].append(target)
    else:
        raise ValueError("unsupported command or arguments")


def _restore(current, snapshot):
    """Undo is a new edit. Never recycle a revision for a different value."""
    target = deepcopy(snapshot)
    old, new = current["parts"], target["parts"]
    for rows, key in (("definitions", "definitionId"), ("occurrences", "instanceId")):
        previous = index(old[rows], key)
        for row in new[rows]:
            prior = previous.get(row[key])
            if prior is None:
                continue
            if rows == "occurrences":
                row["revision"] = prior["revision"] + (row["placement"] != prior["placement"])
            else:
                row["shapeRevision"] = prior["shapeRevision"] + (row["spec"] != prior["spec"])
                material, before = row["material"], prior["material"]
                changed = any(material.get(k) != before.get(k) for k in ("materialId", "densityKgM3"))
                material["revision"] = before["revision"] + changed
                for record in target["records"]:
                    if record["kind"] == "property" and record["owner"] == row[key]:
                        if ref := record["payload"].get("material"):
                            ref["revision"] = material["revision"]
    # Ids removed by undo cannot be reused by a divergent edit. Redo may restore them.
    def active(state):
        return {*index(state["parts"]["definitions"], "definitionId"),
                *index(state["parts"]["occurrences"], "instanceId"),
                *index(state["joints"]), *index(state["records"])}
    target["retired"] = sorted((set(current["retired"]) | active(current)) - active(target))
    return target


@dataclass(frozen=True)
class _Pose:
    target: str
    placement: dict


@dataclass(frozen=True)
class _History:
    # Structural edits retain a full immutable snapshot. A single move needs
    # only the prior placement, without retaining the entire occurrence list.
    value: _Pose | dict
    previous: "_History | None"


@dataclass(frozen=True)
class _Session:
    data: dict
    graph: Graph
    positions: dict
    undo: _History | None = None
    redo: _History | None = None


def _positions(data):
    return {row["instanceId"]: i for i, row in enumerate(data["parts"]["occurrences"])}


def _stage_pose(session, change, history):
    """The sole incremental edit. Identity, links and all other records are invariant."""
    current = session.data
    parts = current["parts"]
    pos = session.positions.get(change.target)
    if pos is None:
        raise PartContractError(f'Unknown part occurrence "{change.target}".')
    rows = parts["occurrences"].copy()
    prior = rows[pos]
    if history:
        # Undo/redo restore a previously validated pose, incrementing only
        # when the value changes (including at the maximum safe revision).
        revision = prior["revision"] + (change.placement != prior["placement"])
        _wire(revision)
        row = dict(prior, revision=revision, placement=change.placement)
    else:
        # Reuse the exact V1 codec, restricted to the one addressed row.
        updated = update_occurrence_placement(dict(parts, occurrences=[prior]),
                                              change.target, change.placement)
        row = updated["occurrences"][0]
        if row["placement"] != change.placement:
            raise ValueError("lossy placement")
    transform(row["placement"])
    rows[pos] = row
    candidate = dict(current, parts=dict(parts, occurrences=rows))
    if history:
        candidate["retired"] = sorted(current["retired"])
    graph, invalid = session.graph.fork({("pose", change.target): row["placement"]})
    return candidate, graph, invalid, _Pose(change.target, prior["placement"])


class Project:
    """Serialized commits, detached readers. Disable incremental moves for reference comparisons."""
    def __init__(self, data, *, incremental=True):
        data = deepcopy(data)
        validate(data)
        self._session = _Session(data, calculations(data["parts"]), _positions(data))
        self._incremental = incremental
        self._lock = RLock()

    def snapshot(self):
        with self._lock:
            return deepcopy(self._session.data)

    def read(self, metric, entity):
        with self._lock:
            return self._session.graph.read((metric, entity))

    def preview(self, actor, request):
        return self._execute(actor, request, True, None)

    def commit(self, actor, request, *, cancelled=None):
        return self._execute(actor, request, False, None, cancelled)

    def confirm(self, actor, request, *, reviewer, receipt, cancelled=None):
        if reviewer.proposal_only or "approve" not in reviewer.grants or not reviewer.name.strip():
            raise PermissionError("host confirmation required")
        if actor.name == reviewer.name or not actor.proposal_only:
            raise PermissionError("separate reviewer required")
        if any(op["op"] not in reviewer.grants for op in request["ops"]):
            raise PermissionError("reviewer cannot grant an operation they do not own")
        return self._execute(actor, request, False, (reviewer.name, receipt["digest"]), cancelled)

    def _execute(self, actor, request, preview, approval, cancelled=None):
        with self._lock:
            req = deepcopy(request)
            _wire(req)
            session = self._session
            current = session.data
            if (set(req) != {"id", "project", "expected", "ops"} or req["project"] != current["id"]
                    or type(req["expected"]) is not int or not isinstance(req["ops"], list)
                    or not req["ops"] or not actor.name.strip()):
                raise ValueError("invalid command")
            digest = sha256_snapshot([actor.name, req])
            ops = req["ops"]
            if not all(isinstance(op, dict) for op in ops):
                raise ValueError("invalid operation")
            for op in ops:
                if op["op"] not in actor.grants:
                    raise PermissionError("operation outside grant")
            if actor.proposal_only and not preview and (not approval or approval[1] != digest):
                raise PermissionError("host confirmation required")
            prior = index(current["audit"]).get(req["id"])
            if prior:
                if prior["digest"] != digest:
                    raise ValueError("command id collision")
                return deepcopy(prior)
            if req["expected"] != current["revision"]:
                raise ValueError("stale revision")
            action = ops[0]["op"]
            history = action in ("undo", "redo")
            pose = None
            if history:
                if actor.proposal_only:
                    raise PermissionError("history requires owner")
                if ops != [{"op": action}]:
                    raise ValueError("history operation must stand alone")
                stack = session.undo if action == "undo" else session.redo
                if stack is None:
                    raise ValueError("empty history")
                if isinstance(stack.value, _Pose):
                    pose = stack.value
            elif (self._incremental and action == "move" and len(ops) == 1
                  and set(ops[0]) == {"op", "id", "placement"}):
                pose = _Pose(ops[0]["id"], ops[0]["placement"])

            receipt = dict(id=req["id"], actor=actor.name, revision=current["revision"] + 1,
                           changes=[op["op"] + "/" + op.get("id", "") for op in ops],
                           digest=digest, invalidated=[], time=utc_now())
            if approval:
                receipt["approvedBy"] = approval[0]
            if pose is not None:
                candidate, graph, invalid, inverse = _stage_pose(session, pose, history)
                positions = session.positions
            else:
                inverse = current
                if history:
                    candidate = _restore(current, stack.value)
                else:
                    candidate = deepcopy(current)
                    for op in ops:
                        _apply(candidate, op)
                candidate.update(revision=receipt["revision"], audit=current["audit"] + [receipt])
                validate(candidate)
                positions = _positions(candidate)
                old_inputs, new_inputs = inputs(current["parts"]), inputs(candidate["parts"])
                if old_inputs.keys() != new_inputs.keys():
                    graph = calculations(candidate["parts"])
                    invalid = set(session.graph.order) | set(graph.order)
                else:
                    graph = deepcopy(session.graph)
                    invalid = graph.refresh(new_inputs)
            receipt["invalidated"] = [list(key) for key in sorted(invalid)]
            if pose is not None:
                # The command ID and prior revision were checked above. Validate
                # the new audit entry with the very same envelope schema.
                _wire(receipt)
                error = next(_VALIDATOR.descend(receipt, _SCHEMA["properties"]["audit"]["items"]), None)
                if error:
                    raise error
                candidate.update(revision=receipt["revision"], audit=current["audit"] + [receipt])

            result = deepcopy(receipt)
            if not preview:
                undo, redo = session.undo, session.redo
                if action == "undo":
                    undo, redo = undo.previous, _History(inverse, redo)
                elif action == "redo":
                    undo, redo = _History(inverse, undo), redo.previous
                else:
                    undo, redo = _History(inverse, undo), None
                if cancelled and cancelled():
                    raise CancelledError()
                if self._session is not session:
                    raise ValueError("stale revision")
                # One publication point for history, state, index and derived data.
                self._session = _Session(candidate, graph, positions, undo, redo)
            return result

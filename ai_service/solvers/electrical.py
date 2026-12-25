"""ELEC-01 DC Modified Nodal Analysis with floating-node & Tellegen power checks (WP5/WP6).

Sign conventions (SPICE-compatible, node 0 = ground):
- Resistor R n1 n2 R[ohm]: current (V1 - V2)/R flows n1 -> n2.
- Voltage source V n1 n2 V[volts]: enforces V1 - V2 = value; unknown branch current
  i_v flows n1 -> n2 through the source (absorbed power = value * i_v). A source
  delivering power to a passive load therefore reports i_v < 0 (SPICE convention).
- Current source I n1 n2 I[amps]: drives `value` amperes from n1 -> n2 through the
  external circuit (leaves node 1 into source, enters node 2 from source):
  z(n1) -= I, z(n2) += I; absorbed power = (V1 - V2) * I.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Tuple

from .contracts import ConservationCheck, QualityMetrics, SolveContext
from .errors import FailureCode, SolverError
from .linalg import lu_solve
from .units import check_bounds, require_int, to_si


@dataclass(frozen=True)
class DCComponent:
    name: str
    kind: str  # resistor | voltage_source | current_source
    n1: int
    n2: int
    value: float


_TYPE_PREFIX = {"resistor": "R", "voltage_source": "V", "current_source": "I"}
_TYPE_UNIT = {"resistor": "ohm", "voltage_source": "V", "current_source": "A"}


def parse_components(raw: Any, *, allow_negative_resistance: bool = False) -> List[DCComponent]:
    if not isinstance(raw, list) or not raw:
        raise SolverError(FailureCode.INVALID_INPUT, "components must be a non-empty array", field="components")
    if len(raw) > 2000:
        raise SolverError(FailureCode.RESOURCE_LIMIT, "components exceeds lightweight cap of 2000", field="components")
    seen = set()
    out: List[DCComponent] = []
    for idx, item in enumerate(raw):
        fld = f"components[{idx}]"
        if not isinstance(item, Mapping):
            raise SolverError(FailureCode.INVALID_INPUT, f"{fld} must be an object", field=fld)
        extra = set(item.keys()) - {"name", "type", "node1", "node2", "value"}
        if extra:
            raise SolverError(FailureCode.INVALID_INPUT, f"{fld} unknown keys {sorted(extra)}", field=fld)
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise SolverError(FailureCode.INVALID_INPUT, f"{fld}.name must be non-empty string", field=fld)
        key = name.upper()
        if key in seen:
            raise SolverError(FailureCode.INVALID_INPUT, f"Duplicate component name {name!r}", field=fld)
        seen.add(key)
        kind = item.get("type")
        if kind not in _TYPE_PREFIX:
            raise SolverError(
                FailureCode.UNSUPPORTED_CAPABILITY,
                f"{fld}.type {kind!r} unsupported in DC linear MNA (supported: resistor, voltage_source, current_source)",
                field=fld,
            )
        if not name.upper().startswith(_TYPE_PREFIX[kind]):
            raise SolverError(
                FailureCode.INVALID_INPUT,
                f"{fld}.name must start with {_TYPE_PREFIX[kind]!r} for type {kind}",
                field=fld,
            )
        n1 = require_int(item.get("node1"), f"{fld}.node1", min_value=0, max_value=100_000)
        n2 = require_int(item.get("node2"), f"{fld}.node2", min_value=0, max_value=100_000)
        if n1 == n2:
            raise SolverError(FailureCode.INVALID_INPUT, f"{fld} connects node {n1} to itself", field=fld)
        val = to_si(item.get("value"), _TYPE_UNIT[kind], field=f"{fld}.value")
        if kind == "resistor":
            if allow_negative_resistance:
                if val == 0.0:
                    raise SolverError(FailureCode.OUT_OF_RANGE, f"{fld} zero resistance is a short; use 0V voltage source", field=fld)
            else:
                check_bounds(val, f"{fld}.value", min_value=0.0, exclusive_min=True)
        out.append(DCComponent(name=name, kind=kind, n1=n1, n2=n2, value=val))
    return out


class _UnionFind:
    def __init__(self) -> None:
        self.parent: Dict[int, int] = {}

    def find(self, x: int) -> int:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def solve_mna_dc(
    inp: Mapping[str, Any],
    ctx: SolveContext,
) -> Tuple[Dict[str, Any], QualityMetrics, Dict[str, Any]]:
    comps = parse_components(inp["components"], allow_negative_resistance=inp.get("allow_negative_resistance", False))
    non_ground = sorted({n for c in comps for n in (c.n1, c.n2) if n != 0})
    if not non_ground:
        raise SolverError(FailureCode.INVALID_INPUT, "Circuit has no non-ground nodes")

    # Pre-check floating subnetworks: only resistors and voltage sources fix relative/absolute DC potential.
    uf = _UnionFind()
    uf.find(0)
    for c in comps:
        uf.find(c.n1)
        uf.find(c.n2)
        if c.kind in ("resistor", "voltage_source"):
            uf.union(c.n1, c.n2)
    ground_root = uf.find(0)
    floating = sorted(n for n in non_ground if uf.find(n) != ground_root)
    if floating:
        raise SolverError(
            FailureCode.SINGULAR_SYSTEM,
            f"Floating subnetwork (no DC resistive/voltage-source path to ground node 0) at nodes {floating}",
            details={"floating_nodes": floating},
        )

    nn = len(non_ground)
    node_idx = {n: i for i, n in enumerate(non_ground)}
    vsrcs = [c for c in comps if c.kind == "voltage_source"]
    v_idx = {id(c): nn + i for i, c in enumerate(vsrcs)}
    dim = nn + len(vsrcs)
    if dim > 512:
        raise SolverError(FailureCode.RESOURCE_LIMIT, f"MNA dense dimension {dim} exceeds lightweight cap 512")

    A = [[0.0] * dim for _ in range(dim)]
    z = [0.0] * dim
    for c in comps:
        i1 = node_idx.get(c.n1, -1)
        i2 = node_idx.get(c.n2, -1)
        if c.kind == "resistor":
            g = 1.0 / c.value
            if i1 >= 0:
                A[i1][i1] += g
            if i2 >= 0:
                A[i2][i2] += g
            if i1 >= 0 and i2 >= 0:
                A[i1][i2] -= g
                A[i2][i1] -= g
        elif c.kind == "current_source":
            if i1 >= 0:
                z[i1] -= c.value
            if i2 >= 0:
                z[i2] += c.value
        else:
            k = v_idx[id(c)]
            if i1 >= 0:
                A[i1][k] += 1.0
                A[k][i1] += 1.0
            if i2 >= 0:
                A[i2][k] -= 1.0
                A[k][i2] -= 1.0
            z[k] = c.value

    ctx.update(0.3, "solve_mna_lu")
    x, info = lu_solve(A, z)
    ctx.update(0.8, "verify_kcl_and_tellegen")

    def voltage(node: int) -> float:
        return 0.0 if node == 0 else x[node_idx[node]]

    # Independent branch-current KCL verification at every non-ground node.
    net_leaving = {n: 0.0 for n in non_ground}
    resistor_power = 0.0
    source_absorbed_power = 0.0
    v_currents: Dict[str, float] = {}
    branch_powers: List[float] = []
    for c in comps:
        v1, v2 = voltage(c.n1), voltage(c.n2)
        if c.kind == "resistor":
            cur = (v1 - v2) / c.value
            p = (v1 - v2) * cur
            resistor_power += p
        elif c.kind == "voltage_source":
            cur = x[v_idx[id(c)]]
            v_currents[c.name] = cur
            p = (v1 - v2) * cur
            source_absorbed_power += p
        else:
            cur = c.value
            p = (v1 - v2) * cur
            source_absorbed_power += p
        branch_powers.append(p)
        if c.n1 != 0:
            net_leaving[c.n1] += cur
        if c.n2 != 0:
            net_leaving[c.n2] -= cur

    i_scale = max(1e-15, math.fsum(abs(c.value) for c in comps if c.kind == "current_source"),
                  math.fsum(abs((voltage(c.n1) - voltage(c.n2)) / c.value) for c in comps if c.kind == "resistor"),
                  math.fsum(abs(v) for v in v_currents.values()))
    kcl_max = max(abs(v) for v in net_leaving.values())
    # Residual scale accounts for conductance*condition amplification when G spans many orders of magnitude.
    cond = info.condition_inf_estimate or 1.0
    kcl_tol = max(1e-12 * i_scale, 1e-13 * i_scale * min(cond, 1e6))
    tellegen_net = math.fsum(branch_powers)
    p_scale = max(abs(resistor_power), abs(source_absorbed_power), 1e-15)
    tellegen_tol = max(1e-11 * p_scale, kcl_tol * max(abs(voltage(n)) for n in non_ground) * len(comps))

    conservation = [
        ConservationCheck(
            "kirchhoff_current_law",
            kcl_max,
            "A",
            kcl_tol,
            kcl_max <= kcl_tol,
            "Max |sum of branch currents leaving node| from post-solved component laws",
        ),
        ConservationCheck(
            "tellegen_power_balance",
            abs(tellegen_net),
            "W",
            tellegen_tol,
            abs(tellegen_net) <= tellegen_tol,
            "Sum of absorbed branch powers (resistors + sources) == 0",
        ),
    ]
    outputs = {
        "node_voltages": {str(n): voltage(n) for n in non_ground},
        "voltage_source_currents": v_currents,
        "max_kcl_residual": kcl_max,
        "resistor_dissipation": resistor_power,
        "source_delivered_power": -source_absorbed_power,
    }
    quality = QualityMetrics(
        converged=all(c.passed for c in conservation),
        iterations=info.iterations,
        # MNA rows mix voltage constraints and nodal currents. Report a
        # dimensioned infinity norm over the physical KCL residuals instead.
        residual_norm=kcl_max,
        residual_unit="A",
        condition_estimate=info.condition_inf_estimate,
        conservation=conservation,
    )
    if info.condition_inf_estimate is not None and info.condition_inf_estimate > 1e8:
        quality.warnings.append(
            f"MNA matrix is ill-conditioned (cond_inf ~ {info.condition_inf_estimate:.2e}); "
            "verify extreme resistance ratios."
        )
    ctx.update(1.0, "complete")
    return outputs, quality, {}

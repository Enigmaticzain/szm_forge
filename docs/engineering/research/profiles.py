"""Select reviewed expectations from source, before loading any product module."""

import ast
import builtins
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json

ROOTS = {
    "EXP-0231": ("cad_service/standard_parts.py", "build_gear_pair"),
    "EXP-0232": ("cad_kernel/constraints.py", "solve"),
}
REQUIRED = {
    "EXP-0231": ("cad_service/__init__.py",),
    "EXP-0232": (
        "cad_service/__init__.py",
        "cad_kernel/__init__.py",
        "cad_kernel/errors.py",
        "cad_kernel/sketch.py",
    ),
}
REVIEW = "trials/products/profiles.json"


def digest(items):
    return sha256(json.dumps(items, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def names(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def inert(node):
    """Only plain definitions without definition-time computation can be unrelated."""
    if isinstance(node, ast.FunctionDef):
        return not (
            node.decorator_list
            or getattr(node, "type_params", ())
            or node.returns
            or any(a.annotation for a in ast.walk(node.args) if isinstance(a, ast.arg))
            or any(
                d is not None and not isinstance(d, ast.Constant)
                for d in node.args.defaults + node.args.kw_defaults
            )
        )
    return (
        isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
        and isinstance(node.value, ast.Constant)
    )


def source_of(node, lines):
    # Use original text, including decorators, independent of Python's changing AST fields.
    first = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", ())])
    return "".join(lines[first - 1 : node.end_lineno])


@lru_cache(maxsize=12)
def projection(source, root):
    """Bind the entire reachable function group and remaining module initialization."""
    module = ast.parse(source)
    functions = {n.name: n for n in module.body if isinstance(n, ast.FunctionDef)}
    if root not in functions:
        raise ValueError("missing root")
    group = set()
    todo = [root]
    while todo:
        symbol = todo.pop()
        if symbol not in group:
            group.add(symbol)
            todo.extend(names(functions[symbol]) & functions.keys() - group)
    # Do not discard assignments, shadowing, calls, decorators or import changes.
    bound = Counter(n.name for n in module.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)))
    bound.update(n.id for n in ast.walk(module) if isinstance(n, ast.Name))
    bound.update(
        n.asname or n.name.split(".")[0] for n in ast.walk(module) if isinstance(n, ast.alias)
    )
    lines = source.split("\n")
    lines = [s + "\n" for s in lines]
    core, context = [], []
    for n in module.body:
        if isinstance(n, ast.FunctionDef) and n.name in group:
            if sum(isinstance(f, ast.FunctionDef) and f.name == n.name for f in module.body) != 1:
                raise ValueError("ambiguous function")
            core.append(source_of(n, lines))
            context.append({"function": n.name})
            continue
        if inert(n):
            symbol = n.name if isinstance(n, ast.FunctionDef) else n.targets[0].id
            if (
                bound[symbol] == 1
                and not symbol.startswith("__")
                and not hasattr(builtins, symbol)
                and n.col_offset == 0
                and n.end_col_offset == len(lines[n.end_lineno - 1].rstrip("\n").encode())
            ):
                continue
        context.append(source_of(n, lines))
    return dict(symbols=sorted(group), implementation=digest(core), context=digest(context))


@lru_cache(maxsize=10)
def sketch_adapter(source):
    targets = {"SketchSolveRequest", "_solve_kernel_sketch", "sketch_solve_route"}
    body = ast.parse(source).body
    nodes = [
        n
        for n in body
        if getattr(n, "name", None) in targets
        or (
            isinstance(n, ast.Try)
            and any(
                isinstance(t, ast.ImportFrom) and (t.module or "").startswith("cad_kernel")
                for t in ast.walk(n)
            )
        )
    ]
    if len(nodes) != 4:
        raise ValueError("missing or duplicate sketch adapter")
    # The reviewed try/except defines these imports and the availability flag.
    # A later assignment, deletion or alias can silently replace a route binding.
    bindings = targets | {"_KernelSketch", "_ConstraintFailure", "_InvalidProfile", "_HAS_KERNEL_SKETCH"}
    for statement in body:
        if statement in nodes:
            continue
        for part in ast.walk(statement):
            if (isinstance(part, ast.Name) and isinstance(part.ctx, (ast.Store, ast.Del))
                    and part.id in bindings):
                raise ValueError("sketch adapter binding changed")
            if isinstance(part, ast.alias):
                if part.name == "*" or (part.asname or part.name.split(".")[0]) in bindings:
                    raise ValueError("sketch adapter import changed")
            # Python stores these bindings as strings, without a Name(Store).
            # In particular an exception target is deleted on leaving its handler.
            if isinstance(part, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                                 ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
                if part.name in bindings:
                    raise ValueError("sketch adapter redefined")
            if isinstance(part, ast.MatchMapping) and part.rest in bindings:
                raise ValueError("sketch adapter redefined")
    return digest([source_of(n, source.splitlines(keepends=True)) for n in nodes])


def inspect(root, key, research):
    path, symbol = ROOTS[key]
    data = dict(projection((root / path).read_text(encoding="utf-8"), symbol))
    data["dependencies"] = {
        name: sha256((root / name).read_bytes()).hexdigest() for name in REQUIRED[key]
    }
    for name in ("requirements.txt", "trials/environment.json"):
        data["dependencies"][name] = sha256((research / name).read_bytes()).hexdigest()
    if key == "EXP-0232":
        data["adapter"] = sketch_adapter((root / "cad_service/main.py").read_text(encoding="utf-8"))
    return data


def identify(root, key, research, reviews):
    try:
        observed = inspect(root, key, research)
    except (OSError, SyntaxError, ValueError, RecursionError):
        return "unqualified"
    matches = [entry["variant"] for entry in reviews[key] if entry["signature"] == observed]
    return matches[0] if len(matches) == 1 else "unqualified"

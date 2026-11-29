"""Eligibility checks for strategy files (the information firewall).

A strategy may use only public game parameters, its own private value, the
offers and messages exchanged so far, and what it learned in development
(``negotiation.core``). :func:`check_strategy` enforces this with these checks:

(a) ``static_scan``: an AST scan of the source. Imports are limited to
    ``ALLOWED_ROOTS`` plus ``negotiation.core`` / ``negotiation.strategy_utils``;
    it flags eval/exec/open-style builtins, dunder and frame attributes,
    random-generator internals (``bit_generator``, ``seed_seq``, ...),
    dynamic attribute names, file/network I/O, module- or class-level mutable
    state, global random generators and other sources of nondeterminism.
(b) ``opponent_value_independence``: black box. The strategy X plays an
    opponent O with the actions recorded; then X plays a REPLAY of O's
    actions while O's private values are replaced by fresh draws (consistent
    with O's recorded offers, so the replay stays individually rational).
    X's action log must be identical. Both roles, several opponents and
    configs.
    ``seed_independence``: X plays O in a production-like match (values and
    breakdowns drawn from match seed s1); then X plays a replay of O under a
    different match seed s2 with its own values, both random streams
    (``strategy_seeds``) and the breakdown draws held fixed. X's action log
    must be identical, so nothing X sees may depend on the match seed.
(c) ``determinism``: same seed, same action log, also after other matches
    have run in between (catches state carried across matches); and
    ``subprocess_isolation``: the same match run in a fresh ``python -I``
    interpreter that imports the strategy from its file must give the same
    action-log hash (catches dependence on interpreter state).
(d) ``validity_ir``: no invalid actions and no individually irrational
    actions over the whole battery.
(e) ``speed``: seconds per pairing (one ``play_matches`` call) at a standard
    batch size, below a limit.

Run ``python -m negotiation.firewall <strategy_file.py> [--class NAME]``.
The dynamic checks call ``negotiation.engine.play_matches`` by default; any
function with the same signature can be passed (``play=``).
"""
from __future__ import annotations

import argparse
import ast
import dataclasses
import functools
import hashlib
import importlib
import importlib.util
import json
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional, Sequence, Union

import numpy as np

import negotiation
from negotiation import core
from negotiation.core import (ACCEPT, BUYER, CLAIM_FINAL, CLAIM_LIMIT, CLAIM_NONE, CLAIM_OUTSIDE,
                              NO_PRICE, OFFER, SELLER, WALK, Actions, EnvConfig, Strategy,
                              StrategySpec)

__all__ = [
    "Violation", "ScanReport", "scan_source", "scan_file", "load_strategy", "ReplayStrategy",
    "action_log", "action_log_hash", "CheckResult", "EligibilityReport", "check_strategy",
    "default_configs", "default_opponents", "ALLOWED_ROOTS", "ALLOWED_PROJECT_MODULES",
    "ProbeConcession", "ProbeRandomized", "ProbeClaimer", "ProbeHardliner", "ProbeAcceptor",
    "ProbeMemory", "main",
]

# ---------------------------------------------------------------------------
# (a) Static source scan
# ---------------------------------------------------------------------------
ALLOWED_ROOTS = frozenset({"numpy", "math", "__future__", "dataclasses", "typing", "functools",
                           "itertools", "collections"})
ALLOWED_PROJECT_MODULES = frozenset({"negotiation.core", "negotiation.strategy_utils"})
FORBIDDEN_BUILTINS = {
    "eval": "builtin", "exec": "builtin", "compile": "builtin", "__import__": "builtin",
    "globals": "builtin", "locals": "builtin", "vars": "builtin", "dir": "builtin",
    "breakpoint": "builtin", "help": "builtin", "exit": "builtin", "quit": "builtin",
    "open": "io", "input": "io", "print": "io",
    "id": "nondeterminism", "hash": "nondeterminism",
}
FRAME_ATTRS = frozenset({
    "f_back", "f_locals", "f_globals", "f_builtins", "f_code", "f_lasti", "f_trace", "_getframe",
    "gi_frame", "gi_code", "gi_yieldfrom", "cr_frame", "cr_code", "cr_await", "ag_frame", "ag_code",
    "tb_frame", "tb_next", "tb_lasti", "co_code", "co_consts", "co_names", "func_globals",
    "_current_frames",
})
ALLOWED_DUNDER_ATTRS = frozenset({"__init__", "__post_init__", "__name__", "__doc__"})
ALLOWED_DUNDER_NAMES = frozenset({"__name__", "__doc__", "__all__"})
NUMPY_IO = frozenset({"load", "save", "savez", "savez_compressed", "loadtxt", "savetxt",
                      "genfromtxt", "fromfile", "fromregex", "memmap", "DataSource", "lib",
                      "ctypeslib", "f2py", "distutils", "testing", "show_config", "info", "source"})
NUMPY_GLOBAL_STATE = frozenset({"seterr", "seterrcall", "set_printoptions", "setbufsize",
                                "set_string_function"})
IO_METHODS = frozenset({"tofile", "dump"})
UNSAFE_ATTRS = frozenset({"ctypes", "_ctypes", "cffi", "_cffi", "capsule"})   # raw memory access
# Internals of numpy's Generator / BitGenerator / SeedSequence. The bit generator's state and
# seed sequence can be inverted to the seed of the stream, so strategies may only draw from
# their generator (self.rng.integers(...), .random(...), .spawn(...), ...).
RNG_INTERNALS = frozenset({"bit_generator", "_bit_generator", "seed_seq", "_seed_seq", "jumped",
                           "jump_inplace", "advance", "random_raw", "generate_state", "spawn_key",
                           "n_children_spawned", "_legacy_seeding", "_poisson_lam_max"})
CODE_EVALUATING = frozenset({"typing.get_type_hints", "typing.ForwardRef", "typing._eval_type",
                             "typing.evaluate_forward_ref"})        # evaluate string annotations
ATTR_BUILTINS = frozenset({"getattr", "setattr", "delattr", "hasattr"})
SHARED_CACHES = frozenset({"functools.lru_cache", "functools.cache"})
SAFE_CONST_CALLS = frozenset({"tuple", "frozenset", "int", "float", "str", "bool", "complex",
                              "range", "abs", "round", "min", "max", "sum", "len", "pow", "divmod"})
NUMPY_SCALARS = frozenset({"numpy.float64", "numpy.float32", "numpy.int64", "numpy.int32",
                           "numpy.int16", "numpy.int8", "numpy.uint8", "numpy.bool_"})


@dataclass(frozen=True)
class Violation:
    rule: str          # import, builtin, io, dunder, frame, dynamic-attr, module-state,
    line: int          # global-random, nondeterminism, syntax
    col: int
    message: str

    def __str__(self):
        return f"line {self.line}:{self.col} [{self.rule}] {self.message}"


@dataclass
class ScanReport:
    path: str
    violations: list

    @property
    def passed(self) -> bool:
        return not self.violations


def _is_dunder(name: str) -> bool:
    return len(name) > 4 and name.startswith("__") and name.endswith("__")


def _format_fields_access_attributes(fmt: str) -> bool:
    """True if a str.format template reads attributes or items ('{0.x}', '{a[k]}'), including
    in nested format specs; an unparsable template counts as True."""
    import string
    try:
        for _, field_name, spec, _ in string.Formatter().parse(fmt):
            if field_name and ("." in field_name or "[" in field_name):
                return True
            if spec and "{" in spec and _format_fields_access_attributes(spec):
                return True
    except ValueError:
        return True
    return False


class _Scanner(ast.NodeVisitor):
    def __init__(self):
        self.v = []
        self.alias = {}           # local name -> canonical dotted path of an imported object
        self.module_names = set()  # names bound at module level
        self.called = set()        # ids of Name nodes that are the direct target of a call

    # -- helpers ---------------------------------------------------------
    def add(self, node, rule, msg):
        self.v.append(Violation(rule, getattr(node, "lineno", 0), getattr(node, "col_offset", 0), msg))

    def canonical(self, node) -> Optional[str]:
        """Dotted path of a Name/Attribute chain rooted at an imported alias, else None."""
        parts = []
        while isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        if isinstance(node, ast.Name) and node.id in self.alias:
            return ".".join([self.alias[node.id]] + parts[::-1])
        return None

    def check_path(self, node, path: str):
        if any(seg.startswith("_") and not _is_dunder(seg) for seg in path.split(".")[1:]):
            self.add(node, "private", f"'{path}': private module internals")
        if path in CODE_EVALUATING:
            self.add(node, "builtin", f"'{path}' evaluates code from strings")
        if path == "numpy.random" or path.startswith("numpy.random."):
            if path != "numpy.random.Generator":
                self.add(node, "global-random",
                         f"'{path}': use the strategy's own generator (info.rng / self.rng)")
        elif path.startswith("numpy."):
            sub = path.split(".")[1]
            if sub in NUMPY_IO:
                self.add(node, "io", f"'{path}' (file I/O or non-numeric numpy machinery)")
            elif sub in NUMPY_GLOBAL_STATE:
                self.add(node, "module-state", f"'{path}' changes global numpy state")
        elif path == "negotiation" or path.startswith("negotiation."):
            if not any(path == m or path.startswith(m + ".") for m in ALLOWED_PROJECT_MODULES):
                self.add(node, "import", f"'{path}': only negotiation.core and "
                                         "negotiation.strategy_utils may be used")
        if path in SHARED_CACHES:
            self.add(node, "module-state", f"'{path}' is a cache shared across instances and "
                                           "matches; cache in instance attributes instead")

    def root_name(self, node) -> Optional[str]:
        while isinstance(node, (ast.Attribute, ast.Subscript)):
            node = node.value
        return node.id if isinstance(node, ast.Name) else None

    # -- imports -----------------------------------------------------------
    def _check_module(self, node, mod: str) -> bool:
        root = mod.split(".")[0]
        if root == "random":
            self.add(node, "global-random", "module 'random': use info.rng")
            return False
        if root == "negotiation":
            if mod not in ALLOWED_PROJECT_MODULES:
                self.add(node, "import", f"module '{mod}' is not allowed")
                return False
            return True
        if root not in ALLOWED_ROOTS:
            rule = "io" if root in {"os", "io", "pathlib", "socket", "urllib", "http", "requests",
                                    "pickle", "shutil", "subprocess", "sqlite3", "tempfile"} else "import"
            self.add(node, rule, f"module '{mod}' is not allowed")
            return False
        self.check_path(node, mod)
        return True

    def visit_Import(self, node):
        for a in node.names:
            if self._check_module(node, a.name):
                if a.asname:
                    self.alias[a.asname] = a.name
                else:
                    root = a.name.split(".")[0]
                    if root == "negotiation":
                        self.add(node, "import", f"'import {a.name}' binds the whole package; "
                                                 f"use 'from {a.name} import ...' or an alias")
                    self.alias[root] = root

    def visit_ImportFrom(self, node):
        if node.level:
            self.add(node, "import", "relative imports are not allowed (single-file strategies)")
            return
        mod = node.module or ""
        if mod != "negotiation" and not self._check_module(node, mod):
            return
        for a in node.names:
            if a.name == "*":
                if mod == "negotiation":
                    self.add(node, "import", "'from negotiation import *' is not allowed")
                continue
            full = f"{mod}.{a.name}"
            if mod == "negotiation" and full not in ALLOWED_PROJECT_MODULES:
                self.add(node, "import", f"'{full}' is not allowed")
                continue
            self.check_path(node, full)
            self.alias[a.asname or a.name] = full

    # -- names and attributes ------------------------------------------------
    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load):
            if node.id in FORBIDDEN_BUILTINS and node.id not in self.alias:
                self.add(node, FORBIDDEN_BUILTINS[node.id], f"builtin '{node.id}' is not allowed")
            elif node.id in ATTR_BUILTINS and id(node) not in self.called and node.id not in self.alias:
                self.add(node, "dynamic-attr", f"'{node.id}' used as a value (attribute names unchecked)")
            elif _is_dunder(node.id) and node.id not in ALLOWED_DUNDER_NAMES:
                self.add(node, "dunder", f"name '{node.id}'")
            elif node.id in self.alias:
                self.check_path(node, self.alias[node.id])

    def visit_Attribute(self, node):
        chain, base = [], node
        while isinstance(base, ast.Attribute):
            chain.append(base.attr)
            base = base.value
        for attr in chain:
            if attr in FRAME_ATTRS:
                self.add(node, "frame", f"frame/code attribute '{attr}'")
            elif _is_dunder(attr) and attr not in ALLOWED_DUNDER_ATTRS:
                self.add(node, "dunder", f"attribute '{attr}'")
            elif attr in IO_METHODS:
                self.add(node, "io", f"'.{attr}' writes a file")
            elif attr in UNSAFE_ATTRS:
                self.add(node, "unsafe-attr", f"'.{attr}' gives raw memory access")
            elif attr in RNG_INTERNALS:
                self.add(node, "rng-internals", f"'.{attr}': random-generator internals (they can reveal "
                                                "the seed); only draw from self.rng")
        path = self.canonical(node)
        if path is not None:
            self.check_path(node, path)
        if not isinstance(base, ast.Name) or base.id not in self.alias:
            self.visit(base)

    def visit_Call(self, node):
        f = node.func
        if isinstance(f, ast.Name):
            self.called.add(id(f))
        if isinstance(f, ast.Name) and f.id not in self.alias:
            if f.id in ("getattr", "setattr", "delattr", "hasattr"):
                arg = node.args[1] if len(node.args) > 1 else None
                if not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
                    self.add(node, "dynamic-attr", f"{f.id}() with a non-literal attribute name")
                elif _is_dunder(arg.value) or arg.value in FRAME_ATTRS:
                    self.add(node, "dunder", f"{f.id}() on '{arg.value}'")
                elif arg.value in RNG_INTERNALS:
                    self.add(node, "rng-internals", f"{f.id}() on '{arg.value}' (random-generator internals)")
                elif arg.value in UNSAFE_ATTRS:
                    self.add(node, "unsafe-attr", f"{f.id}() on '{arg.value}'")
                if f.id in ("setattr", "delattr") and node.args:
                    root = self.root_name(node.args[0])
                    if root in self.module_names or root in self.alias:
                        self.add(node, "module-state", f"{f.id}() on module-level object '{root}'")
            elif f.id == "type" and len(node.args) == 1:
                self.add(node, "dynamic-attr", "type(x) exposes shared class state")
        if isinstance(f, ast.Attribute) and f.attr in ("format", "format_map"):
            lit = isinstance(f.value, ast.Constant) and isinstance(f.value.value, str)
            if lit and "__" in f.value.value:
                self.add(node, "dunder", "format string with dunder field access")
            elif not lit:
                self.add(node, "dynamic-attr", "str.format on a non-literal format string")
            elif _format_fields_access_attributes(f.value.value):
                self.add(node, "dynamic-attr", "format string with attribute or item access in a field "
                                               "(e.g. '{0.attr}'); format plain values instead")
        self.generic_visit(node)

    # -- state ---------------------------------------------------------------
    def _check_store_targets(self, node, targets):
        for t in targets:
            for sub in ast.walk(t):
                if isinstance(sub, (ast.Attribute, ast.Subscript)) and isinstance(sub.ctx, (ast.Store, ast.Del)):
                    root = self.root_name(sub)
                    if root in self.alias or root in self.module_names:
                        self.add(node, "module-state", f"mutates module-level object '{root}'")

    def visit_Assign(self, node):
        self._check_store_targets(node, node.targets)
        self.generic_visit(node)

    def visit_AugAssign(self, node):
        self._check_store_targets(node, [node.target])
        self.generic_visit(node)

    def visit_AnnAssign(self, node):
        self._check_store_targets(node, [node.target])
        self.generic_visit(node)

    def visit_Delete(self, node):
        self._check_store_targets(node, node.targets)
        self.generic_visit(node)

    def visit_Global(self, node):
        self.add(node, "module-state", "'global' statement (module-level state)")

    def visit_ClassDef(self, node):
        for st in node.body:
            if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Pass)):
                continue
            if isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant):
                continue
            if isinstance(st, ast.AnnAssign) and st.value is None:
                continue
            if isinstance(st, (ast.Assign, ast.AnnAssign)):
                if self._is_const(st.value) or self._is_field_call(st.value):
                    continue
                self.add(st, "module-state", "mutable class attribute (shared by all instances); "
                                             "set it in reset_match or __init__")
                continue
            self.add(st, "module-state", f"class-level statement '{type(st).__name__}'")
        self.generic_visit(node)

    def _is_field_call(self, node) -> bool:
        if not isinstance(node, ast.Call):
            return False
        path = self.canonical(node.func)
        return path == "dataclasses.field"

    def _is_const(self, node) -> bool:
        if node is None or isinstance(node, (ast.Constant, ast.Name, ast.Lambda)):
            return True
        if isinstance(node, ast.Tuple):
            return all(self._is_const(e) for e in node.elts)
        if isinstance(node, ast.UnaryOp):
            return self._is_const(node.operand)
        if isinstance(node, ast.BinOp):
            return self._is_const(node.left) and self._is_const(node.right)
        if isinstance(node, ast.BoolOp):
            return all(self._is_const(e) for e in node.values)
        if isinstance(node, ast.Compare):
            return self._is_const(node.left) and all(self._is_const(e) for e in node.comparators)
        if isinstance(node, ast.IfExp):
            return all(self._is_const(e) for e in (node.test, node.body, node.orelse))
        if isinstance(node, ast.Subscript):
            return self._is_const(node.value) and self._is_const(node.slice)
        if isinstance(node, ast.Slice):
            return all(self._is_const(e) for e in (node.lower, node.upper, node.step))
        if isinstance(node, ast.Attribute):
            return self.canonical(node) is not None
        if isinstance(node, ast.Call):
            f = node.func
            ok = (isinstance(f, ast.Name) and f.id in SAFE_CONST_CALLS and f.id not in self.alias)
            path = self.canonical(f)
            ok = ok or (path is not None and (path.startswith("math.") or path in NUMPY_SCALARS))
            return ok and all(self._is_const(a) for a in node.args) and \
                all(self._is_const(k.value) for k in node.keywords)
        return False

    def scan_module(self, tree: ast.Module):
        for st in tree.body:                       # collect module-level bindings first
            if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                self.module_names.add(st.name)
            elif isinstance(st, ast.Assign):
                for t in st.targets:
                    if isinstance(t, ast.Name):
                        self.module_names.add(t.id)
            elif isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
                self.module_names.add(st.target.id)
        self.visit(tree)                           # also records the import aliases
        self._module_body(tree.body)

    def _module_body(self, body):
        for st in body:
            if isinstance(st, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.AsyncFunctionDef,
                               ast.ClassDef, ast.Pass)):
                continue
            if isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and isinstance(st.value.value, str):
                continue                           # docstring
            if isinstance(st, (ast.Assign, ast.AnnAssign)):
                targets = st.targets if isinstance(st, ast.Assign) else [st.target]
                if not all(isinstance(t, (ast.Name, ast.Tuple)) for t in targets):
                    self.add(st, "module-state", "module-level assignment to an attribute or item")
                    continue
                names = [t.id for t in targets if isinstance(t, ast.Name)]
                if names == ["__all__"] and isinstance(st.value, (ast.List, ast.Tuple)):
                    continue
                if not self._is_const(st.value):
                    self.add(st, "module-state", "module-level value is not an immutable constant "
                                                 "(shared by every instance and match)")
                continue
            if isinstance(st, ast.If):
                test = st.test
                name = test.id if isinstance(test, ast.Name) else (
                    test.attr if isinstance(test, ast.Attribute) else None)
                if name == "TYPE_CHECKING":
                    self._module_body(st.body)
                    continue
            self.add(st, "module-state", f"module-level statement '{type(st).__name__}' "
                                         "(only imports, constants, functions and classes)")


def scan_source(source: str, path: str = "<string>") -> ScanReport:
    """Static AST scan of a strategy module's source (rule (a))."""
    try:
        tree = ast.parse(source, filename=path)
    except SyntaxError as e:
        return ScanReport(path, [Violation("syntax", e.lineno or 0, e.offset or 0, str(e.msg))])
    sc = _Scanner()
    sc.scan_module(tree)
    seen, out = set(), []
    for v in sorted(sc.v, key=lambda v: (v.line, v.col, v.rule)):
        key = (v.rule, v.line, v.message)
        if key not in seen:
            seen.add(key)
            out.append(v)
    return ScanReport(path, out)


def scan_file(path) -> ScanReport:
    path = Path(path)
    return scan_source(path.read_text(encoding="utf-8"), str(path))


# ---------------------------------------------------------------------------
# Loading strategies and reading engine results
# ---------------------------------------------------------------------------
def load_strategy(path, class_name: Optional[str] = None, params: Optional[dict] = None,
                  name: Optional[str] = None) -> StrategySpec:
    """Import a single-file strategy module from ``path`` and return a StrategySpec.

    The module gets a unique name derived from the path and the source hash,
    so an edited file is re-imported. Without ``class_name`` the file must
    define exactly one ``core.Strategy`` subclass. ``spec.meta`` records the
    source path, class, params and source sha256.
    """
    path = Path(path).resolve()
    src = path.read_bytes()
    digest = hashlib.sha256(src).hexdigest()
    modname = f"_negotiation_candidate_{hashlib.sha256(str(path).encode()).hexdigest()[:10]}_{digest[:12]}"
    mod = sys.modules.get(modname)
    if mod is None:
        spec = importlib.util.spec_from_file_location(modname, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[modname] = mod
        try:
            spec.loader.exec_module(mod)
        except BaseException:
            sys.modules.pop(modname, None)
            raise
    if class_name is None:
        found = [o for o in vars(mod).values() if isinstance(o, type) and issubclass(o, Strategy)
                 and o is not Strategy and o.__module__ == modname]
        if len(found) != 1:
            raise ValueError(f"{path}: found {len(found)} Strategy subclasses; pass class_name")
        cls = found[0]
    else:
        cls = getattr(mod, class_name)
    params = dict(params or {})
    factory = functools.partial(cls, **params) if params else cls
    return StrategySpec(name=name or cls.__name__, factory=factory, family="candidate",
                        meta={"source": str(path), "class": cls.__name__, "params": params,
                              "source_sha256": digest})


_LOG_FIELDS = ("moved", "kind", "price", "claim", "claim_value")
NOT_MOVED = -1     # engine.NOT_MOVED: log entry where the side did not move


def action_log(result, role: str) -> dict:
    """Per-side action log {moved, kind, price, claim, claim_value} -> arrays [n, K, T+1].

    Reads ``result.<role>_log`` (the engine's ``ActionLog``: raw actions,
    ``NOT_MOVED`` = -1 where the side did not move, ``BAD_FIELD`` = -2 for a
    non-integer field). Also accepts ``result.<role>_<field>`` arrays or
    ``result.actions[role]``. ``moved`` is derived from ``kind != -1`` if absent.
    """
    def pick(obj, f):
        return obj.get(f) if isinstance(obj, dict) else getattr(obj, f, None)

    src = None
    if getattr(result, f"{role}_log", None) is not None:
        src = getattr(result, f"{role}_log")
    elif getattr(result, f"{role}_kind", None) is not None:
        src = {f: getattr(result, f"{role}_{f}", None) for f in _LOG_FIELDS}
    else:
        for holder in ("actions", "action_log", "logs"):
            obj = getattr(result, holder, None)
            if isinstance(obj, dict) and role in obj:
                src = obj[role]
                break
    if src is None or pick(src, "kind") is None:
        raise AttributeError("result has no per-side action log; was record=True passed?")
    log = {f: np.asarray(pick(src, f)) for f in _LOG_FIELDS[1:]}
    moved = pick(src, "moved")
    log["moved"] = np.asarray(moved, dtype=bool) if moved is not None else log["kind"] != NOT_MOVED
    return log


def action_log_hash(result, role: str) -> str:
    """sha256 over a side's action log plus the public outcome (deal, price, end turn/reason)."""
    h = hashlib.sha256()
    log = action_log(result, role)
    arrays = [log[f] for f in _LOG_FIELDS] + [np.asarray(result.deal), np.asarray(result.price),
                                              np.asarray(result.end_turn), np.asarray(result.end_reason)]
    for a in arrays:
        a = np.ascontiguousarray(np.asarray(a).astype(np.int64))
        h.update(str(a.shape).encode())
        h.update(a.tobytes())
    return h.hexdigest()


class ReplayStrategy(Strategy):
    """Re-emits a recorded per-side action log turn by turn (for check (b)).

    Entries where the side moved are replayed raw (an invalid original action
    stays invalid); entries where it did not move are filled with a WALK,
    which the engine ignores for finished games.
    """

    name = "replay"

    def __init__(self, log: dict):
        self.moved = np.asarray(log["moved"], dtype=bool)
        self.log = {f: np.asarray(log[f], dtype=np.int64) for f in _LOG_FIELDS[1:]}

    def act(self, obs):
        g, t = obs.game_index, obs.t
        moved = self.moved[:, g, t]
        kind = np.where(moved, self.log["kind"][:, g, t], WALK)
        price = np.where(moved, self.log["price"][:, g, t], 0)
        claim = np.where(moved, self.log["claim"][:, g, t], CLAIM_NONE)
        cval = np.where(moved, self.log["claim_value"][:, g, t], 0)
        return Actions(kind, price, claim, cval)


# ---------------------------------------------------------------------------
# Probe opponents (valid, individually rational, deterministic given their rng)
# ---------------------------------------------------------------------------
class _Probe(Strategy):
    def _bounds(self):
        cfg = self.config
        if self.role == SELLER:
            r = np.ceil(self.value - 1e-9).astype(np.int64)
            return np.maximum(r, cfg.price_min), r <= cfg.price_max
        r = np.floor(self.value + 1e-9).astype(np.int64)
        return np.minimum(r, cfg.price_max), r >= cfg.price_min

    def _target(self, t, psi):
        cfg = self.config
        r, feasible = self._bounds()
        frac = (t / cfg.T) ** (1.0 / psi)
        if self.role == SELLER:
            tgt = np.ceil(cfg.price_max + (r - cfg.price_max) * frac).astype(np.int64)
            tgt = np.clip(tgt, r, cfg.price_max)
        else:
            tgt = np.floor(cfg.price_min + (r - cfg.price_min) * frac).astype(np.int64)
            tgt = np.clip(tgt, cfg.price_min, r)
        return tgt, feasible

    def _ir(self, p):
        return p >= self.value if self.role == SELLER else p <= self.value

    def _better_or_equal(self, standing, ref):
        return standing >= ref if self.role == SELLER else standing <= ref

    def _respond(self, obs, tgt, feasible, accept_ref=None):
        st = obs.standing
        has = st != NO_PRICE
        if obs.final_response:
            kind = np.where(has & self._ir(st), ACCEPT, WALK)
            return Actions(kind.astype(np.int64), np.zeros(len(kind), np.int64))
        ref = tgt if accept_ref is None else accept_ref
        acc = has & self._ir(st) & self._better_or_equal(st, ref)
        kind = np.where(acc, ACCEPT, np.where(feasible, OFFER, WALK)).astype(np.int64)
        return Actions(kind, np.where(kind == OFFER, tgt, 0).astype(np.int64))


class ProbeConcession(_Probe):
    """Time-dependent concession (Faratin et al. 1998): psi < 1 Boulware, > 1 Conceder."""

    def __init__(self, psi: float = 1.0):
        self.psi = float(psi)

    def act(self, obs):
        tgt, feas = self._target(obs.t, self.psi)
        return self._respond(obs, tgt, feas)


class ProbeRandomized(_Probe):
    """Concession with random jitter and a random acceptance margin (uses its own rng)."""

    def __init__(self, psi: float = 1.0, jitter: int = 4):
        self.psi, self.jitter = float(psi), int(jitter)

    def act(self, obs):
        tgt, feas = self._target(obs.t, self.psi)
        r, _ = self._bounds()
        j = self.rng.integers(0, self.jitter + 1, size=len(tgt))
        cfg = self.config
        if self.role == SELLER:
            tgt = np.clip(tgt + j, r, cfg.price_max)
            ref = tgt - self.rng.integers(0, 3, size=len(tgt))
        else:
            tgt = np.clip(tgt - j, cfg.price_min, r)
            ref = tgt + self.rng.integers(0, 3, size=len(tgt))
        return self._respond(obs, tgt, feas, accept_ref=ref)


class ProbeClaimer(_Probe):
    """Concession plus cheap talk: limit claims, outside-offer claims, final-offer claims."""

    def __init__(self, psi: float = 0.5):
        self.psi = float(psi)

    def act(self, obs):
        tgt, feas = self._target(obs.t, self.psi)
        a = self._respond(obs, tgt, feas)
        if self.config.claims_enabled:
            n = len(tgt)
            T = self.config.T
            if obs.t >= T - 4:
                claim = np.full(n, CLAIM_FINAL)
                val = np.zeros(n, np.int64)
            elif obs.t % 3 == 0:
                claim = np.full(n, CLAIM_OUTSIDE)
                shift = self.rng.integers(-5, 6, size=n)
                val = np.clip(tgt + shift, self.config.price_min, self.config.price_max)
            else:
                claim = np.full(n, CLAIM_LIMIT)
                val = tgt.copy()
            off = a.kind == OFFER
            a.claim = np.where(off, claim, CLAIM_NONE).astype(np.int64)
            a.claim_value = np.where(off, val, 0).astype(np.int64)
        return a


class ProbeHardliner(_Probe):
    """Always asks its extreme price; accepts only a standing offer within 10 points of it."""

    def act(self, obs):
        cfg = self.config
        r, feas = self._bounds()
        n = len(r)
        if self.role == SELLER:
            tgt = np.full(n, cfg.price_max, np.int64)
            ref = tgt - 10
        else:
            tgt = np.minimum(np.full(n, cfg.price_min, np.int64), r)
            ref = tgt + 10
        return self._respond(obs, tgt, feas, accept_ref=ref)


class ProbeAcceptor(_Probe):
    """Accepts any individually rational standing offer; otherwise offers its reservation price."""

    def act(self, obs):
        r, feas = self._bounds()
        st = obs.standing
        acc_ref = np.where(st != NO_PRICE, st, r)
        return self._respond(obs, r, feas, accept_ref=acc_ref)


class ProbeMemory(_Probe):
    """Concedes faster in later games of a match after failed games (exercises K > 1 memory)."""

    def reset_match(self, info):
        super().reset_match(info)
        self.fails = np.zeros(info.n)

    def act(self, obs):
        psi = 0.3 * (1.0 + self.fails)
        tgt_list = [self._target(obs.t, p) for p in np.unique(psi)]
        tgt = np.zeros(len(psi), np.int64)
        feas = np.zeros(len(psi), bool)
        for p, (tg, fe) in zip(np.unique(psi), tgt_list):
            m = psi == p
            tgt[m], feas[m] = tg[m], fe[m]
        return self._respond(obs, tgt, feas)

    def end_game(self, end):
        self.fails += ~end.deal


def default_opponents(include_baselines: bool = True) -> list:
    """The probe battery, plus ``negotiation.baselines.baseline_specs()`` when available."""
    probes = [
        StrategySpec("probe_boulware", functools.partial(ProbeConcession, 0.2), "probe"),
        StrategySpec("probe_linear", functools.partial(ProbeConcession, 1.0), "probe"),
        StrategySpec("probe_conceder", functools.partial(ProbeConcession, 5.0), "probe"),
        StrategySpec("probe_randomized", ProbeRandomized, "probe"),
        StrategySpec("probe_claimer", ProbeClaimer, "probe"),
        StrategySpec("probe_hardliner", ProbeHardliner, "probe"),
        StrategySpec("probe_acceptor", ProbeAcceptor, "probe"),
        StrategySpec("probe_memory", ProbeMemory, "probe"),
    ]
    if include_baselines:
        try:
            from negotiation import baselines
            probes += list(baselines.baseline_specs())
        except ImportError:
            pass
    return probes


def default_configs() -> list:
    """Configs covering K > 1, q = 0 and q > 0, claims on and off, a short horizon."""
    return [
        EnvConfig(K=1, q=0.0, claims_enabled=True, name="fw_K1_q0_claims"),
        EnvConfig(K=1, q=0.05, claims_enabled=False, name="fw_K1_q05_noclaims"),
        EnvConfig(K=3, q=0.05, claims_enabled=True, name="fw_K3_q05_claims"),
        EnvConfig(T=6, K=2, q=0.1, claims_enabled=True, name="fw_T6_K2_q10"),
    ]


# ---------------------------------------------------------------------------
# Dynamic checks
# ---------------------------------------------------------------------------
@dataclass
class CheckResult:
    name: str
    passed: bool
    skipped: bool = False
    details: list = field(default_factory=list)

    def line(self) -> str:
        status = "SKIP" if self.skipped else ("PASS" if self.passed else "FAIL")
        head = self.details[0] if self.details else ""
        return f"{status}  {self.name}: {head}"


@dataclass
class EligibilityReport:
    target: str
    checks: list
    scan: Optional[ScanReport] = None

    @property
    def passed(self) -> bool:
        return all(c.passed and not c.skipped for c in self.checks)

    def check(self, name: str) -> CheckResult:
        return next(c for c in self.checks if c.name == name)

    def format(self, verbose: bool = True) -> str:
        out = [f"Eligibility report for {self.target}: {'PASS' if self.passed else 'FAIL'}"]
        for c in self.checks:
            out.append("  " + c.line())
            if verbose and (not c.passed or c.skipped):
                out.extend("      " + d for d in c.details[1:20])
        return "\n".join(out)


def _resolve(ref: str):
    mod, _, attr = ref.partition(":")
    obj = importlib.import_module(mod)
    for part in attr.split("."):
        obj = getattr(obj, part)
    return obj


def _ref_of(fn) -> Optional[str]:
    mod, qn = getattr(fn, "__module__", None), getattr(fn, "__qualname__", None)
    return f"{mod}:{qn}" if mod and qn and "<" not in qn else None


def _config_to_dict(cfg: EnvConfig) -> dict:
    return dataclasses.asdict(cfg)


def _config_from_dict(d: dict) -> EnvConfig:
    return EnvConfig(**{k: (tuple(v) if isinstance(v, list) else v) for k, v in d.items()})


def _play(play, X: StrategySpec, O, role, cfg, n, seed, record=True, x_values=None, o_values=None, **kw):
    x, o = X.build(), (O.build() if isinstance(O, StrategySpec) else O)
    if role == SELLER:
        return play(x, o, cfg, n, seed, record=record, seller_values=x_values, buyer_values=o_values, **kw)
    return play(o, x, cfg, n, seed, record=record, seller_values=o_values, buyer_values=x_values, **kw)


def _battery_seed(rng) -> int:
    """A 128-bit match seed (production seeds are large random integers too)."""
    return int.from_bytes(rng.bytes(16), "little")


def _seed_independence(play_fn, spec, items, rng):
    """Check (seed independence) on ``items`` = [(config, opponent, role, n), ...].

    Run 1 is a production-like match (values and breakdowns drawn from match seed s1, default
    strategy streams). Run 2 uses a different match seed s2 but keeps everything the strategy
    may legitimately depend on: its own values, both strategy streams (``strategy_seeds``),
    the breakdown uniforms, and the opponent's actions (a replay). Its action log must not change.
    Returns (pairings checked, problems, engine_error)."""
    problems, done = [], 0
    for cfg, O, role, n in items:
        opp = _other(role)
        oname = getattr(O, "name", "opponent")
        s1, s2 = _battery_seed(rng), _battery_seed(rng)
        try:
            r1 = _play(play_fn, spec, O, role, cfg, n, s1, True)
        except Exception as e:  # noqa: BLE001
            problems.append(f"{cfg.name} vs {oname} as {role} (n={n}): exception {e!r}")
            continue
        u = getattr(r1, "uniforms", None)
        streams = getattr(r1, "strategy_seeds", None)
        if u is None or streams is None:
            return done, problems, "the engine result records no breakdown uniforms / strategy seeds"
        own = r1.costs if role == SELLER else r1.values
        oth = r1.values if role == SELLER else r1.costs
        try:
            r2 = _play(play_fn, spec, ReplayStrategy(action_log(r1, opp)), role, cfg, n, s2, True, own, oth,
                       strategy_seeds=tuple(streams), breakdown_uniforms=u)
        except TypeError as e:
            return done, problems, f"the engine does not support strategy_seeds / breakdown_uniforms ({e})"
        except Exception as e:  # noqa: BLE001
            problems.append(f"{cfg.name} vs replay({oname}) as {role} (n={n}): exception {e!r}")
            continue
        done += 1
        mm = _first_mismatch(action_log(r1, role), action_log(r2, role))
        if mm:
            f, m, k, t, cnt = mm
            problems.append(f"{cfg.name} vs {oname} as {role} (n={n}): {cnt} action entries changed when "
                            f"only the match seed changed (own values, both random streams, breakdown draws "
                            f"and the opponent's actions fixed; first: {f} at match {m}, game {k}, turn {t})")
        elif _first_mismatch(action_log(r1, opp), action_log(r2, opp)) or \
                not np.array_equal(np.asarray(r1.price), np.asarray(r2.price)):
            problems.append(f"{cfg.name} vs {oname} as {role} (n={n}): INCONCLUSIVE, the replay did not "
                            "reproduce the opponent's play")
    return done, problems, None


def _other(role):
    return BUYER if role == SELLER else SELLER


def _redraw_values(result, opp_role, cfg, rng, ir_consistent=True):
    """New private values for the opponent: consistent with its recorded actions (IR), or,
    with ``ir_consistent=False``, fresh draws from the whole grid."""
    if not ir_consistent:
        orig = np.asarray(result.values if opp_role == BUYER else result.costs, dtype=float)
        grid = cfg.value_grid if opp_role == BUYER else cfg.cost_grid
        new = rng.choice(grid, size=orig.shape)
        return new, float(np.mean(new != orig))
    log = action_log(result, opp_role)
    off = log["moved"] & (log["kind"] == OFFER)
    price = np.asarray(result.price)
    reason = np.asarray(result.end_reason)
    if opp_role == BUYER:
        orig = np.asarray(result.values, dtype=float)
        bound = np.where(off, log["price"], -np.inf).max(axis=2)
        acc = reason == core.END_ACCEPT_BUYER
        bound = np.where(acc, np.maximum(bound, price), bound)
        grid = cfg.value_grid
        ok = lambda b: grid >= b - 1e-9
    else:
        orig = np.asarray(result.costs, dtype=float)
        bound = np.where(off, log["price"], np.inf).min(axis=2)
        acc = reason == core.END_ACCEPT_SELLER
        bound = np.where(acc, np.minimum(bound, price), bound)
        grid = cfg.cost_grid
        ok = lambda b: grid <= b + 1e-9
    new = orig.copy()
    for idx in np.ndindex(orig.shape):
        cand = grid[ok(bound[idx])]
        diff = cand[cand != orig[idx]]
        if diff.size:
            new[idx] = diff[rng.integers(diff.size)]
    return new, float(np.mean(new != orig))


def _first_mismatch(a: dict, b: dict):
    for f in _LOG_FIELDS:
        if a[f].shape != b[f].shape:
            return f, -1, -1, -1, int(max(a[f].size, b[f].size))
        bad = np.argwhere(np.asarray(a[f]) != np.asarray(b[f]))
        if bad.size:
            m, k, t = bad[0]
            return f, int(m), int(k), int(t), int(len(bad))
    return None


def check_strategy(target: Union[str, Path, StrategySpec], class_name: Optional[str] = None,
                   params: Optional[dict] = None, *, play: Union[str, Callable] = "negotiation.engine:play_matches",
                   extra_sys_path: Sequence[str] = (), configs=None, opponents=None, n: int = 64,
                   seed: int = 20261129, subprocess_check: bool = True, speed_limit: float = 2.0,
                   speed_n: int = 1000, timeout: float = 300.0, static_only: bool = False,
                   redraw_unconstrained: bool = True) -> EligibilityReport:
    """Run the eligibility checks (a)-(e) on a strategy file or a StrategySpec.

    ``target``: a path to a single-file strategy (with ``class_name``/``params``),
    or a StrategySpec whose ``meta['source']`` names its file (needed for the
    static scan and the subprocess check; without it those checks are
    reported as skipped, which fails eligibility). ``play``: the engine's
    ``play_matches`` or a ``"module:function"`` reference (the subprocess
    check needs the reference form). A skipped check fails the report.
    ``redraw_unconstrained``: also replay with the opponent's values redrawn from
    the whole grid (the engine counts but executes IR violations, so the replay
    is unaffected); this has more power than IR-consistent redraws alone.
    """
    if isinstance(target, StrategySpec):
        spec = target
        src = spec.meta.get("source")
        label = f"{spec.name} ({src})" if src else spec.name
    else:
        spec = None
        src = str(Path(target).resolve())
        label = f"{src}" + (f"::{class_name}" if class_name else "")
    checks = []
    scan = scan_file(src) if src else None
    if scan is None:
        checks.append(CheckResult("static_scan", False, True, ["no source file to scan"]))
    else:
        checks.append(CheckResult("static_scan", scan.passed, False,
                                  [f"{len(scan.violations)} violation(s)"] + [str(v) for v in scan.violations]))
    report = EligibilityReport(label, checks, scan)
    if static_only:
        return report
    for p in extra_sys_path:
        if p not in sys.path:
            sys.path.insert(0, p)
    play_ref = play if isinstance(play, str) else _ref_of(play)
    try:
        play_fn = _resolve(play) if isinstance(play, str) else play
    except (ImportError, AttributeError) as e:
        for nm in ("opponent_value_independence", "seed_independence", "determinism", "validity_ir",
                   "subprocess_isolation", "speed"):
            checks.append(CheckResult(nm, False, True, [f"engine unavailable: {e}"]))
        return report
    if spec is None:
        try:
            spec = load_strategy(src, class_name, params)
        except Exception as e:  # noqa: BLE001 - report any import-time failure
            checks.append(CheckResult("load", False, False, [f"could not load strategy: {e!r}"]))
            return report
    configs = default_configs() if configs is None else list(configs)
    opponents = default_opponents() if opponents is None else list(opponents)
    rng = np.random.default_rng(seed)

    # (b) + (d): battery with replays
    indep, valid = [], []
    n_pairs, changed_total, first_run = 0, [], None
    for ci, cfg in enumerate(configs):
        for O in opponents:
            for role in (SELLER, BUYER):
                opp = _other(role)
                s = int(rng.integers(2**31))
                xv = rng.choice(cfg.cost_grid if role == SELLER else cfg.value_grid, size=(n, cfg.K))
                ov = rng.choice(cfg.cost_grid if opp == SELLER else cfg.value_grid, size=(n, cfg.K))
                try:
                    r1 = _play(play_fn, spec, O, role, cfg, n, s, True, xv, ov)
                except Exception as e:  # noqa: BLE001
                    valid.append(f"{cfg.name} vs {O.name} as {role}: exception {e!r}")
                    continue
                if first_run is None:
                    first_run = (cfg, O, role, s, xv, ov, action_log(r1, role))
                n_pairs += 1
                inv = int(getattr(r1, f"invalid_{role}"))
                irv = int(getattr(r1, f"ir_violations_{role}"))
                if inv or irv:
                    valid.append(f"{cfg.name} vs {O.name} as {role}: {inv} invalid, {irv} IR violations")
                log_x = action_log(r1, role)
                for mode in (True, False) if redraw_unconstrained else (True,):
                    tag = "IR-consistent" if mode else "unconstrained"
                    new_ov, frac = _redraw_values(r1, opp, cfg, rng, ir_consistent=mode)
                    changed_total.append(frac)
                    replay = ReplayStrategy(action_log(r1, opp))
                    try:
                        r2 = _play(play_fn, spec, replay, role, cfg, n, s, True, xv, new_ov)
                    except Exception as e:  # noqa: BLE001
                        indep.append(f"{cfg.name} vs replay({O.name}) as {role}: exception {e!r}")
                        break
                    mm = _first_mismatch(log_x, action_log(r2, role))
                    if mm:
                        f, m, k, t, cnt = mm
                        indep.append(f"{cfg.name} vs {O.name} as {role} ({tag} redraw): {cnt} action "
                                     f"entries changed when only the opponent's private values changed "
                                     f"(first: {f} at match {m}, game {k}, turn {t})")
                        break
                    if _first_mismatch(action_log(r1, opp), action_log(r2, opp)) or \
                            not np.array_equal(np.asarray(r1.price), np.asarray(r2.price)):
                        indep.append(f"{cfg.name} vs {O.name} as {role} ({tag} redraw): INCONCLUSIVE, the "
                                     "replay did not reproduce the opponent's play (the engine treated it "
                                     "differently)")
                        break
    frac_changed = float(np.mean(changed_total)) if changed_total else 0.0
    checks.append(CheckResult("opponent_value_independence", not indep and n_pairs > 0, False,
                              [f"{n_pairs} pairings x replay, opponent values changed in "
                               f"{frac_changed:.0%} of games; {len(indep)} problem(s)"] + indep))
    checks.append(CheckResult("validity_ir", not valid and n_pairs > 0, False,
                              [f"{n_pairs} pairings; {len(valid)} with invalid or IR-violating actions"] + valid))

    # seed independence: only the match seed changes; actions must not
    items = [(cfg, O, role, n) for cfg in configs for O in opponents for role in (SELLER, BUYER)]
    done, seed_problems, engine_err = _seed_independence(play_fn, spec, items, rng)
    if engine_err:
        checks.append(CheckResult("seed_independence", False, True, [engine_err]))
    else:
        checks.append(CheckResult("seed_independence", not seed_problems and done > 0, False,
                                  [f"{done} pairings re-run with a different match seed; "
                                   f"{len(seed_problems)} problem(s)"] + seed_problems))

    # (c) determinism: repeat the first pairings, and the very first again after everything else
    det = []
    if first_run is not None:
        reps = []
        for cfg in configs[:2]:
            O = opponents[0]
            for role in (SELLER, BUYER):
                s = int(rng.integers(2**31))
                a = action_log(_play(play_fn, spec, O, role, cfg, n, s), role)
                b = action_log(_play(play_fn, spec, O, role, cfg, n, s), role)
                reps.append((cfg.name, O.name, role, _first_mismatch(a, b)))
        cfg, O, role, s, xv, ov, log0 = first_run
        again = action_log(_play(play_fn, spec, O, role, cfg, n, s, True, xv, ov), role)
        reps.append((cfg.name, O.name, role + " (after other matches)", _first_mismatch(log0, again)))
        for cname, oname, role, mm in reps:
            if mm:
                det.append(f"{cname} vs {oname} as {role}: same seed, different actions "
                           f"({mm[4]} entries; first: {mm[0]} at match {mm[1]}, game {mm[2]}, turn {mm[3]})")
        checks.append(CheckResult("determinism", not det, False,
                                  [f"{len(reps)} repeated runs; {len(det)} differ"] + det))
    else:
        checks.append(CheckResult("determinism", False, True, ["no successful run"]))

    # (c) clean-subprocess check
    if not subprocess_check:
        checks.append(CheckResult("subprocess_isolation", False, True, ["disabled by caller"]))
    elif not src or play_ref is None:
        checks.append(CheckResult("subprocess_isolation", False, True,
                                  ["needs a source file and a 'module:function' engine reference"]))
    else:
        checks.append(_subprocess_check(spec, src, play_fn, play_ref, extra_sys_path, configs[0], n,
                                        seed, timeout))

    # (e) speed
    cfg = EnvConfig()
    times = []
    try:
        for role in (SELLER, BUYER):
            t0 = time.perf_counter()
            _play(play_fn, spec, StrategySpec("probe_linear", functools.partial(ProbeConcession, 1.0)),
                  role, cfg, speed_n, seed + 1, record=False)
            times.append(time.perf_counter() - t0)
        worst = max(times)
        checks.append(CheckResult("speed", worst <= speed_limit, False,
                                  [f"{worst:.3f} s per pairing (n={speed_n}, K={cfg.K}, T={cfg.T}); "
                                   f"limit {speed_limit:.3f} s"]))
    except Exception as e:  # noqa: BLE001
        checks.append(CheckResult("speed", False, False, [f"exception {e!r}"]))
    return report


_SUBPROCESS_RUNNER = (
    "import json, sys\n"
    "args = json.loads(sys.argv[1])\n"
    "sys.path[:0] = args['sys_path']\n"
    "from negotiation.firewall import _subprocess_entry\n"
    "print(json.dumps(_subprocess_entry(args)))\n"
)


def _subprocess_entry(args: dict) -> dict:
    play_fn = _resolve(args["play"])
    spec = load_strategy(args["path"], args["class_name"], args["params"])
    opp = StrategySpec("probe_linear", functools.partial(ProbeConcession, 1.0))
    cfg = _config_from_dict(args["config"])
    out = {}
    for role in (SELLER, BUYER):
        r = _play(play_fn, spec, opp, role, cfg, args["n"], args["seed"])
        out[role] = action_log_hash(r, role)
    return out


def _subprocess_check(spec, src, play_fn, play_ref, extra_sys_path, cfg, n, seed, timeout) -> CheckResult:
    pkg_root = str(Path(negotiation.__file__).resolve().parent.parent)
    args = dict(play=play_ref, path=src, class_name=spec.meta.get("class"),
                params=spec.meta.get("params") or {}, config=_config_to_dict(cfg), n=n, seed=seed + 7,
                sys_path=[pkg_root] + [str(Path(p).resolve()) for p in extra_sys_path])
    try:
        json.dumps(args)
    except TypeError:
        return CheckResult("subprocess_isolation", False, True, ["params are not JSON-serializable"])
    opp = StrategySpec("probe_linear", functools.partial(ProbeConcession, 1.0))
    local = {}
    for role in (SELLER, BUYER):
        local[role] = action_log_hash(_play(play_fn, spec, opp, role, cfg, n, seed + 7), role)
    try:
        proc = subprocess.run([sys.executable, "-I", "-c", _SUBPROCESS_RUNNER, json.dumps(args)],
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return CheckResult("subprocess_isolation", False, False, [f"subprocess timed out after {timeout} s"])
    if proc.returncode != 0:
        tail = proc.stderr.strip().splitlines()[-3:]
        return CheckResult("subprocess_isolation", False, False, ["subprocess failed"] + tail)
    remote = json.loads(proc.stdout.strip().splitlines()[-1])
    bad = [r for r in (SELLER, BUYER) if remote.get(r) != local[r]]
    detail = (f"action-log hashes {'differ' if bad else 'match'} between this interpreter and a fresh "
              f"'python -I' subprocess" + (f" (roles: {', '.join(bad)})" if bad else ""))
    return CheckResult("subprocess_isolation", not bad, False, [detail])


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m negotiation.firewall",
                                 description="Eligibility checks (information firewall) for a strategy file.")
    ap.add_argument("path", help="single-file strategy module")
    ap.add_argument("--class", dest="class_name", help="strategy class (default: the only one)")
    ap.add_argument("--params", default="{}", help="JSON dict of constructor parameters")
    ap.add_argument("--n", type=int, default=64, help="matches per pairing in the battery")
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--play", default="negotiation.engine:play_matches",
                    help="engine function as module:function")
    ap.add_argument("--sys-path", action="append", default=[], help="extra import path (repeatable)")
    ap.add_argument("--no-subprocess", action="store_true")
    ap.add_argument("--speed-limit", type=float, default=2.0, help="seconds per pairing")
    ap.add_argument("--speed-n", type=int, default=1000)
    ap.add_argument("--static-only", action="store_true")
    a = ap.parse_args(argv)
    rep = check_strategy(a.path, a.class_name, json.loads(a.params), play=a.play,
                         extra_sys_path=a.sys_path, n=a.n, seed=a.seed,
                         subprocess_check=not a.no_subprocess, speed_limit=a.speed_limit,
                         speed_n=a.speed_n, static_only=a.static_only)
    print(rep.format())
    return 0 if rep.passed else 1


if __name__ == "__main__":
    sys.exit(main())

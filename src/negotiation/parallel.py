"""A small fork-based parallel map shared by the discovery modules.

Strategy specs may hold closures (the human-calibrated profiles do), so they
cannot be pickled. ``fork_map`` therefore stores the specs in a module-level
context *before* forking; workers inherit it and receive only small picklable
tasks. Results come back in task order. ``processes <= 1`` runs in-process
(the same code path, used by the tests and for determinism checks).
"""
from __future__ import annotations

import multiprocessing as mp
import traceback
import warnings

__all__ = ["fork_map", "context"]

_CONTEXT: dict = {}


def context() -> dict:
    """The context dict visible to tasks (in the parent or a forked worker)."""
    return _CONTEXT


def _call(args):
    fn, task = args
    try:
        return fn(task)
    except Exception as e:  # make failures readable across the process boundary
        raise RuntimeError(f"task {task!r} failed: {e!r}\n{traceback.format_exc()}") from None


def fork_map(fn, tasks, ctx: dict, processes: int = 1, chunksize: int | None = None, consume=None):
    """``[fn(t) for t in tasks]`` with ``context()`` set to ``ctx``; parallel with fork.

    With ``consume``, each result is handed to ``consume(result)`` in task order as it
    arrives and not kept (returns None), so large results never pile up in memory."""
    tasks = list(tasks)
    saved = dict(_CONTEXT)
    _CONTEXT.clear()
    _CONTEXT.update(ctx)
    out = None if consume is not None else []
    take = consume if consume is not None else out.append
    try:
        if processes is None or processes <= 1 or len(tasks) <= 1 or "fork" not in mp.get_all_start_methods():
            for t in tasks:
                take(_call((fn, t)))
            return out
        chunk = chunksize or max(1, len(tasks) // (processes * 8))
        with warnings.catch_warnings():
            # See tournament.py: idle BLAS threads make Python warn about fork; workers do no BLAS.
            warnings.filterwarnings("ignore", message=r".*use of fork\(\) may lead to deadlocks.*",
                                    category=DeprecationWarning)
            with mp.get_context("fork").Pool(processes) as pool:
                for r in pool.imap(_call, [(fn, t) for t in tasks], chunksize=chunk):
                    take(r)
        return out
    finally:
        _CONTEXT.clear()
        _CONTEXT.update(saved)

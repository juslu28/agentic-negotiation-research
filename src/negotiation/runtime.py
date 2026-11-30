"""Interpreter settings for reproducible runs: ``PYTHONHASHSEED=0`` everywhere.

String hashing (and with it the iteration order of sets of strings) changes from
process to process unless ``PYTHONHASHSEED`` is fixed. Every subprocess the
project starts gets ``PYTHONHASHSEED=0`` (:func:`subprocess_env`,
:func:`hashseed_environ`), and the command-line tools re-execute themselves
with it when it is not set (:func:`ensure_hashseed`).
"""
from __future__ import annotations

import contextlib
import os
import sys

__all__ = ["HASHSEED", "hashseed_active", "subprocess_env", "hashseed_environ", "ensure_hashseed"]

HASHSEED = "0"
_GUARD = "NEGOTIATION_HASHSEED_REEXEC"


def hashseed_active() -> bool:
    """True if this interpreter runs with ``PYTHONHASHSEED=0`` (hash randomization off)."""
    return sys.flags.hash_randomization == 0


def subprocess_env(hashseed=HASHSEED) -> dict:
    """The current environment without any ``PYTHON*`` variable, plus ``PYTHONHASHSEED``.

    Use it with ``python -s -P`` (no user site-packages, no script directory on
    ``sys.path``): that is ``python -I`` minus ``-E``, which would ignore
    ``PYTHONHASHSEED``."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env["PYTHONHASHSEED"] = str(hashseed)
    return env


@contextlib.contextmanager
def hashseed_environ(hashseed=HASHSEED):
    """Temporarily set ``PYTHONHASHSEED`` in ``os.environ`` (for child interpreters started inside,
    e.g. a multiprocessing pool with the spawn or forkserver start method)."""
    old = os.environ.get("PYTHONHASHSEED")
    os.environ["PYTHONHASHSEED"] = str(hashseed)
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("PYTHONHASHSEED", None)
        else:
            os.environ["PYTHONHASHSEED"] = old


def ensure_hashseed() -> None:
    """Re-execute the current command with ``PYTHONHASHSEED=0`` unless it is already active.

    Call it only from a ``__main__`` block (it replaces the process). If the
    interpreter ignores the environment (``-E``/``-I``) or a re-exec already
    happened, it warns on stderr and continues instead of looping."""
    if hashseed_active():
        return
    if os.environ.get(_GUARD) or sys.flags.ignore_environment:
        print("warning: could not set PYTHONHASHSEED=0 (interpreter started with -E or -I?); "
              "string hashing is randomized in this run", file=sys.stderr)
        return
    env = dict(os.environ, PYTHONHASHSEED=HASHSEED, **{_GUARD: "1"})
    sys.stdout.flush()
    sys.stderr.flush()
    os.execve(sys.executable, [sys.executable, *sys.orig_argv[1:]], env)

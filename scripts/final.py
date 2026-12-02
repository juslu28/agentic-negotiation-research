#!/usr/bin/env python
"""Command line of the guarded final evaluation (protocol 8 step 8).

    python scripts/final.py run [--resume --reason TEXT] [--processes 4]   # PRODUCTION (runs once)
    python scripts/final.py dry-run [--scale full|tiny] [--n 200]           # mock R from F, TEST seeds
    python scripts/final.py manifest1 | manifest2 | verify                   # coordinator helpers

Everything is implemented in ``src/negotiation/final.py``; the JSON formats and the procedure are in
``docs/final_evaluation.md``. Every run uses PYTHONHASHSEED=0 (the script re-executes itself with it).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from negotiation import runtime  # noqa: E402
from negotiation.final import main  # noqa: E402

if __name__ == "__main__":
    runtime.ensure_hashseed()
    sys.exit(main())

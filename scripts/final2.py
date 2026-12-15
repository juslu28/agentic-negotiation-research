#!/usr/bin/env python
"""Command line of the iteration-2 guarded final evaluation.

    python scripts/final2.py run --seeds .sealed/iter2/seeds.json [--processes 3]      # PRODUCTION (runs once)
    python scripts/final2.py run --seeds ... --resume --reason TEXT [--deviation LABEL]
    python scripts/final2.py dry-run [--scale full|tiny] [--n 200]                      # MOCK inputs, TEST seeds
    python scripts/final2.py manifest1 --seeds ... | manifest2 | verify [--seeds ...] | amend --file F --deviation L

Everything is in ``src/negotiation/final2.py``; formats and procedure in ``docs/final2_evaluation.md``.
Every run uses PYTHONHASHSEED=0 (the script re-executes itself with it).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from negotiation import runtime  # noqa: E402
from negotiation.final2 import main  # noqa: E402

if __name__ == "__main__":
    runtime.ensure_hashseed()
    sys.exit(main())

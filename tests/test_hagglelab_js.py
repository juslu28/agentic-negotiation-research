"""Runs the HaggleLab logic self-test (scripts/site/hagglelab_selftest.mjs) under Node, when Node is installed:
E2 rules, every bot against every bot in both roles (valid and individually rational), hand-checked moves, the
recommender's 10% rule and the practice simulator."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_hagglelab_logic():
    r = subprocess.run(["node", str(ROOT / "scripts" / "site" / "hagglelab_selftest.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.startswith("ok")

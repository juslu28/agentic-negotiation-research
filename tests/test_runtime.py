"""PYTHONHASHSEED=0 for subprocesses and command-line tools (negotiation.runtime)."""
import json
import os
import subprocess
import sys
from pathlib import Path

from negotiation import runtime

TESTS = Path(__file__).resolve().parent
SRC = TESTS.parent / "src"
GOOD = TESTS / "fixtures" / "strategies" / "good_linear.py"
PROBE = "import sys; print(hash('abc'), sys.flags.hash_randomization)"


def _env_without_hashseed():
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONHASHSEED", "NEGOTIATION_HASHSEED_REEXEC")}
    env["PYTHONPATH"] = str(SRC)
    return env


def test_subprocess_env_sets_hashseed_and_drops_python_variables(monkeypatch):
    monkeypatch.setenv("PYTHONPATH", "/nowhere")
    monkeypatch.setenv("PYTHONHASHSEED", "77")
    env = runtime.subprocess_env(5)
    assert env["PYTHONHASHSEED"] == "5" and "PYTHONPATH" not in env
    out = [subprocess.run([sys.executable, "-s", "-P", "-c", PROBE], env=runtime.subprocess_env(h),
                          capture_output=True, text=True).stdout.split() for h in (0, 0, 7)]
    assert out[0] == out[1] and out[0][1] == "0" and out[2][1] == "1" and out[2][0] != out[0][0]


def test_hashseed_environ_restores_the_environment(monkeypatch):
    monkeypatch.delenv("PYTHONHASHSEED", raising=False)
    with runtime.hashseed_environ():
        assert os.environ["PYTHONHASHSEED"] == "0"
    assert "PYTHONHASHSEED" not in os.environ
    monkeypatch.setenv("PYTHONHASHSEED", "3")
    with runtime.hashseed_environ():
        pass
    assert os.environ["PYTHONHASHSEED"] == "3"


def test_ensure_hashseed_reexecs_and_never_loops():
    code = ("from negotiation import runtime; runtime.ensure_hashseed(); import os, sys; "
            "print(sys.flags.hash_randomization, os.environ['PYTHONHASHSEED'])")
    p = subprocess.run([sys.executable, "-c", code], env=_env_without_hashseed(), capture_output=True, text=True)
    assert p.stdout.split() == ["0", "0"], p.stderr
    code = (f"import sys; sys.path.insert(0, {str(SRC)!r}); from negotiation import runtime; "
            "runtime.ensure_hashseed(); print(sys.flags.hash_randomization)")
    p = subprocess.run([sys.executable, "-E", "-c", code], env=_env_without_hashseed(), capture_output=True,
                       text=True, timeout=60)
    assert p.stdout.split() == ["1"] and "could not set PYTHONHASHSEED=0" in p.stderr


def test_command_line_tools_reexec_with_hashseed_zero(tmp_path):
    env = _env_without_hashseed()
    fw = subprocess.run([sys.executable, "-m", "negotiation.firewall", str(GOOD), "--static-only"], env=env,
                        capture_output=True, text=True, timeout=120)
    assert fw.returncode == 0 and "(PYTHONHASHSEED=0)" in fw.stdout, fw.stdout + fw.stderr
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text(json.dumps({"key": "k", "games_charged": 4, "budget_games": 10,
                                  "engine_fingerprint": "x", "worker": "w"}) + "\n")
    hz = subprocess.run([sys.executable, "-m", "negotiation.harness", "status", str(ledger)], env=env,
                        capture_output=True, text=True, timeout=120)
    assert hz.returncode == 0 and "PYTHONHASHSEED=0" in hz.stdout, hz.stdout + hz.stderr

"""Tests for the runtime production-seed file."""
import json

import pytest

from negotiation import seeds
from discovery_seeds import TEST_SEEDS


def test_load_validate_and_derive(tmp_path, monkeypatch):
    monkeypatch.delenv(seeds.ENV_VAR, raising=False)
    with pytest.raises(RuntimeError, match="not committed"):
        seeds.load_seeds()
    p = tmp_path / "s.json"
    data = seeds.new_seed_file(p)
    with pytest.raises(FileExistsError):
        seeds.new_seed_file(p)
    monkeypatch.setenv(seeds.ENV_VAR, str(p))
    s = seeds.load_seeds()
    assert s.arena(11) == data["arena_ai"][11] and s.control(5) == data["control_seeds"][4]
    assert s.control_eval(1, 0) != s.control_eval(1, 1) != s.control_eval(2, 1)
    assert s.tune_eval("static", 0) != s.tune_eval("adaptive", 0)
    bad = dict(TEST_SEEDS, arena_ai=[1, 2])
    with pytest.raises(ValueError):
        seeds.Seeds(bad)
    with pytest.raises(KeyError):
        seeds.Seeds({k: v for k, v in TEST_SEEDS.items() if k != "selection_S"})
    assert seeds.load_seeds(TEST_SEEDS).selection == 400


def test_no_production_seeds_in_config():
    from negotiation import discovery_config as dc
    assert not any(hasattr(dc, k) for k in ("arena_seed", "SELECT_SEED", "derive_seed", "_ENTROPY"))

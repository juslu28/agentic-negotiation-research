"""Iteration 2, published agents, development half F2 (``negotiation.literature.registry_e2``): the registry
matches the public split; the three ported families reproduce iteration 1's held-out files; the guarded E2
rescaling leaves E0 unchanged; every instance is eligible (firewall) and valid, IR and deterministic in E2."""
import json
from pathlib import Path

import numpy as np
import pytest

from negotiation import baselines as bl
from negotiation import firewall as fw
from negotiation.core import EnvConfig
from negotiation.e2 import E2, make_e2
from negotiation.engine import play_matches
from negotiation.literature.registry_e2 import F2_FAMILIES, F2_PARAMS, f2_family_of, f2_specs

ROOT = Path(__file__).resolve().parents[1]
PLAY = "negotiation.engine:play_matches"
E0 = EnvConfig(q=0.05, claims_enabled=False)
SPECS = f2_specs()
BASELINES = [bl.linear_spec(), bl.boulware_spec(), bl.conceder_spec(), bl.hardliner_spec(),
             bl.split_difference_spec()]
LOGF = ("moved", "kind", "price")


def _log_hash(spec, opp, role, cfg, n, seed):
    return fw.action_log_hash(fw._play(fw._resolve(PLAY), spec, opp, role, cfg, n, seed), role)


def test_registry_matches_public_split():
    public = json.loads((ROOT / "iter2/pools/L_split_public.json").read_text())
    assert sorted(F2_FAMILIES) == sorted(public["F2"]) and len(F2_FAMILIES) == 12
    assert len(SPECS) == 24 and len({s.name for s in SPECS}) == 24
    for fam, facs in F2_FAMILIES.items():
        a, b = (f() for f in facs)
        assert a.meta["params"] != b.meta["params"] and a.meta["source"] == b.meta["source"]
        assert Path(a.meta["source"]).is_file() and f2_family_of(a.name) == fam == a.meta["library_family"]
        assert a.build().name == a.name
        json.dumps(a.meta["params"]), json.dumps(b.meta["params"])


@pytest.mark.parametrize("fam,files", [
    ("bayesian-reservation-learner", ("bayesian_reservation_learner_1.py", "bayesian_reservation_learner_2.py")),
    ("cuhkagent", ("cuhkagent_1.py", "cuhkagent_2.py")),
    ("zero-intelligence-constrained-trader", ("zic_improve.py", "zic_independent.py")),
])
def test_ports_reproduce_iteration1_files(fam, files):
    """Same instances as iteration 1: identical action logs in E2 and E0, both roles."""
    for fac, fname in zip(F2_FAMILIES[fam], files):
        orig = fw.load_strategy(ROOT / "heldout/L_R" / fam / fname)
        for cfg in (E2, E0):
            for opp in (bl.linear_spec(), bl.hardliner_spec()):
                for role in ("seller", "buyer"):
                    assert _log_hash(fac(), opp, role, cfg, 500, 3) == _log_hash(orig, opp, role, cfg, 500, 3)


E0_HASHES = {   # computed with the iteration-1 modules (commit bd6df8c): E0 vs linear, n = 2000, seed 5
    ("aspiration_adaptation", 1, "seller"): "14f6213c6cb5d32662b14d1781201c341dc0cfed59825af57416bc85a434afb3",
    ("aspiration_adaptation", 1, "buyer"): "a181c5fde80d8fd9521ca0d38dd93f5239966d1b3f035e6b3f92659c2c016107",
    ("aspiration_adaptation", 2, "seller"): "6b0c5a23b3597f5efb1a77364b47fe58694ce02a6e221a894d336c0c4c6027da",
    ("aspiration_adaptation", 2, "buyer"): "d1da1e5d7811d09dcc3d9541588cbb395719bdeecbb2711922ed399804e6c625",
    ("gahboninho", 1, "seller"): "771444251df383569fc52e179d82b86d45da4a9ec3ba34880213e59b91fd4266",
    ("gahboninho", 1, "buyer"): "dcfb22893479499cf57911a98f4d1f16cc082c178bfe325e802af162a52b2f6a",
    ("gahboninho", 2, "seller"): "0c368a2fc6296b33581261abce698b2d18274028261285905c55532c45d4a595",
    ("gahboninho", 2, "buyer"): "519a816fe0e1c4c005fd4a8f49d9e490e52e65c73f4c119461b0c16158c6fe0e",
}


def test_e2_rescaling_leaves_e0_unchanged():
    for (fam, inst, role), h in E0_HASHES.items():
        assert _log_hash(F2_FAMILIES[fam][inst - 1](), bl.linear_spec(), role, E0, 2000, 5) == h


def test_e2_rescaling_factor_is_one_at_t20():
    """At T = 20 the ordered-mode constants equal the E0 ones (factor 19/(T - 1) = 1): same values, same
    play under ordered and independent configs."""
    spec = F2_FAMILIES["aspiration_adaptation"][0]()
    e2_t20 = make_e2(T=20)
    ind_t20 = EnvConfig(T=20, q=0.0, claims_enabled=False)
    c = np.full((300, 1), 30.5)
    v = np.full((300, 1), 80.5)
    a = play_matches(spec, bl.boulware_spec(), e2_t20, 300, 1, record=True, seller_values=c, buyer_values=v)
    b = play_matches(spec, bl.boulware_spec(), ind_t20, 300, 1, record=True, seller_values=c, buyer_values=v)
    assert np.array_equal(a.seller_log.price, b.seller_log.price)


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.name)
def test_valid_ir_deterministic_in_e2(spec):
    for opp in BASELINES + [spec]:
        for seller, buyer, side in ((spec, opp, "seller"), (opp, spec, "buyer")):
            r = play_matches(seller, buyer, E2, 400, 17, record=True)
            assert getattr(r, f"invalid_{side}") == 0 and getattr(r, f"ir_violations_{side}") == 0, (opp.name, side)
            assert (getattr(r, f"{side}_payoff") >= 0).all() and (r.end_turn <= E2.T).all()
            r2 = play_matches(seller, buyer, E2, 400, 17, record=True)
            la, lb = getattr(r, f"{side}_log"), getattr(r2, f"{side}_log")
            assert all(np.array_equal(getattr(la, f), getattr(lb, f)) for f in LOGF)


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.name)
def test_firewall_in_e2(spec):
    """Static scan, opponent-value and seed independence, validity/IR, determinism and speed in E2 (the
    clean-subprocess check runs in scripts/iter2/l_f2_report.py, which records every check)."""
    rep = fw.check_strategy(spec, play=PLAY, configs=[E2], production_config=E2, n=32,
                            opponents=fw.default_opponents(include_baselines=False) + BASELINES,
                            production_opponents=BASELINES[:2], production_sizes=(2000,),
                            subprocess_check=False, speed_n=10_000, speed_limit=1.0)
    failed = [c for c in rep.checks if c.name != "subprocess_isolation" and not (c.passed and not c.skipped)]
    assert not failed, rep.format()


def test_agentgg_published_schedule():
    """L(time) follows the published knots: 0.9 at time 0.2 and N at time 0.995."""
    g = F2_FAMILIES["agentgg"][0]().build()
    g.n, g.N = 1, np.array([0.6])
    assert g.lower(0.2)[0] == pytest.approx(0.9) and g.lower(0.995)[0] == pytest.approx(0.6)
    assert g.lower(1.0)[0] == pytest.approx(-0.4 + 1.4 * 0.6)


def test_nice_tit_for_tat_self_play_meets_near_the_midpoint():
    spec = F2_FAMILIES["nice_tit_for_tat"][0]()
    r = play_matches(spec, spec, E2, 1, 0, record=True, seller_values=np.array([[20.5]]),
                     buyer_values=np.array([[80.5]]))
    assert r.deal[0, 0] and 35 <= r.price[0, 0] <= 65

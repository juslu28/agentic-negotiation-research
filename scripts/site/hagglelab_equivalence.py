"""Cross-language equivalence test data for HaggleLab's JavaScript ports (app/js/hagglelab/bots.js).

For every port (a Python strategy and the JS family that claims to reproduce it), the Python strategy plays
``n`` random E2 games per role against a mix of opponents (a seeded random individually rational opponent and
several common tactics), with the engine's action log on. The traces (values, the public offers and every action
the Python strategy took) are written to a JSON file; ``scripts/site/hagglelab_equivalence.mjs`` replays each
decision with the JS port and reports any difference in the action (kind, and price for offers).

    PYTHONPATH=src python scripts/site/hagglelab_equivalence.py --out /tmp/eq.json [--n 2000]
    node scripts/site/hagglelab_equivalence.mjs /tmp/eq.json

``tests/test_hagglelab_js.py`` runs both. The ports are: the members of the frozen ranking set that
``app/data/strategy_names_v2.json`` gives a ``js_impl``, the practice bots of the real build
(``build_hagglelab.REAL_BOTS``), the 24 development variants of the 12 common tactics and commit(f).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from negotiation.core import NO_PRICE, SELLER, BUYER, Strategy, StrategySpec  # noqa: E402
from negotiation.e2 import E2  # noqa: E402
from negotiation.engine import play_matches  # noqa: E402
from negotiation.strategy_utils import make_actions, reservation_price  # noqa: E402

NAMES = ROOT / "app" / "data" / "strategy_names_v2.json"
RANKING = ROOT / "iter2" / "freeze" / "ranking_set.json"


def _builder():
    spec = importlib.util.spec_from_file_location("build_hagglelab", Path(__file__).resolve().parent / "build_hagglelab.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class RandomIR(Strategy):
    """A seeded random opponent that never loses money: offers a uniform whole price between its limit and its
    extreme price, accepts an individually rational standing offer with probability ``p_acc`` (half the time at
    the final response) and walks with probability ``p_walk``. It makes the traces visit many states."""

    name = "random_ir"

    def __init__(self, p_acc: float = 0.12, p_walk: float = 0.01):
        self.p_acc, self.p_walk = float(p_acc), float(p_walk)

    def start_game(self, start) -> None:
        super().start_game(start)
        self.seller = self.role == SELLER
        self.r = reservation_price(self.role, self.value)

    def act(self, obs):
        cfg, n = self.config, self.n
        u = self.rng.random(n)
        x = self.rng.random(n)
        lo = np.where(self.seller, self.r, cfg.price_min)
        hi = np.where(self.seller, cfg.price_max, self.r)
        price = (lo + np.floor(x * (hi - lo + 1))).astype(np.int64).clip(lo, hi)
        st = obs.standing
        ok = (st != NO_PRICE) & ((st >= self.r) if self.seller else (st <= self.r))
        if obs.final_response:
            acc = ok & (u < 0.5)
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        return make_actions(price, accept=ok & (u < self.p_acc), walk=(u > 1 - self.p_walk) & (obs.t >= 1))


def opponents() -> list:
    """(spec, share of the games): half the games against random opponents, the rest against tactics."""
    from negotiation import tactics
    from negotiation.attackers import holdout_spec
    rnd = [StrategySpec("random_ir", RandomIR), StrategySpec("random_ir_patient", lambda: RandomIR(0.04, 0.0))]
    tac = [tactics.tactic_spec("pushover", psi=5.0), tactics.tactic_spec("boulware", psi=0.3, margin=4),
           tactics.tactic_spec("split", open_frac=0.5, accept_gap=2), tactics.tactic_spec("hardliner", margin=20),
           holdout_spec(6), tactics.tactic_spec("tft", mode="relative", initial_frac=0.2),
           tactics.tactic_spec("conceder", psi=4.0, margin=3), tactics.tactic_spec("nibbler", open_frac=0.6, nibble=3, accept_gap=4)]
    return [(s, 0.25) for s in rnd] + [(s, 0.5 / len(tac)) for s in tac]


def ports() -> list:
    """[{id, js: {family, params}, spec: StrategySpec}] for every port to check."""
    from negotiation import tactics
    from negotiation.attackers import commit_spec
    from negotiation.final import build_spec
    out = []
    rs = {m["name"]: m for m in json.loads(RANKING.read_text())["members"]}
    if NAMES.exists():
        for m in json.loads(NAMES.read_text())["strategies"]:
            if m.get("js_impl"):
                e = rs[m["code_name"]]
                out.append(dict(id="member:" + m["code_name"], js=m["js_impl"],
                                spec=build_spec(m["code_name"], e["entry"], e.get("author") or "x", ROOT)))
    bh = _builder()
    for b in bh.REAL_BOTS:
        out.append(dict(id="bot:" + b["id"], js=b["js_impl"], spec=bh.python_spec(b["python"], rs, ROOT)))
    for fam in tactics.FAMILIES:
        for nm, p in tactics.variants(fam, "dev"):
            out.append(dict(id="tactic:" + nm, js=dict(family=fam, params=p), spec=tactics.tactic_spec(fam, nm, **p)))
    for f in (0.3, 0.5, 0.7, 0.9):
        out.append(dict(id=f"commit({f})", js=dict(family="commit", params=dict(f=f)), spec=commit_spec(f)))
    return out


def traces(spec: StrategySpec, role: str, n: int, seed: int) -> list:
    """[[cost, value, offers, actions], ...]: ``n`` games of ``spec`` in ``role``; actions = [[t, kind, price]]."""
    games = []
    opp = opponents()
    counts = [int(round(w * n)) for _, w in opp]
    counts[0] += n - sum(counts)
    for j, ((o, _), k) in enumerate(zip(opp, counts)):
        if k <= 0:
            continue
        s, b = (spec, o) if role == SELLER else (o, spec)
        res = play_matches(s, b, E2, k, seed + 7919 * j, record=True)
        log = res.seller_log if role == SELLER else res.buyer_log
        for i in range(k):
            et = int(res.end_turn[i, 0])
            offers = [int(x) for x in res.offers[i, 0, :min(et, E2.T)]]
            acts = [[t, int(log.kind[i, 0, t]), int(log.price[i, 0, t])] for t in range(E2.T + 1) if log.moved[i, 0, t]]
            games.append([float(res.costs[i, 0]), float(res.values[i, 0]), offers, acts])
    return games


def build(n: int = 2000, seed: int = 20261216, only=None) -> dict:
    from negotiation.theory_e2 import optimal_margin, posted_price
    g = np.arange(100) + 0.5
    out = {"format": "hagglelab-equivalence/v1", "n_per_role": n, "ports": [],
           "posted_price": {"grid": g.tolist(), "seller": posted_price(SELLER, g, E2).tolist(),
                            "buyer": posted_price(BUYER, g, E2).tolist(), "m_star": int(optimal_margin(E2))}}
    for p in ports():
        if only and not any(x in p["id"] for x in only):
            continue
        for role in (SELLER, BUYER):
            out["ports"].append(dict(id=p["id"], js=p["js"], role=role, games=traces(p["spec"], role, n, seed)))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--n", type=int, default=2000, help="games per role per port (default 2,000)")
    ap.add_argument("--only", nargs="*", help="substrings of port ids to keep")
    a = ap.parse_args(argv)
    data = build(a.n, only=a.only)
    a.out.write_text(json.dumps(data, separators=(",", ":")))
    print(f"wrote {a.out}: {len(data['ports'])} port-roles x {a.n} games")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

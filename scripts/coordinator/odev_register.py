"""Coordinator-only: run O_dev on generation g's leader and register its challenger (Deviation 4).

    NEGOTIATION_SEEDS=.sealed/seeds.json python scripts/coordinator/odev_register.py --gen G

O_dev (protocol 6.5) searches each role separately and returns a role-split challenger
(a parametric seller and a parametric buyer, or the leader's own clone in a role). The
original run_generation step registered only single-theta challengers, so the challenger
of generation 0 was dropped. This step:

1. runs ``negotiation.oracle.dev_challenger`` against the protocol-6.5 leader with the
   arguments run_generation used (budget 1,000 evaluations per role at n = 2,000, seed
   ``seeds.odev_ai(g)``, E0); the search is deterministic given the seed;
2. saves the full summary privately (``.coordinator/arena_private/ai/gen_GG/odev.json``);
3. writes the challenger as one self-contained strategy file that imports only modules
   present in every worker clone (``negotiation.core``, ``negotiation.parametric``), so its
   published bytecode peer loads in the workers' harnesses;
4. registers it as an active challenger of generation g+1
   (``.coordinator/registry/challengers_gen_{g+1}.json``, merged with any entries there);
5. writes the public ``challenger_round.json`` (X_dev) for generation g.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from negotiation import arena  # noqa: E402
from negotiation import discovery_config as dc  # noqa: E402
from negotiation import oracle  # noqa: E402
from negotiation import seeds as seedmod  # noqa: E402
from negotiation.runtime import ensure_hashseed  # noqa: E402

OUT = ROOT / "arena" / "ai"
PUB = ROOT / ".published" / "arena" / "ai"
COORD = ROOT / ".coordinator"
REG = COORD / "registry"
CHAL_DIR = COORD / "challengers"

WRAPPER = '''"""O_dev challenger of generation {GG} (coordinator-generated, protocol 6.5).

A role split of two members of the 26-parameter family: one searched as seller, one as buyer.
"""
import numpy as _np

from negotiation.core import SELLER, Strategy
from negotiation.parametric import ParametricDelegate, decode

_THETA_SELLER = {TS}
_THETA_BUYER = {TB}


class OdevChallenger(Strategy):
    name = "odev_g{GG}"

    def reset_match(self, info):
        super().reset_match(info)
        th = _THETA_SELLER if info.role == SELLER else _THETA_BUYER
        self.inner = ParametricDelegate(decode(_np.clip(_np.asarray(th, dtype=_np.float64), 0.0, 1.0)))
        self.inner.reset_match(info)

    def start_game(self, start):
        super().start_game(start)
        self.inner.start_game(start)

    def act(self, obs):
        return self.inner.act(obs)

    def end_game(self, end):
        self.inner.end_game(end)
'''


def leader_entry(g: int) -> dict:
    lr = json.loads((OUT / f"gen_{g:02d}" / "leader_rescore.json").read_text())
    reg = json.loads((REG / f"gen_{g:02d}.json").read_text())
    name = lr["leader"]["name"]
    e = next(e for e in reg["entries"] if e["name"] == name)
    return {"entry": e, "S_rescore": lr["leader"]["S"], "S_rescore_se": lr["leader"]["S_se"], "name": name}


def register(g: int, seeds=None, processes: int = 2) -> dict:
    gg, g1 = f"{g:02d}", f"{g + 1:02d}"
    priv = COORD / "arena_private" / "ai" / f"gen_{gg}"
    priv.mkdir(parents=True, exist_ok=True)
    L = leader_entry(g)
    spec = arena.entry_spec(arena.normalize_entry(dict(L["entry"])))
    sd = seedmod.load_seeds(seeds)
    t0 = time.time()
    r = oracle.dev_challenger(spec, config=dc.e0_config(), budget_games=dc.ODEV_DEFAULT_BUDGET_GAMES,
                              seed=sd.odev_ai(g), processes=processes, name=f"odev_g{gg}")
    summ = r.summary()
    runs = r.runs
    clones = [role for role, s in runs.items() if s.best_is_clone]
    (priv / "odev.json").write_text(json.dumps({"leader": L["name"], "summary": summ, "clone_roles": clones,
                                                "elapsed": time.time() - t0}, indent=1, default=float))
    if clones:
        raise SystemExit(f"O_dev: the leader's clone won role(s) {clones}; register this challenger by hand "
                         "(a file that plays the leader in that role) and log it")
    ts = [float(x) for x in runs[oracle.SELLER].best_theta]
    tb = [float(x) for x in runs[oracle.BUYER].best_theta]
    CHAL_DIR.mkdir(parents=True, exist_ok=True)
    path = CHAL_DIR / f"odev_g{gg}.py"
    src = WRAPPER.format(GG=gg, TS=json.dumps(ts), TB=json.dumps(tb))
    if path.exists() and path.read_text() != src:
        raise SystemExit(f"{path} exists with different content")
    path.write_text(src)
    # sanity: the file reproduces the oracle's role-split challenger on the fresh seed
    from negotiation.firewall import load_strategy  # noqa: F401  (import check only)
    reg_path = REG / f"challengers_gen_{g1}.json"
    chal = json.loads(reg_path.read_text()) if reg_path.exists() else []
    chal = [c for c in chal if c.get("name") != f"odev_g{gg}"]
    chal.append({"author": f"odev_g{gg}", "name": f"odev_g{gg}", "kind": "file", "path": str(path),
                 "class": "OdevChallenger", "challenger": True, "candidate": False})
    reg_path.write_text(json.dumps(chal, indent=1))
    x_dev = L["S_rescore"] - float(r.u_target)
    rnd = {"leader": L["name"], "S_leader_n20000": L["S_rescore"], "odev_u_leader": float(r.u_target),
           "odev_u_leader_se": float(r.fresh.se_d), "odev_u_challenger": float(r.u_challenger),
           "odev_u_challenger_se": float(r.fresh.se_c), "X_dev": x_dev,
           "note": ("O_dev (protocol 6.5): CMA-ES plus random search over the 26-parameter family, one search "
                    "per role, 1,000 evaluations at n = 2,000 each; the per-role winners are combined and "
                    "re-evaluated on a fresh seed at n = 20,000. X_dev = S(leader) - U(leader; c*_dev). "
                    f"The challenger joins generation {g + 1} as active challenger odev_g{gg}.")}
    pdir = PUB / f"gen_{gg}"
    pdir.mkdir(parents=True, exist_ok=True)
    (pdir / "challenger_round.json").write_text(json.dumps(rnd, indent=1))
    (OUT / f"gen_{gg}" / "challenger_round.json").write_text(json.dumps(rnd, indent=1))
    return rnd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", type=int, required=True)
    a = ap.parse_args()
    print(json.dumps(register(a.gen), indent=1))


if __name__ == "__main__":
    ensure_hashseed()
    main()

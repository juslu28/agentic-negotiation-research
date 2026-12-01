"""FAKE K strategy code (test fixture; invented content).

A time-dependent concession to the own reservation price with a 0/1-point jitter from the strategy's
own stream; it accepts a standing offer within accept_gap of its own next offer and, at the final
response, any individually rational offer. Valid and individually rational."""
import json
from pathlib import Path

import numpy as np

from kdata import CELLS
from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy, StrategySpec


class FakeHumanK(Strategy):
    def __init__(self, params, name="fake-k"):
        self.params = dict(params)
        self.name = name

    def act(self, obs):
        cfg, n = self.config, self.n
        seller = self.role == SELLER
        v = np.asarray(self.value, float)
        r = np.ceil(v - 1e-9).astype(np.int64) if seller else np.floor(v + 1e-9).astype(np.int64)
        feas = (r <= cfg.price_max) if seller else (r >= cfg.price_min)
        frac = min(1.0, obs.t / (cfg.T - 1)) ** (1.0 / self.params["psi"])
        ext = cfg.price_max if seller else cfg.price_min
        j = self.rng.integers(0, int(self.params["jitter"]) + 1, size=n)
        if seller:
            my = np.clip(np.ceil(ext + (r - ext) * frac).astype(np.int64) + j, np.maximum(r, cfg.price_min), cfg.price_max)
        else:
            my = np.clip(np.floor(ext + (r - ext) * frac).astype(np.int64) - j, cfg.price_min, np.minimum(r, cfg.price_max))
        st = np.asarray(obs.standing)
        has = st != NO_PRICE
        ir = (st >= r) if seller else (st <= r)
        if obs.final_response:
            kind = np.where(has & ir & feas, ACCEPT, WALK).astype(np.int64)
            return Actions(kind, np.zeros(n, np.int64))
        gap = int(self.params["accept_gap"])
        near = (st >= my - gap) if seller else (st <= my + gap)
        kind = np.where(has & ir & near & feas, ACCEPT, np.where(feas, OFFER, WALK)).astype(np.int64)
        return Actions(kind, np.where(kind == OFFER, my, 0).astype(np.int64))


def profile_specs(path, variant="K"):
    """One StrategySpec per fitted profile (the loader convention of negotiation.opponents.human)."""
    rec = json.loads(Path(path).read_text())
    out = []
    for name, p in rec["profiles"].items():
        assert p["cell"] in CELLS
        out.append(StrategySpec(name=f"human-K-{name}",
                                factory=(lambda params=p["params"], nm=name: FakeHumanK(params, nm)),
                                family="human-calibrated",
                                meta={"profile": name, "cell": p["cell"], "variant": variant}))
    return out


k_profile_specs = profile_specs   # the real sealed K module's loader name (adapter K_LOADER)

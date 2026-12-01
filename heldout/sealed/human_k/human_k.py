"""Variant K human-calibrated opponent for E0 (SEALED: never shown to discovery workers).

K is structurally different from the repository's variants A and B
(``negotiation.opponents.human``). See SPEC.md for the full rationale.

* Policy class: empirical conditional-action resampling (a k-nearest-neighbour
  case-based policy), not fitted parametric hazards.
  - At each response the model computes its decision state: the relative gap,
    its round, the opponent's last concession fraction, and its own cumulative
    concession.
  - It maps the state to a cell of a fixed grid. For every grid cell, the k = 30
    nearest DEV human decisions are precomputed (own category-band cell
    preferred, pooled DEV as fallback).
  - It then replays one of those decisions, chosen with its own random stream:
    the human's action (counter / accept / walk), and for a counter, that
    human's concession fraction of the gap.
* Level mapping (K3, scenario zone): every game draws a DEV scenario of the
  profile's cell. A CB scenario's bargaining zone runs from the buyer's target
  b x L up to the listing L.
  - The seller's cost sits at the zone's low end, so the seller opens at
    cost x (that scenario's effective opening / buyer target). This is a
    randomized markup, about 1.1-2.0.
  - The buyer's value sits at the high end, so the buyer counters at value x
    (another scenario's first counter / listing).
  - Draws are redone every game, so an opening is only a noisy signal of the
    value.
* Individually rational always (it holds at its limit when the drawn action is
  infeasible). Claims are never made and never read. Deterministic given
  ``info.rng``. Vectorized over the batch.

``level="listing"`` replaces the K3 mapping with the CraigslistBargain
situation (seller opens at omega x price_max, buyer counters at rho1 x ask).
It is used only for validation against CB dialogues.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy, StrategySpec

HERE = Path(__file__).resolve().parent
DEV_FILE = HERE / "profiles" / "human_k_dev.json"
HELDOUT_FILE = HERE / "profiles" / "human_k_heldout.json"
COUNTER_A, ACCEPT_A, WALK_A = 0, 1, 2

_FILES: dict = {}
_TABLES: dict = {}


def register(record: dict) -> str:
    """Keep an in-memory K record (validation folds); returns a key usable as ``path``."""
    key = "mem:" + hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()
    _FILES[key] = record
    return key


def load_file(path) -> tuple:
    """(key, parsed JSON) of a K profile file or registered record, cached."""
    if isinstance(path, str) and path.startswith("mem:"):
        return path, _FILES[path]
    path = Path(path).resolve()
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha not in _FILES:
        _FILES[sha] = json.loads(raw)
    return sha, _FILES[sha]


def grid_centers(h: dict) -> np.ndarray:
    xs, ks, cs = h["x_centers"], h["kopp_centers"], h["cown_centers"]
    out = [(x, r, k, c) for x in xs for r in (1, 2, 3) for k in ks for c in cs]
    return np.asarray(out, float)                     # [G, 4]


def grid_index(h: dict, x, r, kopp, cown) -> np.ndarray:
    ix = np.digitize(x, h["x_edges"])
    ir = np.clip(r, 1, 3) - 1
    ik = np.where(np.isnan(kopp), 0, 1 + np.digitize(np.nan_to_num(kopp), h["kopp_edges"]))
    ic = np.digitize(cown, h["cown_edges"])
    nk, nc = len(h["kopp_centers"]), len(h["cown_centers"])
    return ((ix * 3 + ir) * nk + ik) * nc + ic


def neighbour_tables(sha: str, rec: dict, role: str, cell: int) -> tuple:
    """Precomputed k nearest DEV decisions for every grid cell: (act, kappa) [G, k]."""
    key = (sha, role, cell)
    if key not in _TABLES:
        h = rec["hyper"]
        d = rec["decisions"][role]
        kopp = np.asarray(d["kopp"], float)
        F = np.column_stack([d["x"], d["r"], np.where(np.isnan(kopp), h["none_code"], kopp),
                             d["cown"]]).astype(float)
        C = grid_centers(h)
        C[:, 2] = np.where(C[:, 2] < 0, h["none_code"], C[:, 2])
        sc = np.asarray([h["scale"][k] for k in ("x", "r", "kopp", "cown")], float)
        D = (((C[:, None, :] - F[None, :, :]) / sc) ** 2).sum(axis=2)
        D += h["cell_penalty"] * (np.asarray(d["cell"]) != cell)[None, :]
        idx = np.argsort(D, axis=1, kind="stable")[:, : h["k"]]
        act = np.asarray(d["act"], np.int8)[idx]
        kap = np.asarray(d["kappa"], float)[idx]
        _TABLES[key] = (act, kap)
    return _TABLES[key]


def _cell_values(block: dict, cell: int, min_n: int) -> np.ndarray:
    v = np.asarray(block["v"], float)
    c = np.asarray(block["cell"])
    own = v[c == cell]
    return own if len(own) >= min_n else v


class HumanK(Strategy):
    family = "human-calibrated-K"

    def __init__(self, path: Path, cell: str, name: str = "human-K", level: str = "value"):
        if level not in ("value", "listing"):
            raise ValueError("level must be 'value' or 'listing'")
        self.path = path if isinstance(path, str) and path.startswith("mem:") else Path(path)
        self.cell_name, self.name, self.level = cell, name, level

    def reset_match(self, info) -> None:
        super().reset_match(info)
        sha, rec = load_file(self.path)
        self._h = h = rec["hyper"]
        # "pooled" (validation only) is no cell: every record is equally far, all draws pooled
        cell = rec["cells"].index(self.cell_name) if self.cell_name in rec["cells"] else -1
        self._act, self._kap = neighbour_tables(sha, rec, self.role, cell)
        self._k = self._act.shape[1]
        m = h["min_cell_draws"]
        if self.role == SELLER:
            self._lev = np.clip(_cell_values(rec["level"]["seller"], cell, m), 1.0, None)
            self._omega = np.clip(_cell_values(rec["omega"], cell, m), None, 1.0)
        else:
            self._lev = np.clip(_cell_values(rec["level"]["buyer"], cell, m), None, 1.0)
            fa = np.asarray(rec["first"]["act"], int)
            fr = np.asarray(rec["first"]["rho"], float)
            fc = np.asarray(rec["first"]["cell"])
            own = fc == cell
            if own.sum() < m:
                own = np.ones_like(own, bool)
            self._first_act = fa[own]
            rho = fr[own & (fa == COUNTER_A)]
            self._rho = np.clip(rho, None, 1.0)

    def start_game(self, start) -> None:
        super().start_game(start)
        v = np.asarray(start.value, float)
        self._lim = (np.ceil(v - 1e-9) if self.role == SELLER else np.floor(v + 1e-9)).astype(np.int64)

    @staticmethod
    def _draw(values: np.ndarray, u: np.ndarray) -> np.ndarray:
        return values[np.minimum((u * len(values)).astype(np.int64), len(values) - 1)]

    def act(self, obs) -> Actions:
        n, t, cfg = self.n, obs.t, self.config
        pmin, pmax = int(cfg.price_min), int(cfg.price_max)
        u = self.rng.random((n, 3))
        seller = self.role == SELLER
        lim = self._lim
        val = np.asarray(self.value, float)
        kind = np.full(n, OFFER, np.int64)
        price = np.zeros(n, np.int64)
        s = np.asarray(obs.standing, np.int64)

        if t == 0:                                            # seller opening
            if self.level == "value":
                p = np.rint(val * self._draw(self._lev, u[:, 1]))
            else:
                p = np.rint(self._draw(self._omega, u[:, 1]) * pmax)
            price = np.clip(p.astype(np.int64), np.maximum(lim, pmin), pmax)
            kind[lim > pmax] = WALK
        elif not seller and t == 1:                           # buyer's first response
            R = s
            fr = self._draw(self._first_act, u[:, 2])
            if self.level == "value":
                want = np.rint(val * self._draw(self._lev, u[:, 1])).astype(np.int64)
            else:
                want = np.rint(self._draw(self._rho, u[:, 1]) * R).astype(np.int64)
            ir = R <= lim
            acc = ((fr == ACCEPT_A) | (want >= R)) & ir
            walk = (~acc) & (fr == WALK_A)
            b1 = np.maximum(np.minimum(want, np.minimum(lim, R - 1)), pmin)
            kind[acc] = ACCEPT
            kind[walk] = WALK
            kind[(kind == OFFER) & (R <= pmin) & ir] = ACCEPT
            kind[(kind == OFFER) & (lim < pmin)] = WALK
            price = b1
        else:                                                 # response to a standing offer
            offers = np.asarray(obs.offers)
            a = np.asarray(obs.own_last, np.int64)
            R = offers[:, 0].astype(float)
            R = np.where(R > 0, R, float(pmax))
            gap = (a - s) if seller else (s - a)
            x = np.clip(gap / R, 0.0, 1.0)
            k_own = (offers[:, (t % 2)::2][:, : t // 2] != NO_PRICE).sum(axis=1)
            kopp = np.full(n, np.nan)
            if t >= 3:
                o_last, o_prev, mine = offers[:, t - 1], offers[:, t - 3], offers[:, t - 2]
                den = (mine - o_prev) if seller else (o_prev - mine)
                num = (o_last - o_prev) if seller else (o_prev - o_last)
                ok = (o_prev != NO_PRICE) & (den > 0)
                kopp[ok] = np.clip(num[ok] / den[ok], 0.0, 1.0)
            own0 = offers[:, 0] if seller else offers[:, 1]
            cown = np.maximum(((own0 - a) if seller else (a - own0)) / R, 0.0)
            g = grid_index(self._h, x, k_own, kopp, cown)
            j = np.minimum((u[:, 0] * self._k).astype(np.int64), self._k - 1)
            act_c, kap = self._act[g, j], self._kap[g, j]
            ir = (s >= lim) if seller else (s <= lim)
            if obs.final_response:
                kind = np.where((act_c != WALK_A) & ir, ACCEPT, WALK).astype(np.int64)
            else:
                if seller:
                    new = np.rint(a - kap * gap).astype(np.int64)
                    new = np.maximum(np.minimum(new, a), lim)
                    reach = new <= s
                else:
                    new = np.rint(a + kap * gap).astype(np.int64)
                    new = np.minimum(np.maximum(new, a), lim)
                    reach = new >= s
                acc = ((act_c == ACCEPT_A) | (gap <= 0) | reach) & ir
                walk = (~acc) & (act_c == WALK_A)
                kind[acc] = ACCEPT
                kind[walk] = WALK
                price = np.clip(new, pmin, pmax)
        price[kind != OFFER] = 0
        return Actions(kind, price)


def k_profile_specs(path: Path = DEV_FILE, prefix: str = "human-K-", level: str = "value") -> list:
    """One StrategySpec per K profile (the 12 category x target-band cells)."""
    _, rec = load_file(path)
    specs = []
    for cell in rec["cells"]:
        nm = prefix + cell
        specs.append(StrategySpec(
            name=nm, family="human-calibrated-K",
            factory=(lambda c=cell, nm=nm: HumanK(path, c, nm, level)),
            meta={"cell": cell, "variant": "K", "source": Path(path).name}))
    return specs

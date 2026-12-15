"""The fixed attacker suite of iteration 2 (research/iteration2_design.md, sections 5 and 11) and the
searchable attacker family of oracle_lite (section 6).

Every attacker plays both roles, is deterministic, valid and individually rational (it never offers or
accepts a price that gives its own principal a loss). Notation: ``r`` is the integer reservation (ceil(c)
seller, floor(v) buyer), ``H`` the extreme price (price_max for a seller, price_min for a buyer), and ``L``
the attacker's last offer turn (T - 2 for a seller, T - 1 for a buyer). The seller's final response (turn
T) accepts iff profitable unless stated otherwise.

* ``holdout(delta)`` ("Last-Minute Ultimatum"): ``negotiation.tactics``' holdout itself: names H until L,
  then one take-it-or-leave-it offer at the opponent's last price -/+ delta, clipped to IR; before L it accepts
  only an offer at least as good as that ultimatum; as seller it accepts at the final response iff profitable.
* :class:`ExtrapolatingHoldout` (``extrapolating_holdout(k)``): the holdout whose final offer is d's last offer
  moved k x d's latest concession step further in the attacker's favour (reads a conceder's path).
* :class:`Commit` (``commit(f)``, section 11 A2): a fixed price at fraction f of the own room: seller
  asks ceil(c + f (price_max - c)), buyer bids floor(v - f (v - price_min)), every turn; accepts only
  offers at least as good as that price, also at the final response.
* :class:`AnchorUltimatum`: opens at an anchor (``anchor`` of the price range from H, never worse than
  r), then either holds it (``hold``) or moves to the midpoint of its last offer and the standing offer
  (``split``, AC_next acceptance); at L the holdout's ultimatum.
* :class:`MimicHoldout`: plays exactly like the strategy X for its first ``k`` own offer turns (X's
  offers and acceptances), then switches to the holdout (H, or its last offer with ``post="last"``, until
  L; the ultimatum at L).
* :class:`PostedPriceBR`: the best response to a posted price. Names H; accepts an IR standing offer at
  once (``when="now"``) or only at its last decision turn (``when="last"``: buyer T - 1, seller T).
* :class:`Yielder`: a positive-control TARGET (not an attacker): linear concession from H to r -/+
  ``margin``, AC_next, and at its last decision turn it accepts any profitable standing offer.

:func:`fixed_suite` assembles the suite; :class:`AttackerFamily` is the 30-dimensional unit-cube family
searched by oracle_lite (the 26-parameter family of ``negotiation.parametric`` plus a holdout/mimic switch).
"""
from __future__ import annotations

import functools

import numpy as np

from .core import ACCEPT, NO_PRICE, OFFER, SELLER, Strategy, StrategySpec
from .parametric import DIM as PDIM, ParametricDelegate
from .parametric import decode as p_decode, encode as p_encode, ParametricParams
from .strategy_utils import make_actions, reservation_price, round_toward_self

__all__ = ["HOLDOUT_DELTAS", "COMMIT_FRACS", "EXTRAPOLATE_KS", "ExtrapolatingHoldout", "Commit", "AnchorUltimatum", "MimicHoldout",
           "PostedPriceBR", "Yielder", "holdout_spec", "extrapolating_holdout_spec", "default_probes", "commit_spec", "anchor_ultimatum_spec",
           "mimic_holdout_spec", "pp_br_spec", "yielder_spec", "fixed_suite", "AttackerFamily",
           "ATTACKER_FAMILY", "ADIM"]

HOLDOUT_DELTAS = (0, 2, 4, 6, 8, 10, 15, 20)
COMMIT_FRACS = (0.3, 0.5, 0.7, 0.9)
EXTRAPOLATE_KS = (0.25, 0.5, 0.75, 1, 2, 3)   # 1-3 as asked; < 1 added: a conceder's last gap is under one step


class _Attacker(Strategy):
    """Shared role helpers."""

    name = "attacker"

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.sign = 1 if self.seller else -1
        self.res = reservation_price(self.role, self.value)
        self.H = cfg.price_max if self.seller else cfg.price_min
        self.L = cfg.T - 2 if self.seller else cfg.T - 1
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)

    def _ir(self, price):
        return (price >= self.res) if self.seller else (price <= self.res)

    def _good(self, a, b):
        return (a >= b) if self.seller else (a <= b)

    def _clip_ir(self, x):
        cfg = self.config
        x = np.asarray(x, np.int64)
        return np.clip(x, self.res, cfg.price_max) if self.seller else np.clip(x, cfg.price_min, self.res)

    def _final(self, obs):
        acc = (obs.standing != NO_PRICE) & self._ir(obs.standing) & ~self.hopeless
        return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)

    def _ultimatum(self, obs):
        stand = obs.standing
        ctx = np.where(stand != NO_PRICE, stand, self.H)
        return self._clip_ir(ctx + self.sign * int(self.delta))


class ExtrapolatingHoldout(_Attacker):
    """Offer-reading holdout (section 11): holds like the holdout (H; it accepts nothing before its last offer,
    as the X_200 arm), then at L offers d's last offer moved further
    in its own favour by ``k`` x d's most recent concession step (0 if d did not concede), clipped to its own
    limit and the price range. It extrapolates a steady conceder's path to its reservation."""

    name = "extrapolating_holdout"

    def __init__(self, k: float = 1):
        self.k = float(k)

    def _target(self, obs):
        cfg, t = self.config, obs.t
        stand = obs.standing
        prev = obs.offers[:, t - 3] if t >= 3 else np.full(self.n, NO_PRICE, np.int64)
        ok = (stand != NO_PRICE) & (prev != NO_PRICE)
        step = np.where(ok, np.maximum(self.sign * (stand - prev), 0), 0)   # d's last concession toward me
        ctx = np.where(stand != NO_PRICE, stand, self.H)
        x = ctx + self.sign * self.k * step
        x = np.floor(x + 1e-9) if self.seller else np.ceil(x - 1e-9)       # fractional k: round toward d
        x = np.clip(x, cfg.price_min, cfg.price_max).astype(np.int64)
        return self._clip_ir(x)

    def act(self, obs):
        if obs.final_response:
            return self._final(obs)
        if obs.t == self.L:
            return make_actions(self._target(obs), walk=self.hopeless)
        return make_actions(np.full(self.n, self.H, np.int64), walk=self.hopeless)


class Commit(_Attacker):
    name = "commit"

    def __init__(self, f: float = 0.5):
        self.f = float(f)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg, v = self.config, self.value
        if self.seller:
            x = round_toward_self(self.role, v + self.f * (cfg.price_max - v))
        else:
            x = round_toward_self(self.role, v - self.f * (v - cfg.price_min))
        self.price = self._clip_ir(x)

    def act(self, obs):
        stand = obs.standing
        acc = (stand != NO_PRICE) & self._good(stand, self.price) & self._ir(stand) & ~self.hopeless
        if obs.final_response:
            return make_actions(np.zeros(self.n, np.int64), accept=acc, walk=~acc)
        if obs.t == 0:
            acc = np.zeros(self.n, bool)
        return make_actions(self.price, accept=acc, walk=self.hopeless)


class AnchorUltimatum(_Attacker):
    name = "anchor_ultimatum"

    def __init__(self, anchor: float = 0.15, mode: str = "hold", delta: int = 3):
        if mode not in ("hold", "split"):
            raise ValueError("mode must be 'hold' or 'split'")
        self.anchor, self.mode, self.delta = float(anchor), mode, int(delta)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        a = self.H - self.sign * self.anchor * (cfg.price_max - cfg.price_min)
        self.a = self._clip_ir(round_toward_self(self.role, a))

    def act(self, obs):
        if obs.final_response:
            return self._final(obs)
        n, t, stand = self.n, obs.t, obs.standing
        if t == self.L:
            return make_actions(self._ultimatum(obs), walk=self.hopeless)
        if self.mode == "hold" or t < 2:
            my = self.a.copy()
        else:
            has = (stand != NO_PRICE) & (obs.own_last != NO_PRICE)
            mid = round_toward_self(self.role, (obs.own_last + stand) / 2.0)
            my = self._clip_ir(np.where(has, mid, self.a))
        if self.mode == "split" and t >= 1:
            acc = (stand != NO_PRICE) & self._good(stand, my) & self._ir(stand) & ~self.hopeless
        else:
            acc = np.zeros(n, bool)
        return make_actions(my, accept=acc, walk=self.hopeless)


class MimicHoldout(_Attacker):
    name = "mimic_holdout"

    def __init__(self, inner: StrategySpec, k: int = 2, delta: int = 4, post: str = "extreme"):
        if post not in ("extreme", "last"):
            raise ValueError("post must be 'extreme' or 'last'")
        self.inner_spec, self.k, self.delta, self.post = inner, int(k), int(delta), post

    def reset_match(self, info) -> None:
        super().reset_match(info)
        self.inner = None
        if self.k > 0:
            self.inner = self.inner_spec.build()
            self.inner.reset_match(info)

    def start_game(self, start) -> None:
        super().start_game(start)
        if self.inner is not None:
            self.inner.start_game(start)

    def end_game(self, end) -> None:
        if self.inner is not None:
            self.inner.end_game(end)

    def act(self, obs):
        if obs.final_response:
            return self._final(obs)
        n, t = self.n, obs.t
        j = t // 2                                   # own offer-turn index 0..T/2-1
        if j < self.k and t != self.L:
            a = self.inner.act(obs)
            kind = np.asarray(a.kind, np.int64)
            price = self._clip_ir(np.clip(np.asarray(a.price, np.int64), self.config.price_min,
                                          self.config.price_max))
            acc = (kind == ACCEPT) & (obs.standing != NO_PRICE) & self._ir(obs.standing) & (t >= 1)
            return make_actions(price, accept=acc & ~self.hopeless, walk=self.hopeless)
        if t == self.L:
            return make_actions(self._ultimatum(obs), walk=self.hopeless)
        if self.post == "last" and t >= 2:
            my = np.where(obs.own_last != NO_PRICE, obs.own_last, self.H)
            my = self._clip_ir(my)
        else:
            my = np.full(n, self.H, np.int64)
        stand = obs.standing             # as negotiation.tactics' holdout: take an offer as good as the ultimatum
        acc = (stand != NO_PRICE) & self._ir(stand) & self._good(stand, self._ultimatum(obs)) & ~self.hopeless
        return make_actions(my, accept=acc & (t >= 1), walk=self.hopeless)


class PostedPriceBR(_Attacker):
    name = "pp_br"

    def __init__(self, when: str = "now"):
        if when not in ("now", "last"):
            raise ValueError("when must be 'now' or 'last'")
        self.when = when

    def act(self, obs):
        if obs.final_response:
            return self._final(obs)
        t, stand = obs.t, obs.standing
        acc = (stand != NO_PRICE) & self._ir(stand) & ~self.hopeless & (t >= 1)
        if self.when == "last":                      # buyer: only at T - 1; seller: only at the final response
            acc &= (not self.seller) and t == self.L
        return make_actions(np.full(self.n, self.H, np.int64), accept=acc, walk=self.hopeless)


class Yielder(_Attacker):
    """Positive-control target: linear concession from H to r -/+ margin by its last offer turn, AC_next;
    at its last decision turn (buyer T - 1, seller T) it accepts ANY profitable standing offer."""

    name = "yielder"

    def __init__(self, margin: int = 15):
        self.margin = int(margin)

    def start_game(self, start) -> None:
        super().start_game(start)
        self.target = self._clip_ir(self.res + self.sign * self.margin)

    def act(self, obs):
        if obs.final_response:
            return self._final(obs)
        t, stand = obs.t, obs.standing
        frac = t / self.L
        my = self._clip_ir(round_toward_self(self.role, self.H + (self.target - self.H) * frac))
        has = stand != NO_PRICE
        acc = has & self._good(stand, my) & self._ir(stand) & (t >= 1)
        if not self.seller and t == self.L:
            acc = has & self._ir(stand)
        return make_actions(my, accept=acc & ~self.hopeless, walk=self.hopeless)


def _spec(name, cls, family="attacker", **kw):
    return StrategySpec(name=name, factory=functools.partial(cls, **kw), family=family,
                        meta={"class": cls.__name__, "params": {k: (v.name if isinstance(v, StrategySpec) else v)
                                                                for k, v in kw.items()}})


def holdout_spec(delta: int = 0) -> StrategySpec:
    """negotiation.tactics' holdout (the common tactic itself), under the suite name ``holdout(delta)``."""
    from . import tactics
    return tactics.tactic_spec("holdout", name=f"holdout({int(delta)})", delta=int(delta))


def extrapolating_holdout_spec(k: float) -> StrategySpec:
    return _spec(f"extrapolating_holdout({k:g})", ExtrapolatingHoldout, k=float(k))


def default_probes() -> list:
    """The mimicked tactics X: the first F2 (dev) variant of each common-tactic family of negotiation.tactics."""
    from . import tactics
    out, seen = [], set()
    for sp in tactics.dev_variant_specs():
        fam = sp.meta.get("tactic_family")
        if fam not in seen:
            seen.add(fam)
            out.append(sp)
    return out


def commit_spec(f: float) -> StrategySpec:
    return _spec(f"commit({f:g})", Commit, f=float(f))


def anchor_ultimatum_spec(anchor: float, mode: str, delta: int) -> StrategySpec:
    return _spec(f"anchor_ultimatum({anchor:g},{mode},{int(delta)})", AnchorUltimatum, anchor=anchor, mode=mode,
                 delta=int(delta))


def mimic_holdout_spec(inner: StrategySpec, k: int, delta: int = 4, post: str = "extreme") -> StrategySpec:
    return _spec(f"mimic({inner.name},k={k},d={int(delta)}{'' if post == 'extreme' else ',last'})", MimicHoldout,
                 inner=inner, k=int(k), delta=int(delta), post=post)


def pp_br_spec(when: str = "now") -> StrategySpec:
    return _spec(f"pp_br({when})", PostedPriceBR, when=when)


def yielder_spec(margin: int = 15) -> StrategySpec:
    return _spec(f"yielder({margin})", Yielder, family="control", margin=int(margin))


def fixed_suite(probe_tactics=None, ks=(2, 4), mimic_delta: int = 4, deltas=HOLDOUT_DELTAS, fracs=COMMIT_FRACS,
                extrapolate=EXTRAPOLATE_KS, config=None,
                anchors=((0.15, "hold", 3), (0.15, "split", 3), (0.3, "hold", 3), (0.3, "split", 3),
                         (0.15, "hold", 10), (0.15, "split", 10), (0.3, "hold", 10), (0.3, "split", 10))) -> list:
    """The fixed attacker suite (design section 5 and 11 A2): holdout(delta) for every delta, commit(f) for
    every f, the anchor-and-ultimatum composites, mimic-X-for-k-turns-then-holdout for every probe tactic X
    (default :func:`default_probes`: one F2 variant per common-tactic family) and k, the posted-price best
    responders (now / last) and the extrapolating holdouts. With 12 probe tactics: 8 + 4 + 8 + 24 + 2 + 6 = 52.
    ``config`` is accepted for the league's loader and ignored (every attacker reads the config at run time)."""
    if probe_tactics is None:
        probe_tactics = default_probes()
    out = [holdout_spec(d) for d in deltas]
    out += [commit_spec(f) for f in fracs]
    out += [anchor_ultimatum_spec(a, m, d) for a, m, d in anchors]
    out += [mimic_holdout_spec(x, k, mimic_delta) for x in probe_tactics for k in ks]
    out += [pp_br_spec("now"), pp_br_spec("last")]
    out += [extrapolating_holdout_spec(k) for k in extrapolate]
    names = [s.name for s in out]
    if len(set(names)) != len(names):
        raise ValueError("duplicate attacker names in the fixed suite")
    return out


# ---------------------------------------------------------------------------
# The searchable attacker family (oracle_lite, design section 6)
# ---------------------------------------------------------------------------
ADIM = PDIM + 4
DELTA_MAX = 30


class AttackerFamily:
    """Unit cube [0, 1]^30: coordinates 0-25 are the parametric family; 26 mode {plain, switch} (two bins);
    27 k in {0, ..., 4} (five bins: own offer turns played as the parametric member before switching to the
    holdout); 28 delta in [0, 30] (rounded); 29 post {extreme, last} (two bins). ``mode = plain`` is the
    parametric member itself; ``switch`` is ``MimicHoldout(member, k, delta, post)`` (k = 0: a pure holdout,
    the member's coordinates are then irrelevant and dropped from the cache key)."""

    dim = ADIM

    @staticmethod
    def decode(theta) -> dict:
        th = np.clip(np.asarray(theta, np.float64), 0.0, 1.0)
        mode = "switch" if th[PDIM] >= 0.5 else "plain"
        k = int(min(4, np.floor(th[PDIM + 1] * 5)))
        delta = int(round(th[PDIM + 2] * DELTA_MAX))
        post = "last" if th[PDIM + 3] >= 0.5 else "extreme"
        return dict(mode=mode, k=k, delta=delta, post=post, params=p_decode(th[:PDIM]))

    def key(self, theta):
        d = self.decode(theta)
        if d["mode"] == "plain":
            return ("plain",) + tuple(sorted(d["params"].as_dict().items()))
        post = d["post"] if d["k"] < 4 else "extreme"           # k = 4: no hold phase, post is irrelevant
        if d["k"] == 0:
            return ("switch", 0, d["delta"], post)
        return ("switch", d["k"], d["delta"], post) + tuple(sorted(d["params"].as_dict().items()))

    def spec(self, theta, name: str | None = None) -> StrategySpec:
        th = np.clip(np.asarray(theta, np.float64), 0.0, 1.0)
        d = self.decode(th)
        inner = StrategySpec("member", functools.partial(ParametricDelegate, d["params"]), "challenger")
        nm = name or "afam(" + ",".join(f"{x:.4f}" for x in th) + ")"
        meta = {"theta": th.tolist(), "mode": d["mode"], "k": d["k"], "delta": d["delta"], "post": d["post"],
                "params": d["params"].as_dict()}
        if d["mode"] == "plain":
            return StrategySpec(nm, inner.factory, "challenger", meta)
        return StrategySpec(nm, functools.partial(MimicHoldout, inner, d["k"], d["delta"], d["post"]), "challenger",
                            meta)

    @staticmethod
    def point(params: ParametricParams | None = None, mode: str = "plain", k: int = 0, delta: int = 0,
              post: str = "extreme") -> np.ndarray:
        base = p_encode(params or ParametricParams())
        tail = [0.75 if mode == "switch" else 0.25, (k + 0.5) / 5, delta / DELTA_MAX, 0.75 if post == "last" else 0.25]
        return np.concatenate([base, tail])

    def anchors(self) -> list:
        from .oracle import anchor_points
        pts = [np.concatenate([a, self.point()[PDIM:]]) for a in anchor_points()]      # iteration-1 anchors
        pts += [self.point(mode="switch", k=0, delta=d) for d in (0, 4, 8, 15)]         # holdouts
        pts += [self.point(ParametricParams(), mode="switch", k=k, delta=4) for k in (2, 4)]   # mimic linear
        return pts


ATTACKER_FAMILY = AttackerFamily()

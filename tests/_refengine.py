"""TEST DOUBLE: a small reference implementation of the negotiation rules in core.py.

Used by the firewall and harness tests until ``negotiation.engine`` lands. It
follows the API promised for ``engine.play_matches`` (same signature, same
result fields, ``-1`` in the action logs where a side did not move, strategy
rngs from ``SeedSequence([seed, 1])`` / ``SeedSequence([seed, 2])``, values
and breakdown draws depending only on the seed). How the real engine draws
values from the seed may differ; the integration tests compare behaviour only
where it is pinned down (q = 0 and explicit values).

Rule choices this double makes (to be confirmed against engine.py): an invalid
action or an individually irrational one ends the game as END_INVALID and is
counted; a WALK at the final response is END_DEADLINE; claims are ignored when
claims are disabled.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from negotiation import core
from negotiation.core import (ACCEPT, BUYER, NO_PRICE, OFFER, SELLER, WALK, GameEnd, GameStart,
                              MatchInfo, TurnObs)


@dataclass
class RefMatchResult:
    values: np.ndarray
    costs: np.ndarray
    deal: np.ndarray
    price: np.ndarray
    seller_payoff: np.ndarray
    buyer_payoff: np.ndarray
    end_turn: np.ndarray
    end_reason: np.ndarray
    invalid_seller: int = 0
    invalid_buyer: int = 0
    ir_violations_seller: int = 0
    ir_violations_buyer: int = 0
    offers: np.ndarray = None
    claims: np.ndarray = None
    claim_values: np.ndarray = None
    seller_kind: np.ndarray = None
    seller_price: np.ndarray = None
    seller_claim: np.ndarray = None
    seller_claim_value: np.ndarray = None
    buyer_kind: np.ndarray = None
    buyer_price: np.ndarray = None
    buyer_claim: np.ndarray = None
    buyer_claim_value: np.ndarray = None


def _instance(s):
    return s.build() if isinstance(s, core.StrategySpec) else s


def play_matches(seller, buyer, config: core.EnvConfig, n: int, seed: int, record: bool = False,
                 seller_values=None, buyer_values=None) -> RefMatchResult:
    cfg, T, K = config, config.T, config.K
    seller, buyer = _instance(seller), _instance(buyer)
    base = np.random.default_rng(np.random.SeedSequence([seed, 0]))
    c_draw = base.choice(cfg.cost_grid, size=(n, K))
    v_draw = base.choice(cfg.value_grid, size=(n, K))
    u_break = base.random((n, K, T + 1))
    costs = c_draw if seller_values is None else np.array(seller_values, dtype=float).reshape(n, K)
    values = v_draw if buyer_values is None else np.array(buyer_values, dtype=float).reshape(n, K)
    seller.reset_match(MatchInfo(SELLER, n, cfg, np.random.default_rng(np.random.SeedSequence([seed, 1]))))
    buyer.reset_match(MatchInfo(BUYER, n, cfg, np.random.default_rng(np.random.SeedSequence([seed, 2]))))
    deal = np.zeros((n, K), bool)
    price = np.full((n, K), NO_PRICE, np.int64)
    end_turn = np.zeros((n, K), np.int64)
    end_reason = np.zeros((n, K), np.int64)
    inv = {SELLER: 0, BUYER: 0}
    irv = {SELLER: 0, BUYER: 0}
    shape3 = (n, K, T + 1)
    logs = {r: {f: np.full(shape3, -1, np.int64) for f in ("kind", "price", "claim", "claim_value")}
            for r in (SELLER, BUYER)}
    all_offers = np.full((n, K, T), NO_PRICE, np.int64)
    all_claims = np.zeros((n, K, T), np.int8)
    all_cv = np.zeros((n, K, T), np.int64)
    for k in range(K):
        seller.start_game(GameStart(k, costs[:, k].copy()))
        buyer.start_game(GameStart(k, values[:, k].copy()))
        offers = np.full((n, T), NO_PRICE, np.int64)
        claims = np.zeros((n, T), np.int8)
        cvals = np.zeros((n, T), np.int64)
        active = np.ones(n, bool)
        last = {SELLER: np.full(n, NO_PRICE, np.int64), BUYER: np.full(n, NO_PRICE, np.int64)}
        for t in range(T + 1):
            if not active.any():
                break
            role = cfg.mover(t)
            other = BUYER if role == SELLER else SELLER
            strat = seller if role == SELLER else buyer
            own_val = costs[:, k] if role == SELLER else values[:, k]
            obs = TurnObs(t=t, game_index=k, final_response=(t == T), active=active.copy(),
                          standing=last[other].copy(), own_last=last[role].copy(), offers=offers.copy(),
                          claims=claims.copy(), claim_values=cvals.copy())
            a = strat.act(obs)
            kind = np.asarray(a.kind, np.int64)
            pr = np.asarray(a.price, np.int64)
            cl = np.asarray(a.claim, np.int64)
            cv = np.asarray(a.claim_value, np.int64)
            if not cfg.claims_enabled:
                cl = np.zeros(n, np.int64)
                cv = np.zeros(n, np.int64)
            lg = logs[role]
            lg["kind"][active, k, t] = kind[active]
            lg["price"][active, k, t] = pr[active]
            lg["claim"][active, k, t] = cl[active]
            lg["claim_value"][active, k, t] = cv[active]
            standing = last[other]
            has = standing != NO_PRICE
            valid = np.isin(kind, (OFFER, ACCEPT, WALK))
            if t == 0:
                valid &= kind != ACCEPT
            if t == T:
                valid &= kind != OFFER
            valid &= ~((kind == ACCEPT) & ~has)
            valid &= ~((kind == OFFER) & ((pr < cfg.price_min) | (pr > cfg.price_max)))
            valid &= ~((kind == OFFER) & ((cl < 0) | (cl >= core.N_CLAIMS)))
            gain = (lambda p: p - own_val) if role == SELLER else (lambda p: own_val - p)
            ir_bad = ((kind == OFFER) & (gain(pr) < 0)) | ((kind == ACCEPT) & has & (gain(standing) < 0))
            bad = active & (~valid | ir_bad)
            inv[role] += int((active & ~valid).sum())
            irv[role] += int((active & valid & ir_bad).sum())
            end_reason[bad, k] = core.END_INVALID
            end_turn[bad, k] = t
            act = active & ~bad
            acc = act & (kind == ACCEPT)
            deal[acc, k] = True
            price[acc, k] = standing[acc]
            end_reason[acc, k] = core.END_ACCEPT_SELLER if role == SELLER else core.END_ACCEPT_BUYER
            wlk = act & (kind == WALK)
            end_reason[wlk, k] = (core.END_DEADLINE if t == T else
                                  core.END_WALK_SELLER if role == SELLER else core.END_WALK_BUYER)
            off = act & (kind == OFFER)
            brk = off & (t >= 1) & (u_break[:, k, t] < cfg.q)
            end_reason[brk, k] = core.END_BREAKDOWN
            deliver = off & ~brk                     # empty at t == T (offers are invalid there)
            if t < T:
                offers[deliver, t] = pr[deliver]
                claims[deliver, t] = cl[deliver]
                cvals[deliver, t] = cv[deliver]
            last[role] = np.where(deliver, pr, last[role])
            ended = bad | acc | wlk | brk
            end_turn[ended & ~bad, k] = t
            active &= ~ended
        all_offers[:, k], all_claims[:, k], all_cv[:, k] = offers, claims, cvals
        ge = GameEnd(k, deal[:, k].copy(), price[:, k].copy(), end_turn[:, k].copy(),
                     end_reason[:, k].copy(), offers.copy(), claims.copy(), cvals.copy())
        seller.end_game(ge)
        buyer.end_game(GameEnd(**{f: (v.copy() if isinstance(v, np.ndarray) else v)
                                  for f, v in ge.__dict__.items()}))
    sp = np.where(deal, price - costs, 0.0)
    bp = np.where(deal, values - price, 0.0)
    res = RefMatchResult(values=values, costs=costs, deal=deal, price=price, seller_payoff=sp,
                         buyer_payoff=bp, end_turn=end_turn, end_reason=end_reason,
                         invalid_seller=inv[SELLER], invalid_buyer=inv[BUYER],
                         ir_violations_seller=irv[SELLER], ir_violations_buyer=irv[BUYER])
    if record:
        res.offers, res.claims, res.claim_values = all_offers, all_claims, all_cv
        for r in (SELLER, BUYER):
            for f, arr in logs[r].items():
                setattr(res, f"{r}_{f}", arr)
    return res

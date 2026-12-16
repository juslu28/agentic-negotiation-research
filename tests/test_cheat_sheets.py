"""Every tier-1 and tier-2 cheat sheet on HaggleLab, played as written, against the real strategy's code.

Each sheet in ``app/data/strategy_names_v2.json`` is encoded below as a small function that follows the sheet's lines
literally (the line it implements is quoted next to the code). The real strategy plays 1,000 games per role against
each of two random opponents (one that sometimes accepts or walks, one that never does, so all five rounds and the
final answer are reached); at every one of its decisions the sheet is asked what it would do in the same state (own
value, round, offers so far). The sheet must agree on the action and, for offers, the exact price, in every decision
(``APPROXIMATE`` would list a sheet that is deliberately approximate, with the agreement rate stated on the site; there
is none).

``SHEET_TEXT_SHA`` pins the text of every encoded sheet: if a sheet's wording changes, this test fails until the
encoding below is checked against the new text and the fingerprint is updated.

Adapted from the fact-check harness ``research/audits/iter2_factcheck_cheatsim.py``.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import math
from pathlib import Path

import numpy as np
import pytest

from negotiation.core import ACCEPT, BUYER, NO_PRICE, OFFER, SELLER, WALK, Strategy
from negotiation.e2 import E2
from negotiation.engine import play_matches
from negotiation.firewall import load_strategy
from negotiation.strategy_utils import make_actions

ROOT = Path(__file__).resolve().parents[1]
NAMES = ROOT / "app" / "data" / "strategy_names_v2.json"
RANKING_SET = ROOT / "iter2" / "freeze" / "ranking_set.json"
N_GAMES = 1000          # per role and per opponent
APPROXIMATE: dict = {}  # id -> the agreement rate the site states for a deliberately approximate sheet


# ---------------------------------------------------------------- harness
def _spec(member: str):
    rs = {m["name"]: m for m in json.loads(RANKING_SET.read_text())["members"]}
    e = rs[member]["entry"]
    if e["kind"] == "file":
        return load_strategy(str(ROOT / e["path"]), e["class"], e.get("params") or {})
    f = importlib.import_module(e["module"])
    for p in e["qualname"].split("."):
        f = getattr(f, p)
    return f(**e["kwargs"])


class RandomOpp(Strategy):
    """Uniform individually rational prices; accepts with probability p_acc, walks with probability p_walk."""
    name = "random"

    def __init__(self, p_acc=0.12, p_walk=0.01):
        self.p_acc, self.p_walk = p_acc, p_walk

    def act(self, obs):
        n, v = self.n, np.asarray(self.value)
        seller = self.role == SELLER
        lo = np.ceil(v).astype(int) if seller else np.zeros(n, int)
        hi = np.full(n, 100) if seller else np.floor(v).astype(int)
        price = self.rng.integers(lo, hi + 1)
        has = obs.standing != NO_PRICE
        ir = (obs.standing >= np.ceil(v)) if seller else (obs.standing <= np.floor(v))
        u = self.rng.random(n)
        acc = has & ir & (u < self.p_acc)
        if obs.final_response:
            acc = has & ir & (u < 0.5)
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        walk = u > 1 - self.p_walk
        return make_actions(price, accept=acc, walk=walk & ~acc)


class Checker(Strategy):
    """Plays the real strategy and asks the sheet at every active decision."""

    def __init__(self, real, sheet, log):
        self.real, self.sheet, self.log = real, sheet, log

    def reset_match(self, info):
        super().reset_match(info)
        self.real.reset_match(info)

    def start_game(self, start):
        super().start_game(start)
        self.real.start_game(start)

    def act(self, obs):
        a = self.real.act(obs)
        for i in np.flatnonzero(obs.active):
            k, p = self.sheet(self.role, float(self.value[i]), obs.t, bool(obs.final_response),
                              int(obs.standing[i]), [int(x) for x in obs.offers[i, :obs.t]])
            same = (k == a.kind[i]) and (k != OFFER or p == a.price[i])
            self.log["dec"] += 1
            self.log["agree"] += bool(same)
            if not same and len(self.log["ex"]) < 5:
                self.log["ex"].append(dict(role=self.role, v=float(self.value[i]), t=obs.t, standing=int(obs.standing[i]),
                                           real=(int(a.kind[i]), int(a.price[i])), sheet=(k, p)))
        return a

    def end_game(self, end):
        self.real.end_game(end)


def agreement(member: str, sheet, n: int = N_GAMES, seed: int = 11) -> dict:
    out = {}
    for role in (SELLER, BUYER):
        log = dict(dec=0, agree=0, ex=[])
        for j, opp in enumerate([RandomOpp(0.12, 0.01), RandomOpp(0.0, 0.0)]):
            chk = Checker(_spec(member).build(), sheet, log)
            if role == SELLER:
                play_matches(chk, opp, E2, n=n, seed=seed + j)
            else:
                play_matches(opp, chk, E2, n=n, seed=seed + 100 + j)
        out[role] = dict(decisions=log["dec"], rate=log["agree"] / max(log["dec"], 1), examples=log["ex"])
    return out


# ---------------------------------------------------------------- the sheets, as written
def up(x):
    """Round up (a whole price in the seller's favour)."""
    return int(math.ceil(x - 1e-9))


def dn(x):
    """Round down (a whole price in the buyer's favour)."""
    return int(math.floor(x + 1e-9))


O, A, W = OFFER, ACCEPT, WALK


def offer(p, accept):
    return (A, None) if accept else (O, p)


def final(yes):
    return (A, None) if yes else (W, None)


def _bids(hist):
    return [x for x in hist[1::2] if x != NO_PRICE]


def _asks(hist):
    return [x for x in hist[0::2] if x != NO_PRICE]


def open_floor_sheet(fs, ask0=None, lenient_final=False):
    """Open Floor (fs .37), its cheat-sheet version (fs .40), High Start (ask0 .85) and the lenient-final check."""
    def f(role, v, t, fin, st, hist):
        j, has = t // 2, st != NO_PRICE
        if role == SELLER:
            F = up(v + fs * (100 - v))                      # Floor F = cost + 37% of the room, rounded up
            if fin:                                         # Final answer: yes if it is at least F
                return final(st >= (up(v) if lenient_final else F))
            ask = min(F + 30, 100)                          # Every round, ask F + 30 (at most 100)
            if ask0 is not None and j < 3:                  # Rounds 1-3: the higher of that and cost + 85% of the room
                ask = max(ask, up(v + ask0 * (100 - v)))
            return offer(ask, has and st >= ask)            # If a bid is at least your ask, accept
        bid = dn(.25 * v) if j < 4 else dn(.6 * v)          # a quarter of your value; round 5: 60%
        return offer(bid, has and st <= bid)                # asks no more than the bid you are about to make
    return f


def gate_sheet(sa, ba, last_ask_floor):
    """Decoy Gate (island_one, a1) and its no-signal variant (a2). sa: seller thresholds for rounds 2.. (share of room);
    ba: buyer thresholds for rounds 1-4 (share of value)."""
    def f(role, v, t, fin, st, hist):
        j, has = t // 2, st != NO_PRICE
        if role == SELLER:
            R = 100 - v
            F = up(v + .35 * R)                             # Floor F = cost + 35% of the room, rounded up
            if fin:
                return final(st >= F)                       # Final answer: yes if it is at least F
            ask = 100                                       # Rounds 1-4: ask 100
            if j == 4 and last_ask_floor:
                ask = min(F + 30, 100)                      # Round 5: ask F + 30 (at most 100)
            if j == 4 and not last_ask_floor and _bids(hist) and max(_bids(hist)) < v - 1.65 * R:
                ask = F                                     # a2: round 5, every bid below cost - 1.65 x room: ask F
            if last_ask_floor and _bids(hist):
                ask = max(ask, max(_bids(hist)))            # Never ask less than the best bid so far
            thr = dict(zip([1, 2, 3, 4], sa)).get(j)
            if thr == "ask_or_90":                          # island_one, round 5: at least your ask or cost + 90% of
                ok = has and st >= min(ask, up(v + .9 * R))  # the room, whichever is lower
            else:                                           # accept a bid of at least cost + thr of the room
                ok = has and thr is not None and st >= up(v + thr * R)
            return offer(ask, ok)
        bid = [0, dn(.1 * v), dn(.15 * v), dn(.2 * v), dn(.6 * v)][j]   # 0; 10%, 15%, 20%; then 60%
        if _asks(hist):
            bid = min(bid, min(_asks(hist)))               # Never bid more than the lowest ask so far
        if j < 4:
            return offer(bid, has and st <= dn(ba[j] * v))  # Rounds 1-4: accept an ask of at most ba[j] of your value
        return offer(bid, has and st <= bid)               # Round 5: no higher than the bid you are about to make
    return f


def signal_floor(role, v, t, fin, st, hist):
    j, has = t // 2, st != NO_PRICE
    if role == SELLER:
        R = 100 - v
        F, H = up(v + .4 * R), up(v + .9 * R)               # Floor F; High (both rounded up)
        D = (H - F) // 4                                    # Step D = (High - F) / 4, rounded down
        if fin:
            return final(st >= F)
        if j < 3:
            return offer(H, has and st >= H)                # Rounds 1-3: ask High; accept a bid only if it reaches High
        if j == 3:
            return offer(F + 4 * D, has and st >= up(v + .5 * R))   # Round 4: F + 4D; accept >= cost + 50% of the room
        return offer(F + 3 * D, has and st >= F)            # Round 5: F + 3D; accept any bid of at least F
    C, L = dn(.6 * v), dn(.1 * v)
    D = (C - L) // 4
    if j < 3:
        return offer(C - 4 * D, has and st <= .5 * v)
    if j == 3:
        return offer(C - 3 * D, has and st <= .55 * v)
    return offer(C, has and st <= C)


def pocket_rule(role, v, t, fin, st, hist):
    j, has = t // 2, st != NO_PRICE
    if role == SELLER:
        Wp = up(v)                                          # Walk-away W = your cost, rounded up
        F = min(Wp + 1, 100)                                # Floor F = W + 1
        x = 100 - .03 * (100 - Wp)                          # Round 1: 100 - 3% of (100 - W)
        figs = [x]
        for _ in range(5):                                  # each later round: 18% of the remaining distance to F,
            x = x - .18 * (x - F)                           # from the exact previous figure
            figs.append(x)
        asks = [max(up(y), F) for y in figs]                # ask the figure rounded up (never below F)
        if fin:
            return final(st >= asks[5])                     # final: at least the ask you would make next
        return offer(asks[j], has and st >= asks[j])
    Wp = dn(v)
    F = max(Wp - 1, 0)
    x = .03 * Wp
    figs = [x]
    for _ in range(5):
        x = x + .18 * (F - x)
        figs.append(x)
    bids = [min(dn(y), F) for y in figs]
    return offer(bids[j], has and st <= bids[j])


def last_word(role, v, t, fin, st, hist):
    j, has = t // 2, st != NO_PRICE
    if role == SELLER:
        p = round((100 + v) / 2)                            # halfway between your cost and 100 (rounded)
        if fin:
            return final(st >= v + 20)                      # at least 20 points above your cost
        return offer(p, has and st >= p)
    b = round(v / 2)                                        # round 5: half your value (rounded)
    return offer(0 if j < 4 else b, has and st <= b)        # any time: accept at or below your round-5 bid


def posted_price(role, v, t, fin, st, hist):
    has = st != NO_PRICE
    if role == SELLER:
        p = round((100 + v) / 2)
        if fin:
            return final(st >= p)
        return offer(p, has and st >= p)
    b = round(v / 2)
    return offer(b, has and st <= b)


def shaded_slow(role, v, t, fin, st, hist):
    j, has = t // 2, st != NO_PRICE
    if role == SELLER:
        T = max(up((2 * v + 75) / 3), up(v))                # Target T = (2 x cost + 75) / 3, rounded up
        if fin:
            return final(st >= T)
        ask = [100, 100, 99 if T <= 42 else 100, up(100 - .132 * (100 - T)), up(100 - .555 * (100 - T))][j]
        return offer(ask, has and st >= ask)
    T = min(dn((2 * v + 25) / 3), dn(v))                    # Target T = (2 x value + 25) / 3, rounded down
    bid = [0, 0, dn(.053 * T), dn(.285 * T), T][j]
    return offer(bid, has and st <= bid)


def ultimatum20(role, v, t, fin, st, hist):
    j = t // 2
    if role == SELLER:
        if fin:
            return final(st >= up(v))                       # yes if at or above your cost (rounded up)
        if j < 4:
            return offer(100, st == 100)                    # Rounds 1-4: ask 100; accept only a bid of 100
        return (O, min(100, max(st + 20, up(v))))           # Round 5: latest bid + 20, never below cost; no accepting
    if j < 4:
        return offer(0, st == 0)                            # Rounds 1-4: bid 0; accept only an ask of 0
    return (O, max(0, min(st - 20, dn(v))))                 # Round 5: latest ask - 20, never above value


def ratchet(role, v, t, fin, st, hist):
    j, has = t // 2, st != NO_PRICE
    if role == SELLER:
        R = 100 - v
        Op, B = up(v + .9 * R), up(v + .8 * R)              # Open O; Base B (both rounded up)
        G = Op - B
        if fin:
            return final(st >= up(v + .35 * R))             # at least cost + 35% of the room (rounded up)
        ask = up(B + [1, 9 / 16, 1 / 4, 1 / 16, 0][j] * G)  # O; B + 9/16 G; B + 1/4 G; B + 1/16 G; B
        return offer(ask, has and st >= ask)
    B = dn(v / 2)                                           # Cap B = half your value, rounded down
    if j < 4:
        bid = dn([0, 7 / 16, 3 / 4, 15 / 16][j] * B)        # 0; 7/16 of B; 3/4 of B; 15/16 of B
        return offer(bid, has and st <= bid)
    if has and st <= dn(.65 * v):                           # round 5: accept an ask of at most 65% of your value
        return (A, None)
    return (O, min(B, st) if has else B)                    # otherwise bid B, or their ask if it is lower


def ablation_h1(role, v, t, fin, st, hist):
    j, has = t // 2, st != NO_PRICE
    if role == SELLER:
        if fin:
            return final(st >= up(v + .37 * (100 - v)))
        ask = min(up(v) + 30, 100)                          # ask your cost rounded up + 30 (at most 100)
        return offer(ask, has and st >= ask)
    bid = dn(.25 * v) if j < 4 else dn(v)                   # a quarter of your value; round 5: your full value
    return offer(bid, has and st <= bid)


def ablation_h2(role, v, t, fin, st, hist):
    j, has = t // 2, st != NO_PRICE
    if role == SELLER:
        if fin:
            return final(st >= up(v))                       # at or above your cost (rounded up)
        ask = min(up(v + .37 * (100 - v)) + 30, 100) if j < 4 else up(v)   # rounds 1-4: F + 30; round 5: your cost
        return offer(ask, has and st >= ask)
    return ablation_h1(role, v, t, fin, st, hist)


def never_trade(role, v, t, fin, st, hist):
    return (W, None)                                        # Walk away at your first turn


SHEETS = {   # site id: (ranking-set member, sheet)
    "ai_champion": ("g02/a5/main1", open_floor_sheet(.37)),
    "ai_cheatsheet": ("derived/a_star_distilled", open_floor_sheet(.40)),
    "open_floor_high": ("g02/a5/main2", open_floor_sheet(.37, ask0=.85)),
    "ablation_htheory": ("derived/a_star_Htheory", open_floor_sheet(.37, lenient_final=True)),
    "ablation_h1": ("derived/a_star_H1", ablation_h1),
    "ablation_h2": ("derived/a_star_H2", ablation_h2),
    "island_one": ("g02/a2/main1", gate_sheet([.75, .45, .55, "ask_or_90"], [.3, .4, .6, .3], True)),
    "gate_a1": ("g02/a1/main2", gate_sheet([.75, .65, .55, .45], [.5, .5, .5, .55], True)),
    "gate_a2": ("g02/a2/main2", gate_sheet([.75, .45, .55, .9], [.3, .4, .6, .3], False)),
    "signal_floor": ("g02/a4/main2", signal_floor),
    "ratchet": ("g02/a6/main1", ratchet),
    "pocket_rule": ("pocket_pocket_seed_3", pocket_rule),
    "last_offer": ("D_E2", last_word),
    "posted_price": ("PP_E2", posted_price),
    "shaded_slow": ("CSB_E2", shaded_slow),
    "ultimatum20": ("holdout(20)", ultimatum20),
    "never_trade": ("never_trade", never_trade),
}

SHEET_TEXT_SHA = {   # sha256 of json.dumps(cheat_sheet, sort_keys=True), first 16 hex digits
    "ablation_h1": "18e3fb2080a791a4",
    "ablation_h2": "9e1945bd030fe17d",
    "ablation_htheory": "a08ad0dcc970118c",
    "ai_champion": "9943775e0ffeb2f3",
    "ai_cheatsheet": "7bd7c154045be2f3",
    "gate_a1": "81f5ec5162eaab49",
    "gate_a2": "90f8362a96013937",
    "island_one": "118bc94c26e4eecd",
    "last_offer": "70f9042995692502",
    "never_trade": "554c3b97b30ff9f3",
    "open_floor_high": "504f9f552c162356",
    "pocket_rule": "36fd4e90138f02ea",
    "posted_price": "cfd45d07bd6b440a",
    "ratchet": "a28c60b33e31c986",
    "shaded_slow": "523955d5137713dc",
    "signal_floor": "0ac3f9bddf977d1a",
    "ultimatum20": "6a4b79f7c8d57977",
}


def _names() -> dict:
    return {e["id"]: e for e in json.loads(NAMES.read_text())["strategies"]}


def _sha(sheet: dict) -> str:
    return hashlib.sha256(json.dumps(sheet, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def test_every_tier_1_and_2_sheet_is_encoded():
    names = _names()
    want = {i for i, e in names.items() if e["tier"] in (1, 2)}
    assert want == set(SHEETS), (want ^ set(SHEETS))
    for i, (member, _) in SHEETS.items():
        assert names[i]["code_name"] == member
        assert names[i].get("cheat_sheet", {}).get("seller") and names[i]["cheat_sheet"].get("buyer"), i


@pytest.mark.parametrize("sid", sorted(SHEETS))
def test_sheet_text_is_the_encoded_one(sid):
    assert _sha(_names()[sid]["cheat_sheet"]) == SHEET_TEXT_SHA.get(sid), (
        f"the cheat sheet of {sid} changed: check the encoding in this file against the new text, then update its "
        f"fingerprint to {_sha(_names()[sid]['cheat_sheet'])}")


@pytest.mark.parametrize("sid", sorted(SHEETS))
def test_sheet_plays_like_the_code(sid):
    member, sheet = SHEETS[sid]
    res = agreement(member, sheet)
    for role, r in res.items():
        assert r["decisions"] > 1000, (sid, role, r["decisions"])
        if sid in APPROXIMATE:
            assert abs(r["rate"] - APPROXIMATE[sid][role]) < 0.01, (sid, role, r["rate"])
        else:
            assert r["rate"] == 1.0, (sid, role, r["rate"], r["examples"])

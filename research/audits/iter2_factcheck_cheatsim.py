"""Run: PYTHONPATH=src python research/audits/iter2_factcheck_cheatsim.py [sheet ...]  (about 5 s; 2,000 games per role per opponent, 2 opponents).

Fact-check: play each cheat sheet as written against the real strategy's decisions.

The real strategy plays; at every one of its turns the cheat sheet is asked what it would do in the same
state (own value, round, offers so far). Agreement = same action kind and, for offers, the same price.
Opponents: random players (uniform IR prices, occasional accept/walk) so that all rounds are reached.
"""
import importlib, json, math, sys
import numpy as np
from negotiation.core import Strategy, NO_PRICE, SELLER, BUYER, OFFER, ACCEPT, WALK
from negotiation.e2 import E2
from negotiation.engine import play_matches
from negotiation.firewall import load_strategy
from negotiation.strategy_utils import make_actions

RS = {m["name"]: m for m in json.load(open("iter2/freeze/ranking_set.json"))["members"]}


def spec_of(name):
    e = RS[name]["entry"]
    if e["kind"] == "file":
        return load_strategy(e["path"], e["class"], e.get("params") or {})
    mod = importlib.import_module(e["module"])
    f = mod
    for p in e["qualname"].split("."):
        f = getattr(f, p)
    return f(**e["kwargs"])


class RandomOpp(Strategy):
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
        walk = (u > 1 - self.p_walk)
        return make_actions(price, accept=acc, walk=walk & ~acc)


class Checker(Strategy):
    def __init__(self, real, cheat, log):
        self.real, self.cheat, self.log = real, cheat, log

    def reset_match(self, info):
        super().reset_match(info)
        self.real.reset_match(info)

    def start_game(self, start):
        super().start_game(start)
        self.real.start_game(start)
        self.ok = np.ones(self.n, bool)
        self.seen = np.zeros(self.n, bool)

    def act(self, obs):
        a = self.real.act(obs)
        for i in np.flatnonzero(obs.active):
            k, p = self.cheat(self.role, float(self.value[i]), obs.t, bool(obs.final_response),
                              int(obs.standing[i]), [int(x) for x in obs.offers[i, :obs.t]])
            same = (k == a.kind[i]) and (k != OFFER or p == a.price[i])
            self.log["dec"] += 1
            self.log["agree"] += same
            self.seen[i] = True
            if not same:
                self.ok[i] = False
                if len(self.log["ex"]) < 6:
                    self.log["ex"].append(dict(role=self.role, v=float(self.value[i]), t=obs.t, stand=int(obs.standing[i]),
                                               hist=[int(x) for x in obs.offers[i, :obs.t]], real=(int(a.kind[i]), int(a.price[i])),
                                               cheat=(k, p)))
        return a

    def end_game(self, end):
        self.real.end_game(end)
        self.log["games"] += int(self.seen.sum())
        self.log["games_ok"] += int((self.ok & self.seen).sum())


def run(name, cheat, n=2000, seed=11):
    out = {}
    for role in (SELLER, BUYER):
        log = dict(dec=0, agree=0, games=0, games_ok=0, ex=[])
        for j, opp in enumerate([RandomOpp(0.12, 0.01), RandomOpp(0.0, 0.0)]):
            chk = Checker(spec_of(name).build(), cheat, log)
            if role == SELLER:
                play_matches(chk, opp, E2, n=n, seed=seed + j)
            else:
                play_matches(opp, chk, E2, n=n, seed=seed + 100 + j)
        out[role] = dict(games=log["games"], game_agree=log["games_ok"] / log["games"],
                         decisions=log["dec"], decision_agree=log["agree"] / log["dec"], examples=log["ex"])
    return out


# ---------------------------------------------------------------- cheat sheets (as written)
def up(x):
    return int(math.ceil(x - 1e-9))


def dn(x):
    return int(math.floor(x + 1e-9))


O, A, W = OFFER, ACCEPT, WALK


def offer(p, accept):
    return (A, None) if accept else (O, p)


def signal_floor(role, v, t, final, st, hist):
    j = t // 2
    has = st != NO_PRICE
    if role == SELLER:
        R = 100 - v
        F, H = up(v + .4 * R), up(v + .9 * R)
        D = (H - F) // 4
        if final:
            return (A, None) if st >= F else (W, None)
        if j < 3:
            return offer(H, has and st >= H)
        if j == 3:
            return offer(F + 4 * D, has and st >= up(v + .5 * R))
        return offer(F + 3 * D, has and st >= F)
    C, L = dn(.6 * v), dn(.1 * v)
    D = (C - L) // 4
    if j < 3:
        return offer(C - 4 * D, has and st <= .5 * v)
    if j == 3:
        return offer(C - 3 * D, has and st <= .55 * v)
    return offer(C, has and st <= C)


def open_floor_gen(fs, ask0=None):
    def f(role, v, t, final, st, hist):
        j = t // 2
        has = st != NO_PRICE
        if role == SELLER:
            F = up(v + fs * (100 - v))
            if final:
                return (A, None) if st >= F else (W, None)
            ask = min(F + 30, 100)
            if ask0 is not None and j < 3:
                ask = max(ask, up(v + ask0 * (100 - v)))
            return offer(ask, has and st >= ask)
        bid = dn(.25 * v) if j < 4 else dn(.6 * v)
        return offer(bid, has and st <= bid)
    return f


def decoy_gate_sheet(role, v, t, final, st, hist):
    """strategies_v2.md cheat sheet of g02/a2/main1, as written (no round-1/round-5 acceptance named)."""
    j = t // 2
    has = st != NO_PRICE
    if role == SELLER:
        R = 100 - v
        F = up(v + .35 * R)
        if final:
            return (A, None) if st >= F else (W, None)
        ask = 100 if j < 4 else min(F + 30, 100)
        thr = {1: .75, 2: .45, 3: .55}.get(j)
        return offer(ask, has and thr is not None and st >= v + thr * R)
    bid = [0, dn(.1 * v), dn(.15 * v), dn(.2 * v), dn(.6 * v)][j]
    if j < 4:
        return offer(bid, has and st <= [.3, .4, .6, .3][j] * v)
    return offer(bid, has and st <= bid)


def ultimatum(role, v, t, final, st, hist):
    j = t // 2
    if role == SELLER:
        if final:
            return (A, None) if st >= v else (W, None)
        if j < 4:
            return (O, 100)
        return (O, min(100, max(st + 20, up(v))))
    if j < 4:
        return (O, 0)
    return (O, max(0, min(st - 20, dn(v))))


def last_word(role, v, t, final, st, hist):
    j = t // 2
    has = st != NO_PRICE
    if role == SELLER:
        p = round((100 + v) / 2)
        if final:
            return (A, None) if st >= v + 20 else (W, None)
        return offer(p, has and st >= p)
    b = round(v / 2)
    return offer(0 if j < 4 else b, has and st <= b)


def posted(role, v, t, final, st, hist):
    has = st != NO_PRICE
    if role == SELLER:
        p = round((100 + v) / 2)
        if final:
            return (A, None) if st >= p else (W, None)
        return offer(p, has and st >= p)
    b = round(v / 2)
    return offer(b, has and st <= b)


def pocket_gen(toward="floor", recursive=True):
    """Pocket Rule, 3% / 18% / 1 point. toward: open toward the 'floor' (strategies_v2, overview) or the
    'limit' (code). recursive: each round give up 18% of the gap left from the previous (rounded) offer."""
    def sched(role, v):
        if role == SELLER:
            r = up(v)
            F = r + 1
            x0 = 100 - .03 * (100 - (F if toward == "floor" else r))
            xs, x = [], x0
            for j in range(6):
                if recursive:
                    a = up(x) if j == 0 else up(xs[-1] - .18 * (xs[-1] - F))
                else:
                    a = up(F + (x0 - F) * .82 ** j)
                xs.append(max(a, F))
            return xs
        r = dn(v)
        F = r - 1
        x0 = .03 * (F if toward == "floor" else r)
        xs = []
        for j in range(6):
            if recursive:
                a = dn(x0) if j == 0 else dn(xs[-1] + .18 * (F - xs[-1]))
            else:
                a = dn(F + (x0 - F) * .82 ** j)
            xs.append(min(a, F))
        return xs

    def f(role, v, t, final, st, hist):
        xs = sched(role, v)
        j = t // 2
        has = st != NO_PRICE
        if role == SELLER:
            if final:
                return (A, None) if st >= xs[5] else (W, None)
            return offer(xs[j], has and st >= xs[j])
        return offer(xs[j], has and st <= xs[j])
    return f


def ratchet(role, v, t, final, st, hist):
    j = t // 2
    has = st != NO_PRICE
    if role == SELLER:
        R = 100 - v
        Op, B = up(v + .9 * R), up(v + .8 * R)
        G = Op - B
        if final:
            return (A, None) if st >= up(v + .35 * R) else (W, None)
        ask = up(B + [1, .56, .25, .06, 0][j] * G)
        return offer(ask, has and st >= ask)
    B = dn(v / 2)
    if j < 4:
        bid = dn([0, .44, .75, .94][j] * B)
        return offer(bid, has and st <= bid)
    if has and st <= dn(.65 * v):
        return (A, None)
    return (O, min(B, st) if has else B)


def csb(role, v, t, final, st, hist):
    """strategies_v2.md cheat sheet of CSB_E2 as written."""
    j = t // 2
    has = st != NO_PRICE
    if role == SELLER:
        T = max(up(2 / 3 * v + 25), up(v))
        if final:
            return (A, None) if st >= T else (W, None)
        ask = [100, 100, 100, up(100 - .13 * (100 - T)), up(100 - .55 * (100 - T))][j]
        return offer(ask, has and st >= ask)
    T = min(dn(2 / 3 * v + 25 / 3), dn(v))
    bid = [0, 0, dn(.05 * T), dn(.29 * T), T][j]
    return offer(bid, has and st <= bid)


SHEETS = {
    "signal_floor": ("g02/a4/main2", signal_floor),
    "open_floor_A*": ("g02/a5/main1", open_floor_gen(.37)),
    "open_floor_distilled": ("derived/a_star_distilled", open_floor_gen(.40)),
    "open_floor_high_start": ("g02/a5/main2", open_floor_gen(.37, .85)),
    "decoy_gate_a2main1": ("g02/a2/main1", decoy_gate_sheet),
    "last_minute_ultimatum": ("holdout(20)", ultimatum),
    "last_word": ("D_E2", last_word),
    "posted_price": ("PP_E2", posted),
    "pocket_as_written(floor,recursive)": ("pocket_pocket_seed_3", pocket_gen("floor", True)),
    "pocket(limit,recursive)": ("pocket_pocket_seed_3", pocket_gen("limit", True)),
    "pocket(limit,closed-form)": ("pocket_pocket_seed_3", pocket_gen("limit", False)),
    "ratchet": ("g02/a6/main1", ratchet),
    "csb": ("CSB_E2", csb),
}



def gate_sheet(sa, ba, last_ask_floor, sa5=None, lowest_ask_rule=False, best_bid_rule=False):
    def f(role, v, t, final, st, hist):
        j = t // 2
        has = st != NO_PRICE
        if role == SELLER:
            R = 100 - v
            F = up(v + .35 * R)
            if final:
                return (A, None) if st >= F else (W, None)
            ask = (min(F + 30, 100) if (j == 4 and last_ask_floor) else 100)
            if best_bid_rule:
                bids = [x for x in hist[1::2] if x != NO_PRICE]
                if bids:
                    ask = max(ask, max(bids))
            thr = dict(zip([1, 2, 3, 4], sa)).get(j)
            ok = has and thr is not None and st >= v + thr * R
            if j == 4 and sa5 == "ask":
                ok = has and st >= ask
            return offer(ask, ok)
        bid = [0, dn(.1 * v), dn(.15 * v), dn(.2 * v), dn(.6 * v)][j]
        if lowest_ask_rule:
            asks = [x for x in hist[0::2] if x != NO_PRICE]
            bid = min([bid] + asks)
        if j < 4:
            return offer(bid, has and st <= max(bid, ba[j] * v))
        return offer(bid, has and st <= bid)
    return f


def pocket_closed_floor(role, v, t, final, st, hist):
    return pocket_gen("floor", False)(role, v, t, final, st, hist)


def csb_exact(role, v, t, final, st, hist):
    j = t // 2
    has = st != NO_PRICE
    if role == SELLER:
        T = max(up(2 / 3 * v + 25), up(v))
        if final:
            return (A, None) if st >= T else (W, None)
        fr = [0, 0.0005, 0.0173, 0.1317, 0.5549][j]
        ask = up(100 - fr * (100 - T))
        return offer(ask, has and st >= ask)
    T = min(dn(2 / 3 * v + 25 / 3), dn(v))
    bid = dn([0, 0, 0.0529, 0.2846, 1][j] * T)
    return offer(bid, has and st <= bid)


def ratchet_fix(role, v, t, final, st, hist):
    j = t // 2
    if role == BUYER and j < 4:
        B = dn(v / 2)
        bid = dn([0, 7 / 16, 3 / 4, 15 / 16][j] * B)
        return offer(bid, st != NO_PRICE and st <= bid)
    return ratchet(role, v, t, final, st, hist)


SHEETS.update({
    "decoy_gate_a1_sheet": ("g02/a1/main2", gate_sheet([.75, .65, .55, .45], [.5, .5, .5, .55], True)),
    "decoy_gate_a1_sheet+lowest_ask": ("g02/a1/main2", gate_sheet([.75, .65, .55, .45], [.5, .5, .5, .55], True, lowest_ask_rule=True, best_bid_rule=True)),
    "decoy_gate_a2main2_sheet": ("g02/a2/main2", gate_sheet([.75, .45, .55], [.3, .4, .6, .3], False)),
    "decoy_gate_a2main1_fixed": ("g02/a2/main1", gate_sheet([.75, .45, .55], [.3, .4, .6, .3], True, sa5="ask", lowest_ask_rule=True, best_bid_rule=True)),
    "pocket(floor,closed-form)": ("pocket_pocket_seed_3", pocket_closed_floor),
    "csb_exact_fractions": ("CSB_E2", csb_exact),
    "ratchet_fixed_fractions": ("g02/a6/main1", ratchet_fix),
})


if __name__ == "__main__":
    keys = sys.argv[1:] or list(SHEETS)
    res = {}
    for k in keys:
        nm, f = SHEETS[k]
        r = run(nm, f)
        res[k] = r
        print(k, nm, {ro: (x["games"], round(x["game_agree"], 4), round(x["decision_agree"], 4)) for ro, x in r.items()}, flush=True)
        for ro, x in r.items():
            for e in x["examples"][:3]:
                print("   ", e)
    pass

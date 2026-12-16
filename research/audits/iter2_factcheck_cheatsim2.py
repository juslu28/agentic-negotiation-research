"""Follow-up: the cheat sheets as now written in report/strategies_v2.md (commit 91b5f03), encoded from the text.
Run: PYTHONPATH=src python research/audits/iter2_factcheck_cheatsim2.py"""
import math, sys
sys.path.insert(0, "research/audits")
from iter2_factcheck_cheatsim import run, up, dn, offer, signal_floor, open_floor_gen, A, O, W, SELLER, NO_PRICE


def pocket(role, v, t, final, st, hist):
    j = t // 2
    has = st != NO_PRICE
    if role == SELLER:
        Wk = up(v); F = Wk + 1
        x = 100 - .03 * (100 - Wk)
        for _ in range(j):  # at the final response j = 5: one step beyond the round-5 ask
            x = x - .18 * (x - F)
        ask = max(up(x), F)
        if final:
            return (A, None) if st >= ask else (W, None)
        return offer(ask, has and st >= ask)
    Wk = dn(v); F = Wk - 1
    x = .03 * Wk
    for _ in range(j):
        x = x + .18 * (F - x)
    bid = min(dn(x), F)
    return offer(bid, has and st <= bid)


def ratchet(role, v, t, final, st, hist):
    j = t // 2
    has = st != NO_PRICE
    if role == SELLER:
        R = 100 - v
        Op, B = up(v + .9 * R), up(v + .8 * R)
        G = Op - B
        if final:
            return (A, None) if st >= up(v + .35 * R) else (W, None)
        ask = up(B + [1, 9 / 16, 1 / 4, 1 / 16, 0][j] * G)
        return offer(ask, has and st >= ask)
    B = dn(v / 2)
    if j < 4:
        bid = dn([0, 7 / 16, 3 / 4, 15 / 16][j] * B)
        return offer(bid, has and st <= bid)
    if has and st <= dn(.65 * v):
        return (A, None)
    return (O, min(B, st) if has else B)


def csb(role, v, t, final, st, hist):
    j = t // 2
    has = st != NO_PRICE
    if role == SELLER:
        T = max(up((2 * v + 75) / 3), up(v))
        if final:
            return (A, None) if st >= T else (W, None)
        ask = [100, 100, 99 if T <= 42 else 100, up(100 - .132 * (100 - T)), up(100 - .555 * (100 - T))][j]
        return offer(ask, has and st >= ask)
    T = min(dn((2 * v + 25) / 3), dn(v))
    bid = [0, 0, dn(.053 * T), dn(.285 * T), T][j]
    return offer(bid, has and st <= bid)


def gate(variant):
    def f(role, v, t, final, st, hist):
        j = t // 2
        has = st != NO_PRICE
        bids = [x for x in hist[1::2] if x != NO_PRICE]
        asks = [x for x in hist[0::2] if x != NO_PRICE]
        if role == SELLER:
            R = 100 - v
            F = up(v + .35 * R)
            if final:
                return (A, None) if st >= F else (W, None)
            if variant == "a2m2":
                ask = 100
                if j == 4 and bids and all(b < v - 1.65 * R for b in bids):
                    ask = F
                thr = {1: .75, 2: .45, 3: .55, 4: .9}.get(j)
                return offer(ask, has and thr is not None and st >= up(v + thr * R))
            ask = 100 if j < 4 else min(F + 30, 100)
            if bids:
                ask = max(ask, max(bids))
            if variant == "a2m1":
                if j == 4:
                    return offer(ask, has and st >= min(ask, up(v + .9 * R)))
                thr = {1: .75, 2: .45, 3: .55}.get(j)
            else:
                thr = {1: .75, 2: .65, 3: .55, 4: .45}.get(j)
            return offer(ask, has and thr is not None and st >= up(v + thr * R))
        bid = [0, dn(.1 * v), dn(.15 * v), dn(.2 * v), dn(.6 * v)][j]
        if asks:
            bid = min(bid, min(asks))
        if j == 4:
            return offer(bid, has and st <= bid)
        lim = ([.3, .4, .6, .3] if variant != "a1" else [.5, .5, .5, .55])[j] * v
        return offer(bid, has and st <= lim)
    return f


SHEETS = {
    "Signal Floor": ("g02/a4/main2", signal_floor),
    "Open Floor": ("g02/a5/main1", open_floor_gen(.37)),
    "Pocket Rule": ("pocket_pocket_seed_3", pocket),
    "Ratchet": ("g02/a6/main1", ratchet),
    "Shaded Slow Conceder": ("CSB_E2", csb),
    "Decoy Gate (a2 main1)": ("g02/a2/main1", gate("a2m1")),
    "Decoy Gate (a1)": ("g02/a1/main2", gate("a1")),
    "Decoy Gate (a2 main2)": ("g02/a2/main2", gate("a2m2")),
}
if __name__ == "__main__":
    for k, (nm, f) in SHEETS.items():
        r = run(nm, f)
        print(k, nm, {ro: (x["games"], round(100 * x["game_agree"], 2), round(100 * x["decision_agree"], 2)) for ro, x in r.items()})
        for ro, x in r.items():
            for e in x["examples"][:2]:
                print("   ", e)

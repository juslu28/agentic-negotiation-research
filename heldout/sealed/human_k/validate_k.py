"""Validate variant K (SEALED) and compare it with variants A and B.

    python validate_k.py --cv         # 5-fold CV grouped by post within DEV -> results/cv_k.json
    python validate_k.py --compare    # K vs A vs B against 9 baselines + 4 theory delegates
                                      # (claims off, q = 0.05, n = 20,000) -> results/compare_k.json

CV: the folds are the repository's (salt "anr-cv-fold-v1"). For each fold, K's
records are rebuilt from the four training folds. The fitted policy plays
itself in the CraigslistBargain situation: level="listing", no binding limits
(cost 0.5, value 100.5), q = 0, claims off. The play runs on the repository
engine, and its statistics are compared with the held-out fold, under the same
definitions as the repository's validation of A. Decision-level log-loss
compares K's neighbour-share probabilities with a constant baseline and with
A's logit, on the same held-out decisions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fit_k  # noqa: E402
import human_k  # noqa: E402
import kdata  # noqa: E402
from negotiation import baselines, engine  # noqa: E402
from negotiation.core import (END_ACCEPT_BUYER, END_ACCEPT_SELLER, END_DEADLINE,  # noqa: E402
                              END_WALK_BUYER, END_WALK_SELLER, NO_PRICE, EnvConfig)

RESULTS = HERE / "results"
CV_SALT = "anr-cv-fold-v1"


def fold_of(post_id: str, k: int) -> int:
    h = hashlib.sha256((CV_SALT + "|" + str(post_id)).encode()).digest()
    return int.from_bytes(h[:8], "big") % k


# ---------------------------------------------------------------------------
# Dialogue-level statistics (same definitions as the repository's A/B validation)
# ---------------------------------------------------------------------------
def stats(move_lists) -> dict:
    rho1, s1, sb, ss, nb, ns, pos, fin = [], [], [], [], [], [], [], []
    ends = Counter()
    open_acc = []
    for mv in move_lists:
        if len(mv) < 2:
            continue
        R = mv[0][2]
        off = {"buyer": [], "seller": []}
        for role, kind, p in mv:
            if kind == "offer":
                off[role].append(p / R)
        b, s = off["buyer"], off["seller"]
        open_acc.append(mv[1][1] == "accept")
        if mv[1][0] == "buyer" and mv[1][1] == "offer":
            rho1.append(b[0])
            if len(s) >= 2:
                s1.append(s[1])
        sb += [y - x for x, y in zip(b, b[1:])]
        ss += [x - y for x, y in zip(s, s[1:])]
        nb.append(len(b))
        ns.append(len(s) - 1)
        role, kind, p = mv[-1]
        if kind == "offer":
            ends["censored"] += 1
            continue
        ends[f"{role}_{kind}"] += 1
        if kind == "accept":
            f = p / R
            fin.append(f)
            if b and b[0] < 1 - 1e-9:
                pos.append((f - b[0]) / (1 - b[0]))
    ended = sum(v for k, v in ends.items() if k != "censored")

    def q(x):
        x = np.asarray(x, float)
        return [float(np.quantile(x, p)) for p in (.25, .5, .75)] if len(x) else [None] * 3

    nzb = [v for v in sb if abs(v) > 1e-9]
    nzs = [v for v in ss if abs(v) > 1e-9]
    return {
        "n": len(move_lists),
        "deal_rate": (ends["buyer_accept"] + ends["seller_accept"]) / ended if ended else None,
        "walk_rate_buyer": ends["buyer_walk"] / ended if ended else None,
        "walk_rate_seller": ends["seller_walk"] / ended if ended else None,
        "opening_accept_rate": float(np.mean(open_acc)) if open_acc else None,
        "rho1_q": q(rho1), "seller_counter_q": q(s1),
        "step_buyer_q": q(nzb), "step_seller_q": q(nzs),
        "insist_share_buyer": float(np.mean(np.abs(sb) < 1e-9)) if sb else None,
        "insist_share_seller": float(np.mean(np.abs(ss) < 1e-9)) if ss else None,
        "buyer_offers_mean": float(np.mean(nb)), "seller_counters_mean": float(np.mean(ns)),
        "final_ratio_q": q(fin), "final_position_q": q(pos),
    }


def engine_moves(res, pmax: int = 100) -> list:
    """Move lists from a recorded engine result (K = 1)."""
    out = []
    offers, er, et, price = res.offers[:, 0, :], res.end_reason[:, 0], res.end_turn[:, 0], res.price[:, 0]
    for i in range(offers.shape[0]):
        mv = [["seller" if t % 2 == 0 else "buyer", "offer", offers[i, t] / pmax]
              for t in range(offers.shape[1]) if offers[i, t] != NO_PRICE]
        e = er[i]
        if e == END_ACCEPT_SELLER:
            mv.append(["seller", "accept", price[i] / pmax])
        elif e == END_ACCEPT_BUYER:
            mv.append(["buyer", "accept", price[i] / pmax])
        elif e in (END_WALK_SELLER, END_DEADLINE):
            mv.append(["seller", "walk", None])
        elif e == END_WALK_BUYER:
            mv.append(["buyer", "walk", None])
        out.append(mv)
    return out


def simulate_cb(key: str, cell: str, n: int, seed: int) -> list:
    """K plays itself in the CB situation (listing mode, no binding limits, q = 0)."""
    cfg = EnvConfig(q=0.0, claims_enabled=False)
    S = human_k.HumanK(key, cell, "k-s", level="listing")
    B = human_k.HumanK(key, cell, "k-b", level="listing")
    res = engine.play_matches(S, B, cfg, n=n, seed=seed, record=True,
                              seller_values=np.full((n, 1), 0.5),
                              buyer_values=np.full((n, 1), 100.5))
    assert res.invalid_seller == res.invalid_buyer == 0
    return engine_moves(res)


def decision_logloss(key: str, test_rec: dict, train_rec: dict) -> dict:
    """Held-out log-loss of K's neighbour-share action probabilities (pooled tables)."""
    sha, rec = human_k.load_file(key)
    h = rec["hyper"]
    out = {}
    for role in ("seller", "buyer"):
        act_tab, _ = human_k.neighbour_tables(sha, rec, role, -1)
        counts = np.stack([(act_tab == a).sum(axis=1) for a in (0, 1, 2)], axis=1)
        P = (counts + 0.5) / (counts.sum(axis=1, keepdims=True) + 1.5)
        d = test_rec["decisions"][role]
        kopp = np.asarray(d["kopp"], float)
        g = human_k.grid_index(h, np.asarray(d["x"]), np.asarray(d["r"]), kopp, np.asarray(d["cown"]))
        y = np.asarray(d["act"], int)
        p = P[g, y]
        base = np.bincount(np.asarray(train_rec["decisions"][role]["act"], int), minlength=3)
        base = base / base.sum()
        late = np.asarray(d["r"]) >= 3
        out[role] = {"n": int(len(y)), "logloss_k": float(-np.mean(np.log(p))),
                     "logloss_baseline": float(-np.mean(np.log(base[y]))),
                     "late_n": int(late.sum()),
                     "late_pred_walk": float(P[g[late], 2].mean()) if late.any() else None,
                     "late_obs_walk": float(np.mean(y[late] == 2)) if late.any() else None}
    return out


KEY = ("deal_rate", "opening_accept_rate", "rho1_q", "seller_counter_q", "final_ratio_q",
       "final_position_q", "buyer_offers_mean", "seller_counters_mean", "walk_rate_buyer",
       "walk_rate_seller", "insist_share_buyer", "insist_share_seller", "step_buyer_q",
       "step_seller_q")
CELL_KEY = ("deal_rate", "rho1_median", "seller_counter_median", "final_ratio_median",
            "final_position_median", "buyer_offers_mean")


def _flat(st: dict) -> dict:
    out = dict(st)
    for k in ("rho1", "seller_counter", "final_ratio", "final_position"):
        out[f"{k}_median"] = st[f"{k}_q"][1]
    return out


def cross_validate(k: int = 5, n_sim: int = 4000, seed: int = 11) -> dict:
    from negotiation.data import fit_human as fh     # A's logit, for reference only
    ds = kdata.load_partition("dev")
    folds = {d.dialogue_id: fold_of(d.post_id, k) for d in ds}
    rows, cells = [], []
    for f in range(k):
        train = [d for d in ds if folds[d.dialogue_id] != f]
        test = [d for d in ds if folds[d.dialogue_id] == f]
        assert not ({d.post_id for d in train} & {d.post_id for d in test})
        rec = fit_k._restore_nan(json.loads(json.dumps(fit_k.build(train, f"DEV-train-{f}"))))
        key = human_k.register(rec)
        obs = stats([kdata.moves(d) for d in test])
        sim = stats(simulate_cb(key, "pooled", n_sim, seed + f))
        test_rec = kdata.records(test)
        dl = decision_logloss(key, test_rec, kdata.records(train))
        am_tr = [fh.e0_moves(d) for d in train]
        am_te = [fh.e0_moves(d) for d in test]
        a_dec = fh.decision_check(fh.fit_params(am_tr), am_tr, am_te)
        for role in ("seller", "buyer"):
            dl[role]["logloss_A"] = a_dec[role]["logloss_model"]
            dl[role]["n_A"] = a_dec[role]["n"]
        rows.append({"fold": f, "n_test": len(test), "observed": obs, "model": sim, "decisions": dl})
        for cell in kdata.CELLS:
            te = [kdata.moves(d) for d in test if kdata.cell_of(d) == cell]
            sp = _flat(stats(simulate_cb(key, cell, n_sim // 4, seed + 100 * f + kdata.CELLS.index(cell))))
            ob = _flat(stats(te))
            cells.append({"fold": f, "cell": cell, "n_test": len(te),
                          "observed": {s: ob[s] for s in CELL_KEY},
                          "profile_model": {s: sp[s] for s in CELL_KEY},
                          "pooled_model": {s: _flat(sim)[s] for s in CELL_KEY}})
    return {"k": k, "n_sim": n_sim, "folds": rows, "cells": cells, "summary": summarize(rows, cells)}


def summarize(rows, cells) -> dict:
    out = {"pooled": {}, "decisions": {}, "cells": {}}
    for s in KEY:
        o = [r["observed"][s] for r in rows]
        m = [r["model"][s] for r in rows]
        if isinstance(o[0], list):
            out["pooled"][s] = {"observed": np.mean(o, axis=0).round(4).tolist(),
                                "model": np.mean(m, axis=0).round(4).tolist()}
        else:
            o, m = np.asarray(o, float), np.asarray(m, float)
            out["pooled"][s] = {"observed": round(float(o.mean()), 4),
                                "observed_fold_sd": round(float(o.std(ddof=1)), 4),
                                "model": round(float(m.mean()), 4),
                                "mae": round(float(np.abs(m - o).mean()), 4)}
    for role in ("seller", "buyer"):
        d = [r["decisions"][role] for r in rows]
        n = np.array([x["n"] for x in d], float)
        ln = np.array([x["late_n"] for x in d], float)
        out["decisions"][role] = {
            "n": int(n.sum()),
            "logloss_k": round(float(np.average([x["logloss_k"] for x in d], weights=n)), 4),
            "logloss_A": round(float(np.average([x["logloss_A"] for x in d], weights=n)), 4),
            "logloss_baseline": round(float(np.average([x["logloss_baseline"] for x in d], weights=n)), 4),
            "late_pred_walk": round(float(np.average([x["late_pred_walk"] for x in d], weights=ln)), 4),
            "late_obs_walk": round(float(np.average([x["late_obs_walk"] for x in d], weights=ln)), 4)}
    for s in CELL_KEY:
        rr = [c for c in cells if c["n_test"] >= 15 and c["observed"][s] is not None]
        o = np.array([c["observed"][s] for c in rr], float)
        p = np.array([c["profile_model"][s] for c in rr], float)
        q = np.array([c["pooled_model"][s] for c in rr], float)
        ok = np.isfinite(o) & np.isfinite(p) & np.isfinite(q)
        out["cells"][s] = {"n": int(ok.sum()),
                           "corr_profile_vs_observed": round(float(np.corrcoef(p[ok], o[ok])[0, 1]), 3),
                           "mae_profile": round(float(np.abs(p[ok] - o[ok]).mean()), 4),
                           "mae_pooled": round(float(np.abs(q[ok] - o[ok]).mean()), 4)}
    return out


# ---------------------------------------------------------------------------
# K vs A vs B against the distinct baselines and the theory delegates
# ---------------------------------------------------------------------------
DISTINCT = ("boulware", "linear", "conceder", "hardliner", "split_difference", "tft_absolute",
            "tft_relative", "naive_acceptor", "bluffer_limit")


def compare(n: int = 20000, seed: int = 2027, q: float = 0.05) -> dict:
    from negotiation.opponents import human
    from negotiation.theory_delegates import theory_specs
    cfg = EnvConfig(q=q, claims_enabled=False)
    bl = {b.name: b for b in baselines.baseline_specs()}
    opponents = [bl[nm] for nm in DISTINCT] + list(theory_specs())
    variants = {"A": human.profile_specs(variant="A"), "B": human.profile_specs(variant="B"),
                "K": human_k.k_profile_specs()}
    out = {"n": n, "seed": seed, "q": q, "claims_enabled": False, "rows": [], "self_play": {}}
    for o in opponents:
        row = {"opponent": o.name}
        for v, specs in variants.items():
            hs, hb, ob, osl, d1, d2 = [], [], [], [], [], []
            for h in specs:
                r1 = engine.play_matches(h, o, cfg, n=n, seed=seed)     # human sells
                r2 = engine.play_matches(o, h, cfg, n=n, seed=seed)     # human buys
                assert r1.invalid_seller == 0 and r2.invalid_buyer == 0
                assert r1.ir_violations_seller == 0 and r2.ir_violations_buyer == 0
                hs.append(r1.seller_payoff.mean()); ob.append(r1.buyer_payoff.mean())
                hb.append(r2.buyer_payoff.mean()); osl.append(r2.seller_payoff.mean())
                d1.append(r1.deal.mean()); d2.append(r2.deal.mean())
            row[v] = {"sells": float(np.mean(hs)), "buys": float(np.mean(hb)),
                      "deal": float((np.mean(d1) + np.mean(d2)) / 2),
                      "opp": float((np.mean(ob) + np.mean(osl)) / 2)}
        out["rows"].append(row)
    for v, specs in variants.items():
        acc = {k: [] for k in ("seller", "buyer", "deal", "eff", "open_minus_cost", "open_cost_corr",
                               "value_minus_first", "end_turn")}
        for h in specs:
            r = engine.play_matches(h, h, cfg, n=n, seed=seed, record=True)
            c, val = r.costs[:, 0], r.values[:, 0]
            o0, o1 = r.offers[:, 0, 0], r.offers[:, 0, 1]
            acc["seller"].append(r.seller_payoff.mean()); acc["buyer"].append(r.buyer_payoff.mean())
            acc["deal"].append(r.deal.mean())
            acc["eff"].append(r.realized_surplus.mean() / r.first_best_surplus.mean())
            ok = o0 != NO_PRICE
            acc["open_minus_cost"].append(float(np.mean(o0[ok] - c[ok])))
            acc["open_cost_corr"].append(float(np.corrcoef(o0[ok], c[ok])[0, 1]))
            ok1 = o1 != NO_PRICE
            acc["value_minus_first"].append(float(np.mean(val[ok1] - o1[ok1])))
            acc["end_turn"].append(float(r.end_turn.mean()))
        out["self_play"][v] = {k: float(np.mean(x)) for k, x in acc.items()}
    # how far K is from A and B: mean absolute difference of the human's role-averaged payoff
    for other in ("A", "B"):
        diffs = [abs((r["K"]["sells"] + r["K"]["buys"]) / 2 - (r[other]["sells"] + r[other]["buys"]) / 2)
                 for r in out["rows"]]
        out[f"mean_abs_payoff_diff_K_vs_{other}"] = float(np.mean(diffs))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cv", action="store_true")
    ap.add_argument("--compare", action="store_true")
    args = ap.parse_args(argv)
    RESULTS.mkdir(exist_ok=True)
    if args.cv:
        t0 = time.time()
        cv = cross_validate()
        cv["elapsed_s"] = round(time.time() - t0, 1)
        (RESULTS / "cv_k.json").write_text(json.dumps(cv, indent=1, sort_keys=True) + "\n")
        print(json.dumps(cv["summary"], indent=1))
    if args.compare:
        t0 = time.time()
        cmp_ = compare()
        cmp_["elapsed_s"] = round(time.time() - t0, 1)
        (RESULTS / "compare_k.json").write_text(json.dumps(cmp_, indent=1, sort_keys=True) + "\n")
        print(json.dumps({k: v for k, v in cmp_.items() if k != "rows"}, indent=1))
        for r in cmp_["rows"]:
            print(r["opponent"], {v: {k: round(x, 2) for k, x in r[v].items()} for v in ("A", "B", "K")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

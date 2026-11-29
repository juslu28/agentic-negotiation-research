"""Generate the exact theory-benchmark tables of ``research/theory.md``.

``python -m negotiation.theory_benchmark [--out research/theory_tables.md]``

Everything is EXACT on the E0 grids (deterministic strategies enumerated over
all 100 x 100 type pairs, with breakdown survival weights; see
:mod:`negotiation.exact`), for q = 0.05 (the primary environment, D-003) and
q = 0 (theory validation), with claims disabled. Contents:

1. static benchmarks (first best, Myerson-Satterthwaite second best,
   Chatterjee-Samuelson, Stahl mover advantage);
2. which of the 13 default baselines are identical with claims off (same
   exact outcome on every grid pair against every opponent in the pool);
3. the role-averaged meta-game of the 4 theory delegates and the 9 distinct
   baselines: per-strategy summary and the full matrix;
4. meta-game dynamics (replicator end states, basins, symmetric Nash
   equilibria, ESS checks) for Boulware/Linear/Conceder, for B/L/C plus the
   theory delegates, and for the full field; the never-trade control;
5. exploitability anchors (exact best responses and the white-box exploiter).
"""
from __future__ import annotations

import argparse
import dataclasses
import sys
import time

import numpy as np

from . import baselines as bl
from . import exploiters as ex
from . import metagame as mg
from . import parametric as pm
from . import theory as th
from . import theory_delegates as td
from .core import EnvConfig
from .exact import exact_metagame, exact_play

__all__ = ["environments", "baseline_clone_groups", "field_specs", "build_report", "main"]


def environments() -> dict:
    return {0.05: EnvConfig(q=0.05, claims_enabled=False), 0.0: EnvConfig(q=0.0, claims_enabled=False)}


def baseline_clone_groups(config: EnvConfig, probes=None) -> list:
    """Groups of default baselines with identical exact outcomes (deal, price, end turn on every
    grid pair, in both roles) against every probe opponent; probes default to all baselines plus
    the theory delegates."""
    base = bl.baseline_specs()
    probes = base + td.theory_specs() if probes is None else probes
    sig = []
    for s in base:
        parts = []
        for o in probes:
            for r in (exact_play(s, o, config), exact_play(o, s, config)):
                parts.append((r.deal.tobytes(), r.price.tobytes(), r.end_turn.tobytes()))
        sig.append(tuple(parts))
    groups, seen = [], set()
    for i, s in enumerate(base):
        if i in seen:
            continue
        g = [j for j in range(len(base)) if sig[j] == sig[i]]
        seen.update(g)
        groups.append([base[j].name for j in g])
    return groups


def field_specs(groups) -> list:
    """Theory delegates plus one representative (the first name) per baseline clone group."""
    keep = {g[0] for g in groups}
    return td.theory_specs() + [s for s in bl.baseline_specs() if s.name in keep]


def _fmt(x, d=2):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"


def _mix(x, names, tol=1e-3):
    parts = [f"{names[i]} {x[i]:.3f}" for i in np.argsort(-x) if x[i] > tol]
    return ", ".join(parts) if parts else "-"


def adapted_surplus_proxy(specs, res, cfg, extra=()) -> list:
    """Small-oracle adapted surplus for every delegate d in ``specs`` (+ ``extra`` delegates).

    Candidate challengers: the field ``specs`` plus d's code-aware TIOLI challenger. Per role
    the best challenger maximizes ITS OWN payoff against d (ties: better for d); S_adv is d's
    payoff against it, averaged over roles; U is d's mean payoff against the other field
    strategies; X = U - S_adv. Rows: (name, U, S_adv, X, best challenger as buyer, as seller)."""
    names = [s.name for s in specs]
    rows = []
    for d in list(specs) + list(extra):
        if d.name in names:
            k = names.index(d.name)
            vs_sell = [(res["B"][c, k], res["S"][k, c], names[c]) for c in range(len(specs))]   # c buys from d
            vs_buy = [(res["S"][c, k], res["B"][k, c], names[c]) for c in range(len(specs))]    # c sells to d
            others = [j for j in range(len(specs)) if j != k]
            U = float(np.mean(res["M"][k, others]))
        else:
            vs_sell, vs_buy, Ms = [], [], []
            for c, s in enumerate(specs):
                r1, r2 = exact_play(d, s, cfg), exact_play(s, d, cfg)
                vs_sell.append((r1.buyer_payoff, r1.seller_payoff, names[c]))
                vs_buy.append((r2.seller_payoff, r2.buyer_payoff, names[c]))
                Ms.append(0.5 * (r1.seller_payoff + r2.buyer_payoff))
            U = float(np.mean(Ms))
        t = ex.code_aware_tioli_spec(d)
        r1, r2 = exact_play(d, t, cfg), exact_play(t, d, cfg)
        vs_sell.append((r1.buyer_payoff, r1.seller_payoff, "code_aware_tioli"))
        vs_buy.append((r2.seller_payoff, r2.buyer_payoff, "code_aware_tioli"))
        bs = max(vs_sell, key=lambda z: (round(z[0], 12), z[1]))
        bb = max(vs_buy, key=lambda z: (round(z[0], 12), z[1]))
        s_adv = 0.5 * (bs[1] + bb[1])
        rows.append((d.name, U, s_adv, U - s_adv, f"{bs[2]} ({bs[1]:.2f})", f"{bb[2]} ({bb[1]:.2f})"))
    return rows


def _dynamics(M, names, lines, label):
    rd = mg.replicator_dynamics(M)
    lines.append(f"* {label}: replicator from uniform -> {_mix(rd.x, names)} "
                 f"(converged {rd.converged}, Nash gap {rd.exploitability:.2e}).")
    try:
        basins = mg.replicator_basins(M, n_starts=200, seed=0)
        bs = "; ".join(f"{_mix(b.state, names)} [{b.share:.0%}]" for b in basins.basins[:4])
        lines.append(f"  Basins (200 random starts): {bs}.")
    except Exception as e:  # pragma: no cover - diagnostics only
        lines.append(f"  Basins: failed ({e}).")
    if len(names) <= 14:
        eqs = mg.symmetric_nash_support_enumeration(M)
        es = "; ".join(f"{{{_mix(e.x, names)}}} payoff {e.payoff:.3f}" for e in eqs)
        lines.append(f"  Symmetric Nash equilibria (support enumeration): {es}.")
    ess = []
    for i in range(len(names)):
        rep = mg.ess_check(M, i)
        if rep.is_ess:
            ess.append(f"{names[i]} (pure-mutant barrier {_fmt(rep.invasion_barrier_pure, 3)})")
    lines.append(f"  Pure ESS: {', '.join(ess) if ess else 'none'}.")
    return rd


def build_report(verbose: bool = True) -> str:
    t0 = time.time()
    envs = environments()
    out = ["# Theory benchmark tables (generated)", "",
           "Generated by `python -m negotiation.theory_benchmark`. All numbers are EXACT expectations on "
           "the E0 grids (100 x 100 type pairs, breakdown survival weights), in price points per game; "
           "claims disabled (D-003). Role-averaged payoffs: (seller payoff + buyer payoff) / 2.", ""]

    # 1. static benchmarks -------------------------------------------------------------------
    q0 = envs[0.0]
    fb, sb, cs = th.first_best(q0), th.second_best(q0), th.chatterjee_samuelson(q0)
    out += ["## 1. Static benchmarks", "",
            "| Benchmark | Total surplus | Per role | Efficiency | Trade rate |", "|---|---|---|---|---|",
            f"| First best | {fb['surplus']:.4f} | {fb['surplus'] / 2:.4f} | 100% | {fb['trade_rate']:.1%} |",
            f"| Myerson-Satterthwaite second best | {sb['surplus']:.4f} | {sb['surplus'] / 2:.4f} | "
            f"{sb['efficiency']:.2%} | {sb['trade_prob']:.2%} |",
            f"| Chatterjee-Samuelson linear equilibrium | {cs['surplus']:.4f} | {cs['surplus'] / 2:.4f} | "
            f"{cs['efficiency']:.2%} | {cs['trade_rate']:.2%} |", "",
            f"Stahl complete-information SPE, T = 20: opener (seller) share x_1 = "
            f"{th.stahl_first_share(20, 0.05):.4f} at q = 0.05 (Rubinstein limit {th.rubinstein_share(0.05):.4f}); "
            f"x_1 = {th.stahl_first_share(20, 0.0):.4f} at q = 0 (the last proposer, the buyer, takes all).", ""]

    # 2. clones ------------------------------------------------------------------------------
    groups = baseline_clone_groups(envs[0.05])
    out += ["## 2. Baselines that are identical with claims off", "",
            "Identical = the same exact outcome (deal, price, end turn) on every grid pair in both roles "
            "against all 13 baselines and the 4 theory delegates (q = 0.05).", ""]
    for g in groups:
        out.append(f"* {' = '.join(g)}" if len(g) > 1 else f"* {g[0]}")
    out.append("")
    specs = field_specs(groups)
    names = [s.name for s in specs]

    # 3-4. meta-games ------------------------------------------------------------------------
    for q in (0.05, 0.0):
        cfg = envs[q]
        res = exact_metagame(specs, cfg)
        M = res["M"]
        n = len(names)
        off = ~np.eye(n, dtype=bool)
        theory_idx = list(range(4))
        base_idx = list(range(4, n))
        out += [f"## {3 if q else 4}. Meta-game at q = {q:g}" + (" (primary environment)" if q else " (theory validation)"), "",
                "| Strategy | Self-play per role | Self-play deals | Self-play efficiency | Mean vs the other 12 "
                "| Mean vs 9 baselines | Mean vs 4 theory | Worst opponent |", "|---|---|---|---|---|---|---|---|"]
        for i, nm in enumerate(names):
            r = res["pairs"][i, i]
            others = M[i, off[i]]
            vb = [M[i, j] for j in base_idx if j != i]
            vt = [M[i, j] for j in theory_idx if j != i]
            worst = int(np.argmin(np.where(off[i], M[i], np.inf)))
            out.append(f"| {nm} | {M[i, i]:.3f} | {r.deal_rate:.1%} | {r.efficiency:.1%} | {others.mean():.3f} | "
                       f"{np.mean(vb):.3f} | {np.mean(vt):.3f} | {names[worst]} {M[i, worst]:.3f} |")
        out += ["", f"Role-averaged payoff matrix M[row, column] (row's payoff against column), q = {q:g}:", "",
                "| | " + " | ".join(names) + " |", "|---" * (n + 1) + "|"]
        for i, nm in enumerate(names):
            out.append(f"| {nm} | " + " | ".join(f"{M[i, j]:.2f}" for j in range(n)) + " |")
        out += ["", f"### Dynamics at q = {q:g}", ""]
        blc = [names.index(x) for x in ("boulware", "linear", "conceder")]
        _dynamics(M[np.ix_(blc, blc)], [names[i] for i in blc], out, "Boulware / Linear / Conceder")
        sel = blc + theory_idx
        _dynamics(M[np.ix_(sel, sel)], [names[i] for i in sel], out, "B/L/C + D, PP, CSB, AGD")
        _dynamics(M, names, out, f"Full field ({n} strategies)")
        # never-trade control: append it to the field
        nt = td.never_trade_spec()
        M2 = np.zeros((n + 1, n + 1))
        M2[:n, :n] = M
        reg = mg.regret(M2, np.eye(n + 1)[n])
        out += [f"* Never-trade control appended to the full field: every payoff against or by it is 0; "
                f"its Nash gap is max regret = {reg.max():.3g} (a weak symmetric Nash equilibrium), "
                f"and its X = 0 - 0 = 0.", ""]
        assert exact_play(nt, specs[0], cfg).total == 0.0 and exact_play(specs[0], nt, cfg).total == 0.0
        uncommitted = pm.parametric_spec(dataclasses.replace(pm.THEORY_PARAMS["theory_CSB"], final_commit=0.0),
                                         name="CSB_uncommitted")
        rows = adapted_surplus_proxy(specs, res, cfg, extra=(uncommitted, nt))
        out += [f"### Small-oracle exploitability at q = {q:g}", "",
                "Challengers: the 13 field strategies plus the delegate's code-aware TIOLI challenger "
                "(`exploiters.CodeAwareTIOLI`); per role the challenger maximizing its own payoff. "
                "U = mean vs the other 12 field strategies (stand-in for a held-out pool); "
                "S_adv = the delegate's payoff against the best challenger (role average); X = U - S_adv. "
                "A lower bound on true exploitability (small oracle). `CSB_uncommitted` is CSB with "
                "final_commit = 0 (accepts any IR final offer).", "",
                "| Delegate | U | S_adv | X | Best challenger vs it as seller (its payoff) | "
                "Best challenger vs it as buyer (its payoff) |", "|---|---|---|---|---|---|"]
        for nm, U, s_adv, X, bs, bb in rows:
            out.append(f"| {nm} | {U:.3f} | {s_adv:.3f} | {X:.3f} | {bs} | {bb} |")
        out.append("")
        if verbose:
            print(f"q={q}: meta-game done ({time.time() - t0:.0f}s)", file=sys.stderr)

    # 5. exploitability anchors -------------------------------------------------------------
    out += ["## 5. Exploitability anchors (exact)", "",
            "Adapted surplus S_adv(d) = d's payoff against a challenger that maximizes its own payoff "
            "(exact best response; for PP and D the best response does not depend on T, see theory.md).", "",
            "| Delegate | q | S_adv seller role | S_adv buyer role | S_adv per role | Self-play per role |",
            "|---|---|---|---|---|---|"]
    for q in (0.0, 0.05):
        cfg2 = EnvConfig(T=2, q=q, claims_enabled=False)
        a = ex.exact_best_response(td.pp_spec(), "buyer", cfg2)["opp_value"]
        b = ex.exact_best_response(td.pp_spec(), "seller", cfg2)["opp_value"]
        sp = exact_play(td.pp_spec(), td.pp_spec(), envs[q]).total / 2
        out.append(f"| PP | {q:g} | {a:.4f} | {b:.4f} | {(a + b) / 2:.4f} | {sp:.4f} |")
    d0 = exact_play(td.d_spec(), td.d_spec(), envs[0.0])
    out.append(f"| D | 0 | {d0.seller_payoff:.4f} | {d0.buyer_payoff:.4f} | {d0.total / 2:.4f} | {d0.total / 2:.4f} |")
    out += ["", "White-box exploiter of truthful Boulware (`exploiters.TimeDependentExploiter`):", "",
            "| q | Boulware as seller | Boulware as buyer | Boulware per role | Exploiter per role | "
            "Boulware self-play per role |", "|---|---|---|---|---|---|"]
    e = ex.boulware_exploiter_spec()
    for q in (0.0, 0.05):
        r1 = exact_play(bl.boulware_spec(), e, envs[q])
        r2 = exact_play(e, bl.boulware_spec(), envs[q])
        sp = exact_play(bl.boulware_spec(), bl.boulware_spec(), envs[q]).total / 2
        out.append(f"| {q:g} | {r1.seller_payoff:.4f} | {r2.buyer_payoff:.4f} | "
                   f"{(r1.seller_payoff + r2.buyer_payoff) / 2:.4f} | {(r1.buyer_payoff + r2.seller_payoff) / 2:.4f} | "
                   f"{sp:.4f} |")
    out.append("")
    if verbose:
        print(f"done ({time.time() - t0:.0f}s)", file=sys.stderr)
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=None, help="write the markdown report here (default: stdout)")
    args = ap.parse_args(argv)
    text = build_report()
    if args.out:
        with open(args.out, "w") as f:
            f.write(text + "\n")
    else:
        print(text)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

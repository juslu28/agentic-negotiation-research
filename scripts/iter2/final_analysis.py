"""Iteration 2: analysis of the guarded final evaluation (tables, figures, exploratory explanations).

Reads the finished final evaluation (iter2/final2/, read-only; it is never re-run) and the frozen inputs
(iter2/freeze/, iter2/heldout/, iter2/selection/, app/data/strategy_names_v2.json), and writes
  iter2/analysis/final_report.json, iter2/analysis/final_report.md, report/figures/v2/final_*.png.

Pre-specified numbers are copied from the stage files. Everything else is EXPLORATORY and labelled so:
  * contrasts and ratios recomputed from the stage-1 table (paired per held-out opponent, common random
    numbers) with the protocol's own interval code (negotiation.final2 / analysis2, imported read-only);
  * one small behaviour simulation (A* and C* against every held-out member, n = 2,000 per role, public
    seed EXPLORATORY_SEED below, not a sealed seed) for deal rates, agreement rounds, price shares and walks.
Units: shares of the pie (%). H_R opponents are synthetic human-calibrated models, not people.
Run: PYTHONPATH=src python scripts/iter2/final_analysis.py   (about a minute, one process)
"""
from __future__ import annotations

import json
import statistics as st
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

from negotiation import analysis2 as an2  # noqa: E402
from negotiation import final as F1  # noqa: E402
from negotiation import final2 as F  # noqa: E402
from negotiation.e2 import E2  # noqa: E402
from negotiation.engine import END_DEADLINE, END_WALK_BUYER, END_WALK_SELLER, play_matches  # noqa: E402
from negotiation.parametric import decode  # noqa: E402
from negotiation.seeds import derive  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FIN = ROOT / "iter2" / "final2"
OUT = ROOT / "iter2" / "analysis"
FIG = ROOT / "report" / "figures" / "v2"
EXPLORATORY_SEED = 20261216          # public, chosen for this analysis; not one of the sealed seeds
N_SIM = 2000                         # games per role per pairing in the behaviour simulation
STRATA = ("C_R", "L_R", "A_R", "H_R")
SNAME = {"C_R": "common tactics", "L_R": "published agents", "A_R": "AI-written", "H_R": "human-calibrated (synthetic)"}
COL = {"ai": "#257de0", "control": "#f47230", "derived": "#00b894", "other": "#8a8a8a"}
GREY = "#555555"


def load(p):
    return json.loads(Path(p).read_text())


def f1(x, d=1):
    return "–" if x is None else f"{x:.{d}f}"


def ci_s(ci, d=2):
    return f"{ci[0]:.{d}f} to {ci[1]:.{d}f}"


# ---------------------------------------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------------------------------------
S = {k: load(FIN / f"stage{i}_{k}.json") for i, k in enumerate(
    ("primary", "family1", "exploitability", "learning", "population", "sensitivity"), start=1)}
RES = load(FIN / "results.json")
RS = load(ROOT / "iter2" / "freeze" / "ranking_set.json")
ROLES = RS["roles"]
MEM = {m["name"]: m for m in RS["members"]}
NAMES = {s["code_name"]: s["name"] for s in load(ROOT / "app" / "data" / "strategy_names_v2.json")["strategies"]}
MR2 = load(ROOT / "iter2" / "heldout" / "manifest_r2.json")
DESIGN = F.parse_manifest_r2(MR2)[0]
R2MEM = {m["name"]: m for m in MR2["members"]}
T = F.Table(S["primary"]["table"])
RESCORE = {r["name"]: r for r in load(ROOT / "iter2" / "selection" / "rescore.json")["rows"]}
SELECTION = load(ROOT / "iter2" / "selection" / "selection.json")
GLOSS = {g["code_name"]: g["name"] for g in load(ROOT / "app" / "data" / "hagglelab.json")["opponent_glossary"]}
A, C = ROLES["A_star"], ROLES["C_star"]
ABL = set(ROLES["ablations"].values())
MEMBERS = list(MEM)

L_PLAIN = {"hardheaded": "HardHeaded (ANAC 2011 winner; very slow concession)",
           "bram": "BRAM (ANAC 2011; holds its demand, then concedes linearly)",
           "caduceus": "Caduceus (ANAC 2016 winner; vote of expert strategies)",
           "gjerstad_dickhaut": "Gjerstad-Dickhaut belief trader", "agentk": "AgentK (ANAC 2010 winner; adaptive target)",
           "micro": "MiCRO (concedes only when the other side does)",
           "rubinstein-stahl-spe-offerer": "Rubinstein-Stahl equilibrium offerer",
           "win_stay_lose_shift": "Win-stay lose-shift", "iamhaggler2011": "IAMhaggler2011 (forecasts concessions)",
           "atlas3": "Atlas3 (ANAC 2015 winner)", "optimal_stopping": "Optimal-stopping acceptor",
           "zeuthen": "Zeuthen risk strategy"}


def opp_plain(o: str) -> str:
    m = R2MEM[o]
    s, c = m["stratum"], m["cluster"]
    if s == "C_R":
        return f"{GLOSS.get(c, c)} (common tactic, variant {m['variant']})"
    if s == "L_R":
        return f"{L_PLAIN.get(c, c)}, instance {m['variant']}"
    if s == "A_R":
        stem = Path(m["entry"]["path"]).stem.replace(f"{c}_", "").replace("_", " ")
        return f"AI author {c}: '{stem}'"
    return f"human-calibrated model, cell {c}, variant {m['variant']} (synthetic)"


# ---------------------------------------------------------------------------------------------------------
# Per-member numbers
# ---------------------------------------------------------------------------------------------------------
P3 = S["exploitability"]["per_target"]
M1 = S["primary"]["members"]


def U(nm):
    return M1[nm]["U_R2"]


def SADV(nm):
    return RES["S_adv"][nm]


def S2R(nm):
    return 0.5 * U(nm) + 0.5 * SADV(nm)


def row(nm):
    m, p = M1[nm], P3[nm]
    return {"code": nm, "plain": NAMES.get(nm, nm), "class": MEM[nm]["class"], "tier": MEM[nm]["tier"],
            "U_R2": m["U_R2"], "U_stratum": m["U_stratum"], "U_seller": m["u_seller"], "U_buyer": m["u_buyer"],
            "S_adv_i": SADV(nm), "S_adv_ii": RES["S_adv_with_league"][nm], "S_adv_whitebox": p.get("S_adv_whitebox"),
            "X": RES["X"][nm], "S2_R2": S2R(nm), "deal_seller": m["deal_seller"], "deal_buyer": m["deal_buyer"],
            "mean_agreement_round": m["mean_agreement_round"], "consistency": m["consistency"],
            "dev_S2": MEM[nm].get("S2"), "dev_U_F2": MEM[nm].get("U_F2"), "dev_S_adv": MEM[nm].get("S_adv")}


ROWS = sorted((row(nm) for nm in MEMBERS), key=lambda r: -r["S2_R2"])


def frontier(names):
    pts = [(U(n), SADV(n), n) for n in names]
    return sorted(n for u, s, n in pts if not any((u2 >= u and s2 >= s and (u2 > u or s2 > s)) for u2, s2, _ in pts))


# ---------------------------------------------------------------------------------------------------------
# Exploratory contrast helpers (paired per opponent, cluster level, stratum-weighted; protocol interval code)
# ---------------------------------------------------------------------------------------------------------
def lin(coefs: dict, weights=None, key="u", h_variants=None) -> dict:
    w = dict(F.WEIGHTS if weights is None else weights)
    cvs = {nm: F.cv(T, nm, DESIGN, key, h_variants=h_variants) for nm in coefs}
    x = {}
    for s in w:
        if not w[s]:
            continue
        common = set.intersection(*(set(cvs[nm].get(s, {})) for nm in coefs))
        if common:
            x[s] = [sum(c * cvs[nm][s][cl] for nm, c in coefs.items()) for cl in sorted(common)]
    r = an2.stratified_contrast(x, weights=w)
    return {"estimate": r["estimate"], "ci": list(r["ci"]), "se": r["se"], "df": r["df"]}


def lin_mixed(parts: dict, coefs: dict) -> dict:
    """Contrast whose strata use different H variants: parts = {stratum: h_variants or None}, equal weights."""
    x = {}
    for s, hv in parts.items():
        cvs = {nm: F.cv(T, nm, DESIGN, "u", h_variants=hv) for nm in coefs}
        common = set.intersection(*(set(cvs[nm].get(s, {})) for nm in coefs))
        x[s] = [sum(c * cvs[nm][s][cl] for nm, c in coefs.items()) for cl in sorted(common)]
    r = an2.stratified_contrast(x, weights={s: 1 / len(parts) for s in parts})
    return {"estimate": r["estimate"], "ci": list(r["ci"]), "se": r["se"], "df": r["df"]}


def ratio(a, b):
    r = F.ratio_interval(T, a, b, DESIGN)
    return {"numerator": a, "denominator": b, "ratio": r["ratio"], "ci": r["ci"], "shape": r.get("shape")}


def plain(nm):
    return f"{NAMES.get(nm, nm)} (`{nm}`)"


# ---------------------------------------------------------------------------------------------------------
# 4. Behaviour simulation (EXPLORATORY): A* and C* against every R2 member
# ---------------------------------------------------------------------------------------------------------
def simulate(names=(A, C)):
    specs = {nm: F1.build_spec(nm, MEM[nm]["entry"], MEM[nm].get("author") or "ranking-set", ROOT) for nm in names}
    out = {nm: {} for nm in names}
    for j, o in enumerate(T.opponents):
        ospec = F1.build_spec(o, R2MEM[o]["entry"], f"heldout-{R2MEM[o]['stratum']}", ROOT)
        seed = derive(EXPLORATORY_SEED, j)
        for nm, sp in specs.items():
            rec, pays = {}, {}
            for role in ("seller", "buyer"):
                r = (play_matches(sp, ospec, E2, N_SIM, seed, strategy_seeds=(derive(seed, 1), derive(seed, 2)))
                     if role == "seller" else
                     play_matches(ospec, sp, E2, N_SIM, seed, strategy_seeds=(derive(seed, 1), derive(seed, 2))))
                deal, er, et = r.deal[:, 0], r.end_reason[:, 0], r.end_turn[:, 0]
                v, c, p = r.values[:, 0], r.costs[:, 0], r.price[:, 0].astype(float)
                own = (p - c) / (v - c) if role == "seller" else (v - p) / (v - c)
                pay = r.seller_payoff[:, 0] if role == "seller" else r.buyer_payoff[:, 0]
                pays[role] = pay
                walk_self = END_WALK_SELLER if role == "seller" else END_WALK_BUYER
                walk_opp = END_WALK_BUYER if role == "seller" else END_WALK_SELLER
                rec[role] = {
                    "U": float(100 * pay.mean() / F.PIE),
                    "U_se": float(100 * pay.std(ddof=1) / F.PIE / np.sqrt(N_SIM)),
                    "deal": float(deal.mean()),
                    "round": float(((et[deal] - 1) // 2 + 1).mean()) if deal.any() else None,
                    "own_share_of_deal_surplus": float(100 * own[deal].mean()) if deal.any() else None,
                    "walk_self": float((er == walk_self).mean()),
                    "walk_opp": float((er == walk_opp).mean()),
                    # at the final response only the seller moves: a refusal there ends as END_DEADLINE
                    "final_refusal_by_seller": float((er == END_DEADLINE).mean()),
                }
            x = 0.5 * (pays["seller"] + pays["buyer"])           # role-averaged per match (same values in both runs)
            rec["U_role_avg_se"] = float(100 * x.std(ddof=1) / F.PIE / np.sqrt(N_SIM))
            out[nm][o] = rec
    return out


# ---------------------------------------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------------------------------------
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    rep, md = {"format": "iter2-final-report/v1", "unit": "share of the pie (%)",
               "sources": {k: f"iter2/final2/stage{i}_{k}.json" for i, k in enumerate(S, start=1)},
               "exploratory_seed": EXPLORATORY_SEED, "n_sim": N_SIM}, []
    w = md.append
    s1, s2, s3, s4, s5, s6 = (S[k] for k in S)
    pr = s1["primary"]

    w("# Iteration 2: final results (tables first)")
    w("")
    w("Source: the guarded final evaluation (`iter2/final2/`, run once, 2026-12-16). Shares of the pie (%); 50% is an "
      "even split of every deal. **Pre-specified** = copied from the stage files. **EXPLORATORY** = computed here by "
      "`scripts/iter2/final_analysis.py` (paired per held-out opponent with the protocol's interval code, or a small "
      "behaviour simulation on a public seed). H_R opponents are synthetic human-calibrated models, not people. "
      "A\\* = Open Floor (`g02/a5/main1`), C\\* = Computer-Tuned Champion (`c2_control_seed_5_s2_g02_1`), "
      "T\\* = Open Floor, Cheat-Sheet Version (`derived/a_star_distilled`).")
    w("")

    # ---- 1. master table ------------------------------------------------------------------------------
    fr_mine = frontier(MEMBERS)
    rep["master_table"] = ROWS
    rep["frontier"] = {"stage3": s3["frontier"], "recomputed_from_results_json": fr_mine}
    w("## 1. Master table (pre-specified numbers; sorted by held-out S2 = ½U + ½S_adv(i))")
    w("")
    w("U = U(d; R2); C/L/A/H = U per stratum; Sell/Buy = U per role; S_adv (i) common attackers, (ii) with league "
      "attackers; WB = white-box attacker (reported separately); X = U − S_adv(i); Deal S/B = deal rate as "
      "seller/buyer (opponent-weighted). Tier 1 pocket rule, 2 cheat sheet, 3 needs a computer.")
    w("")
    w("| # | Strategy (code) | class | tier | S2 | U | C | L | A | H | Sell | Buy | S_adv(i) | (ii) | WB | X | Deal S/B |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for i, r in enumerate(ROWS, 1):
        us = r["U_stratum"]
        w(f"| {i} | {r['plain']} (`{r['code']}`) | {r['class']} | {r['tier']} | {f1(r['S2_R2'])} | {f1(r['U_R2'])} | "
          f"{f1(us['C_R'])} | {f1(us['L_R'])} | {f1(us['A_R'])} | {f1(us['H_R'])} | {f1(r['U_seller'])} | "
          f"{f1(r['U_buyer'])} | {f1(r['S_adv_i'])} | {f1(r['S_adv_ii'])} | {f1(r['S_adv_whitebox'])} | {f1(r['X'])} | "
          f"{r['deal_seller']:.2f}/{r['deal_buyer']:.2f} |")
    w("")
    w(f"Frontier of (U, S_adv(i)) (stage 3): {', '.join(plain(n) for n in s3['frontier'])}; recomputed from "
      f"`results.json`: {', '.join(fr_mine)} (agrees). Figure: `report/figures/v2/final_frontier.png`.")
    w("")
    fig_frontier(fr_mine)

    # ---- 2. pre-specified results restated ----------------------------------------------------------
    dec = RES["verdict"]
    tp = s2["ten_percent_rule"]
    w("## 2. Pre-specified results, restated from the stage files")
    w("")
    w("| Result | Estimate | 95% CI | Verdict / label | What it means |")
    w("|---|---|---|---|---|")
    w(f"| Primary Δ = U(A\\*) − U(C\\*) | {pr['estimate']:.2f} | {ci_s(pr['ci'])} | {dec['label']} (m = 3.0; "
      f"projected P(no meaningful advantage given Δ = 0) = {dec['p_no_meaningful_advantage_at_0']}) | The AI pick earned "
      "less than the search pick; the whole interval is below 0. |")
    for c in s2["holm"]["contrasts"]:
        w(f"| A\\* − {NAMES.get(c['name'], c['name'])} ({c['class']}, Holm) | {c['estimate']:.2f} | {ci_s(c['ci'])} | "
          f"{c['conclusion']} (adj. p = {c['p_adjusted']:.3g}) | "
          + {"no conclusion": "No detectable difference.", }.get(c["conclusion"], "Direction established at the family level.") + " |")
    l10 = tp["L10"]
    w(f"| 10% rule: r = U(A\\*)/U(T\\*) − 1 | {100 * tp['ratio']['ratio']:.1f}% | {100 * tp['ratio']['ci'][0]:.1f}% to "
      f"{100 * tp['ratio']['ci'][1]:.1f}% | {tp['label']} (descriptive; L10 = {l10['estimate']:.2f}, CI {ci_s(l10['ci'])}) "
      "| A\\* is itself tier 2, so the rule does not apply; it adds 2% over its own cheat sheet. |")
    dh = s6["delta_without_H"]
    w(f"| Δ without H (C, L, A at 1/3) | {dh['estimate']:.2f} | {ci_s(dh['ci'])} | {dh['label']} | The deficit is not only "
      "the H stratum. |")
    w("")
    w("Stage 6 (descriptive, unadjusted, no verdicts):")
    w("")
    w("| Analysis | Estimate | 95% CI / range | What it means |")
    w("|---|---|---|---|")
    b = s6["bootstrap"]
    w(f"| Cluster bootstrap (10,000) | {b['mean']:.2f} | {ci_s(b['ci'])} | Same as the t interval. |")
    for s in STRATA:
        lo = s6["leave_one_cluster_out"][s]
        w(f"| Leave one {s} cluster out | – | {lo['min']:.2f} to {lo['max']:.2f} | No single cluster carries Δ. |")
    d = s6["dirichlet"]
    w(f"| Dirichlet reweighting (1,000) | {d['mean']:.2f} | P(A\\* above C\\*) = {d['p_above']} | Holds under any cluster weights drawn. |")
    for s in STRATA:
        x = s6["per_stratum"][s]
        w(f"| Δ in {s} ({SNAME[s]}) | {x['estimate']:.2f} | {ci_s(x['ci'])} | " +
          ("Interval includes 0." if x["ci"][0] < 0 < x["ci"][1] else "A\\* lower.") + " |")
    for r_, x in s6["per_role"].items():
        w(f"| Δ as {r_} | {x['estimate']:.2f} | {ci_s(x['ci'])} | " +
          ("The gap is in the seller role." if r_ == "seller" else "No gap as buyer.") + " |")
    for v, x in s6["per_H_variant"].items():
        w(f"| Δ in H_R, variant {v} | {x['estimate']:.2f} | {ci_s(x['ci'])} | " +
          {"A": "In-model refit.", "B": "In-model refit.", "K": "Out-of-model variant: largest gap."}[v] + " |")
    dc = s6["delta_clean"]
    w(f"| Δ_clean (L ∪ K, ½ each) | {dc['estimate']:.2f} | {ci_s(dc['ci'])} | Unseen designs only: larger gap. |")
    ml = s6["method_level"]
    w(f"| Method level: A\\* − each control seed's winner (5 seeds) | mean {ml['centre']:.2f} (median {ml['median']:.2f}, "
      f"range {ml['min']:.2f} to {ml['max']:.2f}) | {ci_s(ml['ci'])} (for the mean) | A\\* is below every seed's winner; "
      "league run-to-run variance not estimable. |")
    isl = s6["islands"]
    w(f"| Island champions A\\*_I − A\\*_II | {isl['estimate']:.2f} | {ci_s(isl['ci'])} | The other island's champion "
      "(Decoy Gate) did better than A\\*. |")
    for k, x in s6["derivatives"].items():
        w(f"| A\\* − {NAMES.get(x['name'], x['name'])} | {x['A_star_minus']:.2f} | {ci_s(x['ci'])} | ratio "
          f"{100 * x['ratio']['ratio']:.1f}% ({100 * x['ratio']['ci'][0]:.1f}% to {100 * x['ratio']['ci'][1]:.1f}%) |")
    w(f"| Carried-by flags | – | – | {s6['carried_by']['reason']} |")
    # pre-specified but not in the stage files: Δ_unseen and top-U(F2) entries (computed here, EXPLORATORY)
    du = lin_mixed({"L_R": None, "A_R": None, "H_R": ["K"]}, {A: 1, C: -1})
    ai_top = max((r for r in RESCORE.values() if r["class"] == "ai"), key=lambda r: r["U"])["name"]
    nai_top = max((r for r in RESCORE.values() if r["class"] != "ai" and r["name"] in MEM), key=lambda r: r["U"])["name"]
    nai_top_all = max((r for r in RESCORE.values() if r["class"] != "ai"), key=lambda r: r["U"])["name"]
    dtop = lin({ai_top: 1, nai_top: -1}) if ai_top in MEM and nai_top in MEM else None
    rep["missing_prespecified_computed_here"] = {"delta_unseen_L_A_K": du, "top_U_F2": {
        "ai": ai_top, "non_ai": nai_top, "non_ai_all_candidates": nai_top_all, "delta": dtop}}
    w(f"| Δ_unseen (L, A, K at 1/3) — EXPLORATORY: pre-specified in §6.6 but absent from stage 6; computed here | "
      f"{du['estimate']:.2f} | {ci_s(du['ci'])} | Unseen designs: A\\* lower. |")
    if dtop:
        w(f"| Δ between the top-U(F2) entries of each arm ({NAMES[ai_top]} − {NAMES[nai_top]}) — EXPLORATORY, same "
          f"reason | {dtop['estimate']:.2f} | {ci_s(dtop['ci'])} | The surplus-only reading of 'strongest' gives a "
          "smaller gap. |")
    w("")

    # ---- 3. 10% rule across the ranking set --------------------------------------------------------
    w("## 3. The owner's 10% rule across the whole ranking set (EXPLORATORY)")
    w("")
    pool = [n for n in MEMBERS if n != "never_trade"]
    best = {}
    for tier in (1, 2, 3):
        for incl in (True, False):
            cand = [n for n in pool if MEM[n]["tier"] == tier and (incl or n not in ABL)]
            if cand:
                best[(tier, incl)] = {"by_U": max(cand, key=U), "by_S2": max(cand, key=S2R)}
    top_u, top_s2 = max(pool, key=U), max(pool, key=S2R)
    w("| Tier | Best by U (U; S_adv) | Best by held-out S2 (S2) | same, ablations excluded (by U / by S2) |")
    w("|---|---|---|---|")
    for tier in (1, 2, 3):
        bi, bx = best[(tier, True)], best.get((tier, False), best[(tier, True)])
        w(f"| {tier} | {plain(bi['by_U'])} ({f1(U(bi['by_U']))}; {f1(SADV(bi['by_U']))}) | {plain(bi['by_S2'])} "
          f"({f1(S2R(bi['by_S2']))}) | {NAMES[bx['by_U']]} ({f1(U(bx['by_U']))}) / {NAMES[bx['by_S2']]} ({f1(S2R(bx['by_S2']))}) |")
    w("")
    ratios = []
    for num in dict.fromkeys([top_u, top_s2]):
        for tier in (1, 2):
            for incl in (True, False):
                for den in (best[(tier, incl)]["by_U"], best[(tier, incl)]["by_S2"]):
                    if den != num and all(x["numerator"] != num or x["denominator"] != den for x in ratios):
                        ratios.append({**ratio(num, den), "tier": tier})
    rep["ten_percent_descriptive"] = {"best": {f"tier{t}_{'with' if i else 'without'}_ablations": v
                                               for (t, i), v in best.items()}, "overall_best_by_U": top_u,
                                      "overall_best_by_S2": top_s2, "ratios": ratios}
    w(f"Overall best by U: {plain(top_u)} (U {f1(U(top_u))}); by held-out S2: {plain(top_s2)} (S2 {f1(S2R(top_s2))}). "
      "U ratio − 1 (Fieller-type 95% interval, paired per opponent, unadjusted):")
    w("")
    w("| Numerator | Denominator (tier) | U ratio − 1 | 95% CI | under 10%? |")
    w("|---|---|---|---|---|")
    for x in ratios:
        w(f"| {NAMES[x['numerator']]} | {NAMES[x['denominator']]} ({x['tier']}) | {100 * x['ratio']:.1f}% | "
          f"{100 * x['ci'][0]:.1f}% to {100 * x['ci'][1]:.1f}% | "
          + ("yes, whole interval" if x["ci"][1] < 0.10 else "no, whole interval above" if x["ci"][0] > 0.10 else "unclear") + " |")
    w("")
    t2 = best[(2, False)]["by_S2"]
    t2u = best[(2, False)]["by_U"]
    rc = next(x for x in ratios if x["numerator"] == top_u and x["denominator"] == t2u)
    rs2 = next(x for x in ratios if x["numerator"] == top_u and x["denominator"] == t2)
    t1 = best[(1, True)]["by_U"]
    r1_ = next(x for x in ratios if x["numerator"] == top_u and x["denominator"] == t1)
    rep["ten_percent_descriptive"]["plain_answer"] = {"tier2_by_U": t2u, "tier2_by_S2": t2, "tier1": t1}
    w(f"**Plainly.** On surplus alone the rule points to a tier-2 cheat-sheet strategy rather than C\\* (tier 3): C\\* "
      f"earns {100 * rc['ratio']:.1f}% more than the best non-ablation tier-2 strategy by U, {NAMES[t2u]} (95% CI "
      f"{100 * rc['ci'][0]:.1f}% to {100 * rc['ci'][1]:.1f}%), and {100 * rs2['ratio']:.1f}% more than {NAMES[t2]} "
      f"({100 * rs2['ci'][0]:.1f}% to {100 * rs2['ci'][1]:.1f}%), both point estimates below 10%"
      + (f" (the {NAMES[t2]} interval reaches {100 * rs2['ci'][1]:.1f}%, so a gap slightly above 10% is not excluded)"
         if rs2['ci'][1] >= 0.10 else "") + ". 'All else equal' does not hold for "
      f"{NAMES[t2u]}: its S_adv is {f1(SADV(t2u))} against C\\*'s {f1(SADV(C))}. The tier-2 strategy with the best "
      f"held-out balance is {plain(t2)} (U {f1(U(t2))}, S_adv {f1(SADV(t2))}), so a person following the rule would use "
      f"{NAMES[t2]} (with that caveat); the cost against C\\* is about {U(C) - U(t2):.1f} points of U and {SADV(C) - SADV(t2):.1f} of S_adv. "
      f"The tier-2 ablation 'Open Floor, Lenient Final Answer' has U {f1(U(ROLES['ablations']['Htheory']))} but S_adv "
      f"{f1(SADV(ROLES['ablations']['Htheory']))}. Against the best tier-1 pocket rule ({NAMES[t1]}) C\\* earns "
      f"{100 * r1_['ratio']:.1f}% more (CI {100 * r1_['ci'][0]:.1f}% to {100 * r1_['ci'][1]:.1f}%): the point estimate is "
      "above 10% but the interval includes 10%. This ranks strategies in hindsight on R2 and is descriptive.")
    w("")

    # ---- 4. why A* lost -----------------------------------------------------------------------------
    w("## 4. Why A\\* lost, by opponent group (EXPLORATORY)")
    w("")
    ua, uc = T.u(A), T.u(C)
    uas, ucs, uab, ucb = T.u(A, "u_seller"), T.u(C, "u_seller"), T.u(A, "u_buyer"), T.u(C, "u_buyer")
    per_opp = [{"opponent": o, "stratum": R2MEM[o]["stratum"], "cluster": R2MEM[o]["cluster"], "plain": opp_plain(o),
                "delta": ua[o] - uc[o], "delta_seller": uas[o] - ucs[o], "delta_buyer": uab[o] - ucb[o],
                "U_A": ua[o], "U_C": uc[o]} for o in T.opponents]
    rep["why_A_lost"] = {"per_opponent": per_opp}
    w("Per held-out member Δ = U(A\\*) − U(C\\*) from the stage-1 table (n = 20,000 per role, common random numbers); "
      "all 124 rows are in `final_report.json` (`why_A_lost.per_opponent`). Unweighted means of member-level Δ by "
      "stratum and role:")
    w("")
    w("| Stratum | members | mean Δ | mean Δ as seller | mean Δ as buyer | members with Δ < 0 |")
    w("|---|---|---|---|---|---|")
    for s in STRATA:
        xs = [r for r in per_opp if r["stratum"] == s]
        w(f"| {s} | {len(xs)} | {np.mean([r['delta'] for r in xs]):.2f} | {np.mean([r['delta_seller'] for r in xs]):.2f} | "
          f"{np.mean([r['delta_buyer'] for r in xs]):.2f} | {sum(r['delta'] < 0 for r in xs)} |")
    w("")
    hrows = [r for r in per_opp if r["stratum"] == "H_R"]
    by_var = {v: [r for r in hrows if r["opponent"].endswith("-" + v)] for v in "ABK"}
    w("H_R by variant (12 cells each): " + "; ".join(
        f"{v}: Δ {np.mean([r['delta'] for r in xs]):.1f} (seller {np.mean([r['delta_seller'] for r in xs]):.1f}, buyer "
        f"{np.mean([r['delta_buyer'] for r in xs]):.1f}), range {min(r['delta'] for r in xs):.1f} to {max(r['delta'] for r in xs):.1f}"
        for v, xs in by_var.items()) + ". The gap is spread evenly over all 12 cells (cell SD of Δ "
      f"{s1['primary']['strata']['H_R']['sd']:.2f}); no single H opponent drives it.")
    w("")
    worst5 = sorted(per_opp, key=lambda r: r["delta"])[:5]
    worst5_non_h = sorted((r for r in per_opp if r["stratum"] != "H_R"), key=lambda r: r["delta"])[:5]
    sim = simulate()
    rep["why_A_lost"]["simulation"] = sim
    focus = [r["opponent"] for r in worst5_non_h] + [r["opponent"] for r in worst5 if r["stratum"] == "H_R"][:2]

    def agg(nm, opps, role, k):
        vals = [sim[nm][o][role][k] for o in opps if sim[nm][o][role][k] is not None]
        return float(np.mean(vals)) if vals else None
    hopps = [r["opponent"] for r in hrows]
    groups = {"H_R (all 36)": hopps, **{f"H_R variant {v}": [r["opponent"] for r in xs] for v, xs in by_var.items()},
              "C_R": [o for o in T.opponents if o.startswith("cr-")], "L_R": [o for o in T.opponents if o.startswith("lr2-")],
              "A_R": [o for o in T.opponents if o.startswith("ar-")]}
    beh = {g: {nm: {role: {k: agg(nm, os_, role, k) for k in ("U", "deal", "round", "own_share_of_deal_surplus",
                                                              "walk_self", "walk_opp", "final_refusal_by_seller")}
                    for role in ("seller", "buyer")} for nm in (A, C)} for g, os_ in groups.items()}
    rep["why_A_lost"]["behaviour_by_group"] = beh
    w(f"Behaviour (simulation, n = {N_SIM:,} per role per pairing, public seed {EXPLORATORY_SEED}; unweighted means over "
      "members). Deal = deal rate; Rnd = mean agreement round; Cut = own share of the deal's surplus (v − c) in deals, %; "
      "OppWalk = opponent walks before the deadline; Refuse = the seller refuses at the final response (for A\\*/C\\* "
      "as seller this is their own refusal).")
    w("")
    w("| Group | Role | A\\*: U | Deal | Rnd | Cut | OppWalk | Refuse | C\\*: U | Deal | Rnd | Cut | OppWalk | Refuse |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for g in groups:
        for role in ("seller", "buyer"):
            a_, c_ = beh[g][A][role], beh[g][C][role]
            w(f"| {g} | {role} | " + " | ".join(
                f"{f1(x['U'])} | {x['deal']:.2f} | {f1(x['round'], 2)} | {f1(x['own_share_of_deal_surplus'])} | "
                f"{x['walk_opp']:.2f} | {x['final_refusal_by_seller']:.2f}" for x in (a_, c_)) + " |")
    w("")
    w("Five non-H members with the largest gaps, plus the two H members with the largest gaps:")
    w("")
    w("| Opponent | Δ | Δ sell | Δ buy | A\\* sell: deal / cut / opp walk / refuse | C\\* sell: deal / cut / refuse |")
    w("|---|---|---|---|---|---|")
    for o in focus:
        r = next(x for x in per_opp if x["opponent"] == o)
        sa, sc = sim[A][o]["seller"], sim[C][o]["seller"]
        w(f"| {r['plain']} (`{o}`) | {r['delta']:.1f} | {r['delta_seller']:.1f} | {r['delta_buyer']:.1f} | "
          f"{sa['deal']:.2f} / {f1(sa['own_share_of_deal_surplus'])} / {sa['walk_opp']:.2f} / {sa['final_refusal_by_seller']:.2f} | "
          f"{sc['deal']:.2f} / {f1(sc['own_share_of_deal_surplus'])} / {sc['final_refusal_by_seller']:.2f} |")
    w("")
    # sanity check of the simulation against the stage-1 table
    dev = [abs(0.5 * (sim[nm][o]["seller"]["U"] + sim[nm][o]["buyer"]["U"]) - T.u(nm)[o]) for nm in (A, C) for o in T.opponents]
    zs = [abs(0.5 * (sim[nm][o]["seller"]["U"] + sim[nm][o]["buyer"]["U"]) - T.u(nm)[o])
          / (sim[nm][o]["U_role_avg_se"] or 1.0)
          for nm in (A, C) for o in T.opponents]
    rep["why_A_lost"]["simulation_check_max_abs_diff_vs_stage1"] = float(max(dev))
    rep["why_A_lost"]["simulation_check_mean_abs_diff_vs_stage1"] = float(np.mean(dev))
    rep["why_A_lost"]["simulation_check_z"] = {"max": float(max(zs)), "share_above_2": float(np.mean(np.array(zs) > 2)),
                                              "share_above_3": float(np.mean(np.array(zs) > 3))}
    # C* parameters in plain words, and the two strategies' final-response thresholds over E2's cost prior
    p = decode(MEM[C]["entry"]["theta"])
    grid = np.arange(0.5, 100, 1.0)
    cc, vv = np.meshgrid(grid, grid, indexing="ij")
    mask = cc < vv                                       # the seller holds the lower of two distinct points
    cs = cc[mask]
    a_floor = np.maximum(np.ceil(cs + 0.37 * (100 - cs) - 1e-9), np.ceil(cs))
    c_final = np.ceil(cs) + max(p.final_margin, p.final_commit * p.shade)
    mech = {"C_star_params": {k: float(getattr(p, k)) for k in ("opening", "psi", "shade", "reciprocity", "split_pull",
                                                                  "accept_tol", "final_margin", "final_commit", "walk_time",
                                                                  "walk_gap", "end_mode")},
            "mean_seller_cost": float(cs.mean()), "A_final_floor_minus_cost_mean": float((a_floor - cs).mean()),
            "C_final_threshold_minus_cost_approx": float(max(p.final_margin, p.final_commit * p.shade)),
            "A_ask_minus_cost_mean": float((np.minimum(a_floor + 30, 100) - cs).mean())}
    rep["why_A_lost"]["mechanism"] = mech
    gH = beh["H_R (all 36)"]
    zz = rep["why_A_lost"]["simulation_check_z"]
    w(f"Simulation check: role-averaged U from the simulation differs from the stage-1 table by {np.mean(dev):.2f} points "
      f"on average (max {max(dev):.2f}); in units of the simulation's own standard error the differences exceed 2 SE in "
      f"{100 * zz['share_above_2']:.0f}% and 3 SE in {100 * zz['share_above_3']:.0f}% of the 248 pairings (max "
      f"{zz['max']:.1f} SE; the stage-1 table's own small error is ignored), roughly what sampling noise at n = 2,000 gives. "
      "The simulation is used for behaviour only; U claims come from the stage files.")
    w("")
    w("**Mechanism (plain words).** A\\* as seller asks its floor + 30 at every turn, which is on average "
      f"{mech['A_ask_minus_cost_mean']:.1f} points above its cost, and at the end accepts only bids at least "
      f"{mech['A_final_floor_minus_cost_mean']:.1f} points above cost (averages over E2's cost prior). C\\* (a 26-number "
      f"search result) opens near the top price, concedes very late (concession exponent {p.psi:.3f}) toward a target "
      f"{p.shade:.1f} points from its own limit, moves {100 * p.split_pull:.0f}% of the way to the midpoint and returns "
      f"{p.reciprocity:.2f} points per point the other side concedes, accepts any offer within {p.accept_tol:.1f} points of "
      f"its next own offer, and at the seller's final response accepts any bid about {mech['C_final_threshold_minus_cost_approx']:.1f} "
      "points above cost; it practically never walks (it walks only if a late offer is worse than its limit by more than "
      f"{p.walk_gap:.0f} points). Against the synthetic human-calibrated models the difference shows as deals: as seller "
      f"A\\* closes {gH[A]['seller']['deal']:.2f} of games against C\\*'s {gH[C]['seller']['deal']:.2f}; the models walk away "
      f"before the deadline in {gH[A]['seller']['walk_opp']:.2f} of A\\*'s selling games (C\\*: {gH[C]['seller']['walk_opp']:.2f}), "
      f"and A\\* refuses the last bid in {gH[A]['seller']['final_refusal_by_seller']:.2f}. As buyer A\\*'s fixed 25% bids "
      f"close {gH[A]['buyer']['deal']:.2f} of games against C\\*'s {gH[C]['buyer']['deal']:.2f}. Higher cuts in A\\*'s deals do "
      "not make up for the lost deals. Changing only A\\*'s final answer as seller (ablation 'Lenient Final Answer': accept "
      f"any profitable last bid) raises U by {-s6['derivatives']['ablation:Htheory']['A_star_minus']:.1f} points to "
      f"{U(ROLES['ablations']['Htheory']):.1f}, against C\\*'s {U(C):.1f} (section 10), at a cost in S_adv (44.9 to 39.0). "
      "This compares two separate contrasts; it is not a decomposition of Δ.")
    w("")
    fig_deltas(per_opp)

    # ---- 5. hardest opponents --------------------------------------------------------------------------
    w("## 5. Hardest held-out opponents (EXPLORATORY; owner's question)")
    w("")
    core = [n for n in MEMBERS if n != "never_trade" and n not in ABL]
    hard = []
    for o in T.opponents:
        vals = {n: T.u(n)[o] for n in core}
        bn = max(vals, key=vals.get)
        hard.append({"opponent": o, "plain": opp_plain(o), "stratum": R2MEM[o]["stratum"],
                     "median": float(st.median(vals.values())), "best": vals[bn], "best_member": bn,
                     "A_star": vals[A], "C_star": vals[C]})
    hard.sort(key=lambda r: r["median"])
    rep["hardest_opponents"] = {"members_used": core, "per_opponent": hard,
                                "stage5_lowest_median": s5["lowest_median_R2_opponents"]}
    w(f"Across the {len(core)} ranking-set members other than Never Trade and the three ablations (all 124 rows in the JSON):")
    w("")
    w("| # | Opponent | median U | best U (by whom) | A\\* | C\\* |")
    w("|---|---|---|---|---|---|")
    for i, r in enumerate(hard[:10], 1):
        w(f"| {i} | {r['plain']} (`{r['opponent']}`) | {r['median']:.1f} | {r['best']:.1f} ({NAMES[r['best_member']]}) | "
          f"{r['A_star']:.1f} | {r['C_star']:.1f} |")
    w("")
    st5 = [x["opponent"] for x in s5["lowest_median_R2_opponents"]]
    mine5 = [r["opponent"] for r in hard[:5]]
    same5 = ("the same top 5 in the same order" if st5[:5] == mine5 else
             "the same top 5 in a different order" if set(st5[:5]) == set(mine5) else "a different top 5")
    n_pub = sum(R2MEM[o]["stratum"] == "L_R" for o in st5[:10])
    n_pub_mine = sum(r["stratum"] == "L_R" for r in hard[:10])
    num = {6: "Six", 7: "Seven", 8: "Eight", 9: "Nine", 10: "Ten"}
    w(f"Stage 5's pre-specified list (median over all 26 members) has {same5}: {', '.join(st5[:5])}. "
      f"{num.get(n_pub, n_pub)} of its ten hardest are published agents ({n_pub_mine} of the ten above); the ones nearly "
      "everybody struggles against are AgentK (median below 1%) and HardHeaded. Per-stratum mean U by class (unweighted "
      "over class members):")
    w("")
    w("| Class | members | C_R | L_R | A_R | H_R |")
    w("|---|---|---|---|---|---|")
    cls_tab = {}
    for k in ("ai", "control", "pocket", "theory", "published", "tactics", "derived"):
        ns = [n for n in core if MEM[n]["class"] == k]
        if ns:
            cls_tab[k] = {s: float(np.mean([M1[n]["U_stratum"][s] for n in ns])) for s in STRATA}
            w(f"| {k} | {len(ns)} | " + " | ".join(f"{cls_tab[k][s]:.1f}" for s in STRATA) + " |")
    rep["hardest_opponents"]["class_stratum_means"] = cls_tab
    w("")

    # ---- 6. variation vs exploitability ----------------------------------------------------------
    w("## 6. Does variation across opponent groups relate to exploitability? (EXPLORATORY)")
    w("")
    vrows = {}
    for n in MEMBERS:
        us = [M1[n]["U_stratum"][s] for s in STRATA]
        uo = [T.u(n)[o] for o in T.opponents]
        vrows[n] = {"stratum_range": max(us) - min(us), "stratum_sd": float(np.std(us, ddof=1)),
                    "opponent_sd": float(np.std(uo, ddof=1)), "worst_stratum": min(us), "S_adv": SADV(n), "X": RES["X"][n],
                    "U": U(n)}

    def sp(ns, a_, b_):
        r = spearmanr([vrows[n][a_] for n in ns], [vrows[n][b_] for n in ns])
        return float(r.statistic)
    sets = {"all 26": MEMBERS, "22 (no Never Trade, no ablations)": core}
    pairs = [("stratum_range", "S_adv"), ("stratum_range", "X"), ("stratum_sd", "S_adv"), ("opponent_sd", "S_adv"),
             ("opponent_sd", "X"), ("worst_stratum", "S_adv"), ("worst_stratum", "X"), ("U", "S_adv")]
    corr = {k: {f"{a_}~{b_}": sp(ns, a_, b_) for a_, b_ in pairs} for k, ns in sets.items()}
    rep["variation_vs_exploitability"] = {"rows": vrows, "spearman": corr, "stage5": s5["variation_vs_exploitability"]["spearman"]}
    w("Spearman rank correlations across ranking-set members (descriptive; members are not independent: several are "
      "versions of one strategy). Stage 5 (pre-specified, all 26): range~S_adv "
      f"{s5['variation_vs_exploitability']['spearman']['range_vs_S_adv']:.2f}, range~X "
      f"{s5['variation_vs_exploitability']['spearman']['range_vs_X']:.2f}, SD~S_adv "
      f"{s5['variation_vs_exploitability']['spearman']['sd_vs_S_adv']:.2f}, SD~X {s5['variation_vs_exploitability']['spearman']['sd_vs_X']:.2f}.")
    w("")
    w("| Pair | " + " | ".join(sets) + " |")
    w("|---|---|---|")
    for a_, b_ in pairs:
        w(f"| {a_} ~ {b_} | " + " | ".join(f"{corr[k][f'{a_}~{b_}']:.2f}" for k in sets) + " |")
    w("")
    w("Reading: for 22–26 independent items the two-sided 5% threshold is about |ρ| = 0.4, and these members are "
      "related, so none of these correlations is evidence of an association; the signs do not suggest that "
      "strategies with uneven results across groups are the more exploitable ones. "
      f"'worst_stratum' (the U in a member's weakest group: L_R for {sum(min(M1[n]['U_stratum'], key=M1[n]['U_stratum'].get) == 'L_R' for n in core)} "
      f"of the 22, A_R for the rest) ~ S_adv answers "
      "'are strategies that are weak against one group the exploitable ones?' Figure: `final_variation.png`.")
    w("")
    fig_variation(vrows, core)

    # ---- 7. population ---------------------------------------------------------------------------
    w("## 7. Population: the six league agents' bests against the five control seeds' winners")
    w("")
    ag = list(ROLES["agent_best"].values())
    cw = list(ROLES["control_winners"].values())
    w("| Group | Strategy | U | S_adv(i) | S2 (held-out) |")
    w("|---|---|---|---|---|")
    for g, ns in (("AI agent best", ag), ("control seed winner", cw)):
        for n in sorted(ns, key=lambda n: -U(n)):
            w(f"| {g} | {plain(n)}{' = C*' if n == C else ''} | {f1(U(n))} | {f1(SADV(n))} | {f1(S2R(n))} |")
    w("")
    diffU = lin({**{n: 1 / len(ag) for n in ag}, **{n: -1 / len(cw) for n in cw}})
    others = [n for n in cw if n != C]
    pop = {"agents": ag, "controls": cw, "median_U": {"agents": st.median(U(n) for n in ag), "controls": st.median(U(n) for n in cw)},
           "median_S_adv": {"agents": st.median(SADV(n) for n in ag), "controls": st.median(SADV(n) for n in cw)},
           "mean_U_agents_minus_controls": diffU,
           "other_four_controls_U_range": [min(U(n) for n in others), max(U(n) for n in others)],
           "other_four_controls_S_adv_range": [min(SADV(n) for n in others), max(SADV(n) for n in others)],
           "agents_U_range": [min(U(n) for n in ag), max(U(n) for n in ag)],
           "agents_S_adv_range": [min(SADV(n) for n in ag), max(SADV(n) for n in ag)],
           "stage5_nash": s5["nash"]["equilibria"], "stage5_replicator_end": s5["replicator"]["end_state"],
           "stage5_basins": s5["basins"], "stage5_nash_averaging_mixture": s5["nash_averaging"]["mixture"]}
    rep["population"] = pop
    w(f"Fact pattern: C\\* is one of five control seeds. The other four control winners have U {pop['other_four_controls_U_range'][0]:.1f} "
      f"to {pop['other_four_controls_U_range'][1]:.1f} and S_adv {pop['other_four_controls_S_adv_range'][0]:.1f} to "
      f"{pop['other_four_controls_S_adv_range'][1]:.1f}; the six agents' bests have U {pop['agents_U_range'][0]:.1f} to "
      f"{pop['agents_U_range'][1]:.1f} and S_adv {pop['agents_S_adv_range'][0]:.1f} to {pop['agents_S_adv_range'][1]:.1f}. "
      f"Medians: U {pop['median_U']['agents']:.1f} (agents) vs {pop['median_U']['controls']:.1f} (controls); S_adv "
      f"{pop['median_S_adv']['agents']:.1f} vs {pop['median_S_adv']['controls']:.1f}. So on surplus the control seeds' "
      "winners are higher, and on exploitability the agents' bests are more robust than four of the five control "
      "winners; C\\* is the exception that is high on both. EXPLORATORY: mean U(agents' bests) − mean U(control "
      f"winners) = {diffU['estimate']:.2f} (95% CI {ci_s(diffU['ci'])}, paired per opponent; conditional on these 11 "
      "strategies). Pre-specified stage-5 statistics: the method-level interval is in section 2; the head-to-head "
      f"meta-game's symmetric Nash equilibrium is pure '{NAMES[next(iter(s5['nash']['equilibria'][0]['mixture']))]}' "
      f"(payoff {s5['nash']['equilibria'][0]['payoff']:.1f}); replicator dynamics end there from "
      f"{100 * s5['basins'][0]['share']:.1f}% of starts (the rest at Tit-for-Tat); Nash averaging's maximum-entropy "
      f"mixture is {', '.join(f'{NAMES[k]} {v:.2f}' for k, v in s5['nash_averaging']['mixture'].items())} (not unique). "
      "Head-to-head shares are among ranking-set members only, not against R2. Figure: `final_population.png`.")
    w("")
    fig_population(ag, cw)

    # ---- 8. transfer ------------------------------------------------------------------------------
    w("## 8. Development-to-held-out transfer (EXPLORATORY; selection read in hindsight)")
    w("")
    tr = []
    for n in MEMBERS:
        if n == "never_trade":
            continue
        dv = RESCORE.get(n, {})
        tr.append({"code": n, "dev_U_F2": MEM[n]["U_F2"], "dev_S2": MEM[n]["S2"], "U_R2": U(n), "S2_R2": S2R(n),
                   "dev_S_adv": MEM[n]["S_adv"], "S_adv_R2": SADV(n), "drop_U": U(n) - MEM[n]["U_F2"],
                   "dev_per_stratum": dv.get("per_stratum")})
    tr.sort(key=lambda r: r["drop_U"])
    ns_t = [r["code"] for r in tr]
    rho_u = float(spearmanr([r["dev_U_F2"] for r in tr], [r["U_R2"] for r in tr]).statistic)
    rho_s2 = float(spearmanr([r["dev_S2"] for r in tr], [r["S2_R2"] for r in tr]).statistic)
    rho_sa = float(spearmanr([r["dev_S_adv"] for r in tr], [r["S_adv_R2"] for r in tr]).statistic)
    trc = [r for r in tr if r["code"] in core]
    rho_u_core = float(spearmanr([r["dev_U_F2"] for r in trc], [r["U_R2"] for r in trc]).statistic)
    rho_s2_core = float(spearmanr([r["dev_S2"] for r in trc], [r["S2_R2"] for r in trc]).statistic)
    rep["transfer"] = {"rows": tr, "spearman": {"U": rho_u, "S2": rho_s2, "S_adv": rho_sa, "U_core22": rho_u_core,
                                                 "S2_core22": rho_s2_core}}
    w("Development numbers: U(F2) and S2 on 𝒜_final from the selection rescore (`iter2/selection/rescore.json`, "
      "recorded in `ranking_set.json`); held-out: U(R2) and S2 = ½U(R2) + ½S_adv(i).")
    w("")
    w("| Strategy | U(F2) | U(R2) | drop | dev S2 | held-out S2 | dev S_adv | held-out S_adv(i) | F2 C/L/A/H |")
    w("|---|---|---|---|---|---|---|---|---|")
    for r in tr:
        ps = r["dev_per_stratum"]
        w(f"| {plain(r['code'])} | {f1(r['dev_U_F2'])} | {f1(r['U_R2'])} | {r['drop_U']:+.1f} | {f1(r['dev_S2'])} | "
          f"{f1(r['S2_R2'])} | {f1(r['dev_S_adv'])} | {f1(r['S_adv_R2'])} | "
          + ("/".join(f"{ps[k]:.0f}" for k in "CLAH") if ps else "–") + " |")
    w("")
    w(f"Spearman (25 members, Never Trade excluded): U(F2)~U(R2) {rho_u:.2f}; dev S2~held-out S2 {rho_s2:.2f}; "
      f"dev S_adv~held-out S_adv {rho_sa:.2f}. Without the ablations (22): U {rho_u_core:.2f}, S2 {rho_s2_core:.2f}.")
    w("")
    sel = SELECTION["pools"]
    ai_rs = [n for n in core if MEM[n]["class"] == "ai"]
    best_ai_r2 = max(ai_rs, key=S2R)
    best_ai_u = max(ai_rs, key=U)
    aI = ROLES["island_champions"]["I"]
    w(f"Hindsight (labelled so): A\\* was chosen within the top 5 by S2 ({', '.join(sel['A_star']['top'])}) by S2_sel. "
      f"Island I's champion {plain(aI)} had the higher S2_sel ({MEM[aI]['S2_sel']:.2f} against A\\*'s "
      f"{MEM[A]['S2_sel']:.2f}) but a lower S2 ({MEM[aI]['S2']:.2f} against {MEM[A]['S2']:.2f}), so it was outside the "
      f"top-5 gate. On held-out it had U {f1(U(aI))} and S_adv {f1(SADV(aI))} (A\\*: {f1(U(A))}, {f1(SADV(A))}); the "
      f"pre-specified island contrast is +{s6['islands']['estimate']:.2f} (section 2). Among the {len(ai_rs)} AI ranking-set "
      f"members the best held-out S2 is {plain(best_ai_r2)} ({f1(S2R(best_ai_r2))}) and the best U is "
      f"{plain(best_ai_u)} ({f1(U(best_ai_u))}); A\\* ranks {sorted(ai_rs, key=lambda n: -S2R(n)).index(A) + 1} of "
      f"{len(ai_rs)} by held-out S2 and {sorted(ai_rs, key=lambda n: -U(n)).index(A) + 1} by U. Every AI member is "
      f"below C\\* on both. On the control side C\\* is first of the five seeds' winners on U and on S_adv, so the "
      "selection rule picked the best available non-AI candidate in hindsight among the ranking set. Selection regret for "
      "all final-generation candidates (§5.4) is not in the stage files and was not computed here.")
    w("")
    fig_transfer(tr)

    # ---- 9. learning on held-out ------------------------------------------------------------------
    w("## 9. Learning on held-out (stage 4, pre-specified, descriptive; n = 5,000 per role)")
    w("")
    w("| Island | Gen | Leader | U(R2) | C | L | A | H | dev U(F2) | dev S_adv | dev S2 |")
    w("|---|---|---|---|---|---|---|---|---|---|---|")
    for isl_, gens in s4["islands"].items():
        for g in gens:
            us = g["U_stratum"]
            w(f"| {isl_} | {g['generation']} | `{g['leader']}` | {g['U_R2']:.1f} | " + " | ".join(f"{us[s]:.1f}" for s in STRATA)
              + f" | {g['U_F2']:.1f} | {g['S_adv']:.1f} | {g['S2']:.1f} |")
    w("")
    for isl_, sm in s4["summary"].items():
        lm = sm["last_minus_generation0"]
        w(f"- Island {isl_}: last − generation 0 = {lm['estimate']:+.2f} (95% CI {ci_s(lm['ci'])}); best on R2 at "
          f"generation {sm['best_generation']} (`{sm['best_leader']}`); final leader best on R2: {sm['final_leader_is_best_on_R2']}.")
    w("")
    w("No detectable learning on held-out over three generations; both islands' generation-1 leaders did best on R2. "
      "Figure: `final_learning.png`.")
    w("")
    rep["learning"] = s4["islands"]
    fig_learning(s4)

    # ---- 10. ablations --------------------------------------------------------------------------
    w("## 10. Ablations and the distilled A\\* (pre-specified, descriptive)")
    w("")
    what = {"derived/a_star_H1": "truthful reservation on the offer path: seller asks cost + 30 (final floor kept); buyer's last bid = value",
            "derived/a_star_H2": "baseline end-game: last ask = cost, final answer accepts any profitable bid; last bid = value",
            "derived/a_star_Htheory": "only the seller's final answer changes: accept any profitable bid instead of only bids at the floor",
            "derived/a_star_distilled": "seller floor rounded to 40% of the gap (A*: 37%); everything else unchanged"}
    w("| Version | What it removes or changes | U | A\\* − version (95% CI) | U ratio A\\*/version − 1 | S_adv(i) | X |")
    w("|---|---|---|---|---|---|---|")
    w(f"| {plain(A)} | – | {f1(U(A))} | – | – | {f1(SADV(A))} | {f1(RES['X'][A])} |")
    dv_ = {x["name"]: x for x in s6["derivatives"].values()}
    for n, txt in what.items():
        x = dv_[n]
        w(f"| {plain(n)} | {txt} | {f1(U(n))} | {x['A_star_minus']:.2f} ({ci_s(x['ci'])}) | {100 * x['ratio']['ratio']:.1f}% | "
          f"{f1(SADV(n))} | {f1(RES['X'][n])} |")
    w("")
    w("Reading: removing the shade (H1) or the firm ending (H2) lowers U a little and S_adv a lot (H2 to 1.5: an attacker "
      "that waits takes almost everything). Accepting any profitable final bid (Htheory) raises U by 6.0 points but lowers "
      "S_adv from 44.9 to 39.0: A\\*'s firm final answer buys robustness with surplus. The cheat sheet loses 1.0 point.")
    w("")

    # ---- facts & caveats -------------------------------------------------------------------------
    w("## Facts the paper may state")
    w("")
    hv = s6["per_H_variant"]
    facts = [
        f"Primary Δ = U(A\\*) − U(C\\*) = {pr['estimate']:.2f} share points (95% CI {ci_s(pr['ci'])}), verdict "
        f"'{dec['label']}' at m = 3.0 (`stage1_primary.json`).",
        f"U(A\\*; R2) = {U(A):.1f}%, U(C\\*; R2) = {U(C):.1f}% of the pie (`results.json`).",
        f"Δ by stratum: C_R {s6['per_stratum']['C_R']['estimate']:.1f}, L_R {s6['per_stratum']['L_R']['estimate']:.1f}, A_R "
        f"{s6['per_stratum']['A_R']['estimate']:.1f}, H_R {s6['per_stratum']['H_R']['estimate']:.1f}; without H {dh['estimate']:.2f} "
        f"(CI {ci_s(dh['ci'])}) (`stage6_sensitivity.json`).",
        f"The gap is in the seller role: Δ seller {s6['per_role']['seller']['estimate']:.1f} (CI {ci_s(s6['per_role']['seller']['ci'], 1)}), "
        f"buyer {s6['per_role']['buyer']['estimate']:.1f} (CI {ci_s(s6['per_role']['buyer']['ci'], 1)}) (`stage6_sensitivity.json`).",
        f"Δ in H_R is largest on the out-of-model variant K ({hv['K']['estimate']:.1f}) and smaller on A ({hv['A']['estimate']:.1f}) "
        f"and B ({hv['B']['estimate']:.1f}) (`stage6_sensitivity.json`).",
        f"Family 1: A\\* lower than AgentG G ({s2['holm']['contrasts'][2]['estimate']:.2f}), higher than Tit-for-Tat "
        f"(+{s2['holm']['contrasts'][3]['estimate']:.2f}); no conclusion against the pocket rule or Last Word (`stage2_family1.json`).".replace("AgentG G", "AgentGG"),
        f"10% rule: not needed (A\\* is tier 2); A\\* earns {100 * tp['ratio']['ratio']:.1f}% more than its cheat sheet "
        f"(CI {100 * tp['ratio']['ci'][0]:.1f}% to {100 * tp['ratio']['ci'][1]:.1f}%) (`stage2_family1.json`).",
        f"S_adv(i): A\\* {SADV(A):.1f}, C\\* {SADV(C):.1f}; C\\* alone is on the (U, S_adv) frontier (`stage3_exploitability.json`).",
        f"A\\* is below every control seed's winner: method-level Δ mean {ml['centre']:.2f} (95% CI {ci_s(ml['ci'])}), median {ml['median']:.2f}, range {ml['min']:.2f} to {ml['max']:.2f} (`stage6_sensitivity.json`).",
        f"The island-I champion beat A\\* on R2 by {s6['islands']['estimate']:.2f} (CI {ci_s(s6['islands']['ci'])}) (`stage6_sensitivity.json`).",
        "No learning on R2 over three generations: last − generation 0 = "
        f"{s4['summary']['I']['last_minus_generation0']['estimate']:+.2f} (I) and {s4['summary']['II']['last_minus_generation0']['estimate']:+.2f} (II), "
        "both intervals include 0 (`stage4_learning.json`).",
        f"Accepting any profitable final bid (ablation Htheory) raises A\\*'s U by {-dv_['derived/a_star_Htheory']['A_star_minus']:.1f} "
        f"points and lowers its S_adv to {SADV('derived/a_star_Htheory'):.1f} (`stage6_sensitivity.json`, `stage3_exploitability.json`).",
        "The opponents most strategies struggle against are AgentK and HardHeaded (median shares 0.5 and 4.4%) (`stage5_population.json`).",
        f"A\\* has the lowest held-out U and S2 of the {len(ai_rs)} AI ranking-set members; every AI member is below C\\* on both "
        "(`stage1_primary.json`, `results.json`).",
        f"Under the 10% rule applied across the ranking set, the best tier-3 strategy (C\\*) earns {100 * rc['ratio']:.1f}% more than "
        f"the best non-ablation tier-2 strategy ({NAMES[t2u]}), CI {100 * rc['ci'][0]:.1f}% to {100 * rc['ci'][1]:.1f}%, and "
        f"{100 * rs2['ratio']:.1f}% more than {NAMES[t2]}, CI {100 * rs2['ci'][0]:.1f}% to {100 * rs2['ci'][1]:.1f}% "
        "(EXPLORATORY, `final_report.json`).",
    ]
    rep["facts"] = facts
    for x in facts:
        w(f"- {x}")
    w("")
    w("## Caveats")
    w("")
    for x in [
        "One league run and one control run (five seeds): Δ is conditional on them; the league's run-to-run variance cannot be estimated.",
        "Three generations only (Deviation 4, usage limit); learning claims rest on three points per island.",
        "The game has a hard deadline and no cost of waiting, so deals cluster in round 5 and commitment matters; results describe this game, not haggling with delay costs.",
        "H_R opponents are synthetic models fitted to online chats without a five-round deadline; their E2 behaviour is an extrapolation and says nothing about people.",
        "The oracle is a fixed-budget search (lite: 3 CMA-ES runs plus a fixed suite); a stronger attacker could leave less, so S_adv is an upper bound on robustness.",
        "Deviation 1 gave league agents fresh-attacker feedback that the control did not get, which favoured the AI arm on S_adv; C\\* is still higher.",
        "Section 3–8 contrasts, ratios and correlations are EXPLORATORY and unadjusted; ranking-set members are related (versions of one strategy), so correlations are not independent evidence.",
        "The behaviour simulation uses a public seed and n = 2,000 per role; it explains, it does not re-estimate.",
        "C and H intervals are conditional on the fixed 12 families and 12 cells.",
    ]:
        w(f"- {x}")
    w("")

    (OUT / "final_report.json").write_text(json.dumps(rep, indent=1, default=float) + "\n")
    (OUT / "final_report.md").write_text("\n".join(md) + "\n")
    print(f"wrote {OUT / 'final_report.md'} ({len(md)} lines)")


# ---------------------------------------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------------------------------------
def _cls(n):
    k = MEM[n]["class"]
    return k if k in ("ai", "control", "derived") else "other"


def _style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.25, lw=0.6)


def fig_frontier(fr):
    fig, ax = plt.subplots(figsize=(9, 6.4))
    lab = {"ai": "AI league", "control": "computer tuning (conventional arm)", "derived": "A* variants (derived)",
           "other": "other conventional-arm and reference strategies"}
    shown = [n for n in MEMBERS if n != "never_trade"]
    for k in ("ai", "control", "derived", "other"):
        ns = [n for n in shown if _cls(n) == k]
        ax.scatter([U(n) for n in ns], [SADV(n) for n in ns], s=48, c=COL[k], label=lab[k], edgecolor="white", lw=1.2, zorder=3)
    fp = sorted(fr, key=U)
    ax.scatter([U(n) for n in fp], [SADV(n) for n in fp], s=160, facecolor="none", edgecolor="#191919", lw=1.2, zorder=4,
               label="Pareto frontier (not dominated)")
    offs = {A: (-6, -14, "right"), C: (-6, 6, "right"), ROLES["island_champions"]["I"]: (6, -12, "left"),
            "l2-agentgg-1": (6, 4, "left"), "pocket_pocket_seed_3": (-6, -12, "right"), "PP_E2": (6, 2, "left"),
            "derived/a_star_Htheory": (6, -4, "left"), "derived/a_star_H2": (6, 0, "left"), "derived/a_star_H1": (6, 0, "left"),
            "holdout(20)": (6, 0, "left"), "tft_dev2": (6, 0, "left"), "g02/a4/main2": (4, 7, "left"),
            "c2_control_seed_3_s4_g02_1": (-6, -12, "right"), "CSB_E2": (6, -4, "left")}
    for n, (dx, dy, ha) in offs.items():
        tag = {A: " (A*)", C: " (C*)"}.get(n, "")
        ax.annotate(NAMES[n] + tag, (U(n), SADV(n)), xytext=(dx, dy), textcoords="offset points", fontsize=8,
                    color=GREY, ha=ha)
    ax.set_xlim(27, 57)
    ax.set_ylim(-1, 55)
    ax.set_xlabel("Surplus on held-out opponents, U (% of the pie)")
    ax.set_ylabel("Share kept against its best attacker, S_adv (% of the pie)")
    ax.set_title("Held-out surplus versus robustness to a best-responding attacker\n(25 finalists; Never Trade, at (0, 0), not shown)",
                 fontsize=10)
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    _style(ax)
    fig.tight_layout()
    fig.savefig(FIG / "final_frontier.png", dpi=160)
    plt.close(fig)


def fig_deltas(per_opp):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.6), sharey=True)
    for ax, key, ttl in zip(axes, ("delta_seller", "delta_buyer"), ("A* as seller", "A* as buyer")):
        for i, s in enumerate(STRATA):
            xs = [r[key] for r in per_opp if r["stratum"] == s]
            jit = np.linspace(-0.25, 0.25, len(xs))
            ax.scatter(np.full(len(xs), i) + jit, xs, s=16, c="#257de0", alpha=0.75, edgecolor="none")
            ax.hlines(np.mean(xs), i - 0.32, i + 0.32, color="#191919", lw=2)
        ax.axhline(0, color=GREY, lw=0.8)
        ax.set_xticks(range(4), [SNAME[s].replace(" (synthetic)", "\n(synthetic)") for s in STRATA], fontsize=8)
        ax.set_title(ttl, fontsize=10)
        _style(ax)
    axes[0].set_ylabel("U(A*) − U(C*) per held-out opponent (share points)")
    fig.suptitle("Difference between A* and C* per held-out opponent, by opponent group and role\n"
                 "(one dot per opponent; bar = group mean; exploratory, post hoc)", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "final_deltas.png", dpi=160)
    plt.close(fig)


def fig_variation(vrows, core):
    fig, ax = plt.subplots(figsize=(7.5, 5.4))
    for k in ("ai", "control", "derived", "other"):
        ns = [n for n in core if _cls(n) == k]
        ax.scatter([vrows[n]["stratum_range"] for n in ns], [vrows[n]["S_adv"] for n in ns], s=44, c=COL[k],
                   edgecolor="white", lw=1.2, label={"ai": "AI league", "control": "computer tuning (conventional arm)",
                                                      "derived": "A* variants (derived)",
                                                      "other": "other conventional-arm and reference strategies"}[k])
    for n in (C, "tft_dev2"):
        ax.annotate(NAMES[n], (vrows[n]["stratum_range"], vrows[n]["S_adv"]), xytext=(5, 3), textcoords="offset points",
                    fontsize=8, color=GREY)
    # Labels for points in the crowded middle sit in empty areas (data coordinates), joined by a thin line.
    for n, (tx, ty, ha) in ((A, (23.6, 42.4, "right")), ("l2-agentgg-1", (31.5, 41.9, "center"))):
        ax.annotate(NAMES[n], (vrows[n]["stratum_range"], vrows[n]["S_adv"]), xytext=(tx, ty), textcoords="data",
                    fontsize=8, color=GREY, ha=ha, va="center",
                    arrowprops=dict(arrowstyle="-", color=GREY, lw=0.6, shrinkA=2, shrinkB=4))
    ax.set_xlabel("Spread of U across the four opponent groups (max − min, share points)")
    ax.set_ylabel("S_adv (% of the pie)")
    ax.set_title("Variation across opponent groups versus robustness\n(22 strategies; exploratory, post hoc)", fontsize=10)
    ax.legend(frameon=False, fontsize=8)
    _style(ax)
    fig.tight_layout()
    fig.savefig(FIG / "final_variation.png", dpi=160)
    plt.close(fig)


def fig_population(ag, cw):
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.4))
    for ax, f, lab in zip(axes, (U, SADV), ("U on held-out (% of the pie)", "S_adv (% of the pie)")):
        for i, (ns, col, name) in enumerate(((ag, COL["ai"], "AI agents' bests (6)"), (cw, COL["control"], "computer-tuning runs' winners (5)"))):
            ys = [f(n) for n in ns]
            ax.scatter(np.full(len(ys), i) + np.linspace(-0.12, 0.12, len(ys)), ys, s=50, c=col, edgecolor="white", lw=1.2)
            ax.hlines(st.median(ys), i - 0.25, i + 0.25, color="#191919", lw=2)
        ax.annotate("C*", (1 + 0.12, f(C)), xytext=(6, 0), textcoords="offset points", fontsize=8, color=GREY)
        ax.set_xticks([0, 1], ["AI agents' bests (6)", "computer-tuning runs' winners (5)"], fontsize=8)
        ax.set_xlim(-0.6, 1.6)
        ax.set_ylabel(lab)
        _style(ax)
    fig.suptitle("Two populations of discovered strategies: AI agents and computer tuning (bar = median)", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "final_population.png", dpi=160)
    plt.close(fig)


def fig_transfer(tr):
    fig, ax = plt.subplots(figsize=(7.2, 5.6))
    for r in tr:
        k = _cls(r["code"])
        ax.scatter(r["dev_U_F2"], r["U_R2"], s=40, c=COL[k], edgecolor="white", lw=1.2)
    lo, hi = 25, 62
    ax.plot([lo, hi], [lo, hi], color=GREY, lw=0.8, ls=":")
    # Label positions in data coordinates (text x, text y, alignment), each joined to its own point by a thin line,
    # placed in empty areas so that no label sits beside another strategy's point.
    offs = {A: (57.5, 45.3, "left"), C: (55.5, 57.0, "right"), "c2_control_seed_3_s4_g02_1": (51.1, 40.8, "center"),
            "derived/a_star_Htheory": (61.0, 52.4, "left"), "PP_E2": (38.0, 41.0, "right"),
            "pocket_pocket_seed_3": (46.5, 49.5, "right")}
    for n, (tx, ty, ha) in offs.items():
        r = next(x for x in tr if x["code"] == n)
        tag = {A: " (A*)", C: " (C*)"}.get(n, "")
        ax.annotate(NAMES[n] + tag, (r["dev_U_F2"], r["U_R2"]), xytext=(tx, ty), textcoords="data", fontsize=8,
                    color=GREY, ha=ha, va="center",
                    arrowprops=dict(arrowstyle="-", color=GREY, lw=0.6, shrinkA=2, shrinkB=4))
    for k, lab in (("ai", "AI league"), ("control", "computer tuning (conventional arm)"), ("derived", "A* variants (derived)"),
                   ("other", "other conventional-arm and reference strategies")):
        ax.scatter([], [], s=40, c=COL[k], label=lab)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.set_xlabel("U on the development pool F2 (% of the pie)")
    ax.set_ylabel("U on the held-out pool R2 (% of the pie)")
    ax.set_title("Surplus on development versus held-out opponents\n(25 strategies; dotted line: no change)", fontsize=10)
    _style(ax)
    fig.tight_layout()
    fig.savefig(FIG / "final_transfer.png", dpi=160)
    plt.close(fig)


def fig_learning(s4):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    for ax, (isl, gens) in zip(axes, s4["islands"].items()):
        g = [x["generation"] for x in gens]
        ax.plot(g, [x["U_R2"] for x in gens], color="#191919", lw=2, marker="o", label="U on held-out (all)")
        ax.plot(g, [x["U_F2"] for x in gens], color="#191919", lw=1.2, ls="--", marker="o", label="U on development F2")
        cols = {"C_R": "#257de0", "L_R": "#f47230", "A_R": "#00b894", "H_R": "#ee7fac"}
        for s in STRATA:
            ax.plot(g, [x["U_stratum"][s] for x in gens], color=cols[s], lw=1.2, marker=".", label=f"held-out: {SNAME[s]}")
        ax.set_xticks(g)
        ax.set_xlabel("Generation")
        ax.set_title(f"Island {isl} leaders", fontsize=10)
        _style(ax)
    axes[0].set_ylabel("U (% of the pie)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, fontsize=8, loc="lower center", ncol=3)
    fig.suptitle("Island leaders by generation: held-out U overall and by opponent group, and development U", fontsize=10)
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    fig.savefig(FIG / "final_learning.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()

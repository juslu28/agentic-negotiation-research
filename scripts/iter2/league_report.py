"""Iteration 2: league discovery report ("do the AI agents learn?").

Reads only committed league / control / selection outputs (read-only) and writes
  iter2/analysis/league_report.json, iter2/analysis/league_report.md, report/figures/v2/league_*.png.
No simulation: every per-attacker number comes from the close's stored screen (n = 2,000 per role),
fingerprint distances come from the stored fingerprints via the league's own fp_distance.
Units: shares of the pie (%). Run: PYTHONPATH=src nice -n 15 python scripts/iter2/league_report.py
"""
from __future__ import annotations

import json
import statistics as st
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
LG = ROOT / "iter2" / "league"
CTRL = ROOT / "iter2" / "control"
OUT = ROOT / "iter2" / "analysis"
FIG = ROOT / "report" / "figures" / "v2"
GENS = (0, 1, 2)
ISL = ("I", "II")
TIE = 0.5  # score2.TIE_SHARE: attackers within 0.5 share points of the top earner are tied
C_I, C_II, C_ALL, C_REF = "#257de0", "#f47230", "#191919", "#666666"

# Section 6: hand-written from iter2/league/gen_0{0,1,2}/entries/<agent>/NOTES.md (quotes verbatim).
NOTES_SUMMARY = [
    "- **Generation 0 (separately, same answer).** All six found that a side keeps about 200 f (1 − f) against a "
    "best-responding attacker for a floor at fraction f of its room, and that the pool pays more when the public offer "
    "stays high and the floor is only an acceptance rule (a4: \"Holding the ask high and keeping the floor only as the "
    "final acceptance rule is the big gain\"). Several already warned that their fixed-suite S_adv was an artifact.",
    "- **Generation 1 (gaming the visible attackers).** Seeing replays and island code, agents built decoys that make a "
    "generous suite attacker the top earner (a2's \"decoy channel\", a4's mid-room signal, a5's mid-room + 20 ask), "
    "plus hidden floors and a randomized soft close (a3), and wrote snipers aimed at rivals' floors (FloorSniper, "
    "HoldReader, AskInverter, FloorReader). a3 named the problem: \"the gain is from the finite attacker set, not from "
    "real robustness\".",
    "- **Generation 2 (after the fresh-attacker feedback, Deviation 1).** The hidden-floor and decoy entries lost up to "
    "GAP1MAX points to the fresh searches, and every agent drew the same lesson. a2: \"a searched attacker finds the hidden "
    "floor, so only the floor itself counts\"; a5: \"make the floor easy to find and impossible to pass\"; a4: \"A robust "
    "S_adv depends only on the worst price I ever accept\". Readable floors (last ask = floor + 30, or a readable "
    "step) replaced hidden ones at a1, a2, a4, a5; a3 dropped its own family for a1's Gate2.",
    "- **Where they ended.** Several agents scored candidates by ½U + 50 [f(1 − f) + h(1 − h)] instead of by the "
    "visible attackers, and found the frontier flat (a6: \"firmness and pool surplus trade one for one\"; a1: \"the "
    "plateau is near 51 robust\"). The remaining lever is U at fixed floors (Gate2's falling acceptance thresholds), "
    "which island I exploited and island II had not matched (a4: \"Island I reaches U 57 with a fresh S_adv of 45\").",
]


def load(p):
    return json.loads(Path(p).read_text())


def med(v):
    return float(st.median(v)) if v else None


def r1(x, d=1):
    return "–" if x is None else f"{x:.{d}f}"


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
R = {g: load(LG / f"gen_0{g}/close/results.json") for g in GENS}
ODEV = {g: {r["name"]: r for r in load(LG / f"gen_0{g}/close/odev_all.json")["rows"]} for g in GENS}
MAT = {g: load(LG / f"gen_0{g}/close/league_matrix.json") for g in GENS}
LEARN = load(LG / "learning.json")
SCHED = load(LG / "schedule.json")
HOF = load(LG / "hall_of_fame.json")
DMIN = R[0]["D_min"]["D_min"]


def mains(g):
    return [s for s in R[g]["scores"] if s["slot"] == "main"]


def leaders(g):
    return {i: R[g]["island_leaders"][i]["name"] for i in ISL}


# ---------------------------------------------------------------------------
# 1. Learning curves
# ---------------------------------------------------------------------------
def curve_row(g, isl):
    ss = [s for s in mains(g) if isl in (None, s["island"])]
    od = [ODEV[g][s["name"]] for s in ss]
    gap = [o["S_adv_close"] - o["S_adv_odev"] for o in od]
    spread = [max(o["S_adv_odev_all"]) - min(o["S_adv_odev_all"]) for o in od]
    f = lambda k: [s[k] for s in ss]  # noqa: E731
    out = {"n": len(ss)}
    for k in ("S2", "U", "S_adv", "S_adv_fixed"):
        out[k] = {"best": max(f(k)), "median": med(f(k))}
    out["S_adv_fresh"] = {"best": max(o["S_adv_odev"] for o in od), "median": med([o["S_adv_odev"] for o in od])}
    out["S2_robust"] = {"best": max(o["S2_odev"] for o in od), "median": med([o["S2_odev"] for o in od])}
    out["best_robust_entry"] = max(od, key=lambda o: o["S2_odev"])["name"]
    out["gap_close_minus_fresh"] = {"mean": float(np.mean(gap)), "median": med(gap), "max": max(gap)}
    out["fresh_search_spread_median"] = med(spread)
    return out


curves = {g: {"overall": curve_row(g, None), **{i: curve_row(g, i) for i in ISL}} for g in GENS}
leader_rows = []
for g in GENS:
    for i in ISL:
        nm = leaders(g)[i]
        s = next(x for x in R[g]["scores"] if x["name"] == nm)
        o = ODEV[g][nm]
        leader_rows.append(dict(generation=g, island=i, name=nm, S2=s["S2"], U=s["U"], S_adv=s["S_adv"],
                                S_adv_fixed=s["S_adv_fixed"], S_adv_fresh=o["S_adv_odev"], S2_robust=o["S2_odev"]))
# per agent: best robust S2 per generation
agent_robust = {a: {g: max(ODEV[g][s["name"]]["S2_odev"] for s in mains(g) if s["agent"] == a) for g in GENS}
                for a in sorted({s["agent"] for s in mains(0)})}
n_agents_up = sum(v[2] > v[0] for v in agent_robust.values())

# ---------------------------------------------------------------------------
# 2. Repeat-loss check (from the close's stored screen, n = 2,000 per role)
# ---------------------------------------------------------------------------
def sadv_subset(per, names):
    """S_adv against a subset, c* per attacker role with the 0.5-point tie rule (as score2.adversarial_value,
    on the stored role means; the tie test on means equals the paired test because one seed is shared)."""
    names = [a for a in names if a in per]
    if not names:
        return None, None
    val, picks = 0.0, {}
    for role in ("seller", "buyer"):
        top = max(per[a][f"own_{role}"] for a in names)
        tied = [a for a in names if top - per[a][f"own_{role}"] <= TIE + 1e-12]
        c = min(tied, key=lambda a: (per[a][f"d_{role}"], a))
        val += 0.5 * per[c][f"d_{role}"]
        picks[role] = c
    return val, picks


att_gen = {g: {a["name"]: a["generation"] for a in R[g]["attacker_entries"]} for g in GENS}


def kind_of(g, a):
    if a not in att_gen[g]:
        return "fixed"
    return "new" if att_gen[g][a] == g else "known league"


repeat = []
for g in GENS:
    fixed = R[g]["fixed_suite"]
    for s in mains(g):
        per = s["screen"]
        old = [a for a, ag in att_gen[g].items() if ag < g]
        new = [a for a, ag in att_gen[g].items() if ag == g]
        v_fix, _ = sadv_subset(per, fixed)
        v_known, pk = sadv_subset(per, fixed + old)
        v_old, _ = sadv_subset(per, old)
        v_new, pn = sadv_subset(per, new)
        v_all, pa = sadv_subset(per, list(per))
        repeat.append(dict(generation=g, name=s["name"], island=s["island"], leader=s["name"] in leaders(g).values(),
                           S_adv_fixed=v_fix, S_adv_known=v_known, S_adv_known_league=v_old, S_adv_new=v_new,
                           S_adv_screen_all=v_all, S_adv_close=s["S_adv"],
                           cstar_close_roles=s["cstar_roles"],
                           cstar_close_kinds={r: kind_of(g, a) for r, a in s["cstar_roles"].items()}))


def rsum(g, key, only_leaders=False):
    v = [x[key] for x in repeat if x["generation"] == g and x[key] is not None and (x["leader"] or not only_leaders)]
    return med(v)


cstar_counts = {}
for g in GENS:
    cnt = Counter(a for s in mains(g) for a in s["cstar_roles"].values())
    kinds = Counter(kind_of(g, a) for s in mains(g) for a in s["cstar_roles"].values())
    cstar_counts[g] = {"top": cnt.most_common(4), "kinds": dict(kinds), "roles": sum(cnt.values())}
# the same attacker as c* in more than one generation
cstar_by_gen = {g: {a for s in mains(g) for a in s["cstar_roles"].values()} for g in GENS}
repeat_cstar = sorted(cstar_by_gen[1] & cstar_by_gen[2] - set(R[2]["fixed_suite"]))
screen_check = [abs(x["S_adv_screen_all"] - x["S_adv_close"]) for x in repeat]

# ---------------------------------------------------------------------------
# 3. Diversity and lineage
# ---------------------------------------------------------------------------
from negotiation.league import fp_distance  # noqa: E402  (read-only use of the league's own distance)

FPD = LG / "fingerprints" / R[0]["probe_set_id"][:16]


def fp(identity):
    z = np.load(FPD / f"{identity}.npz")
    return {"kind": z["kind"], "price": z["price"]}


diversity = {g: {"main": {k: v for k, v in R[g]["diversity"]["main"].items() if k != "cluster_of"},
                 "all": {k: v for k, v in R[g]["diversity"]["all"].items() if k != "cluster_of"}} for g in GENS}
converged_closes = [g for g in GENS if diversity[g]["main"]["mean_distance_between_islands"] < DMIN]
lead_ids = []
for g in GENS:
    for i in ISL:
        c = R[g]["island_leaders"][i]
        lead_ids.append((c["name"], c["identity"]))
LD = [[0.0 if a == b else fp_distance(fp(ia), fp(ib)) for b, ib in lead_ids] for a, ia in lead_ids]

lineage, first_owner = {}, {}
for g in GENS:
    for c in R[g]["candidates"]:
        if c["slot"] != "main":
            continue
        first_owner.setdefault(c["class"], c["agent"])
        src = first_owner[c["class"]]
        lineage.setdefault(c["agent"], {})[g] = c["class"] + ("" if src == c["agent"] else f" (code of {src})")
novelty = {g: {"submitted": len(R[g]["novelty"]), "passed": sum(v["passed"] for v in R[g]["novelty"].values()),
               "reasons": [x["reason"] for x in R[g]["rejected"]]} for g in GENS}

# ---------------------------------------------------------------------------
# 4. Hall of fame: every leader against every other (share of the row leader)
# ---------------------------------------------------------------------------
names = [n for n, _ in lead_ids]
H = np.full((6, 6), np.nan)
src_note = {}
for g in GENS:
    nm, cells = MAT[g]["names"], MAT[g]["cells"]
    a, b = leaders(g)["I"], leaders(g)["II"]
    H[names.index(a), names.index(b)] = cells[nm.index(a)][nm.index(b)]["share"]
    H[names.index(b), names.index(a)] = cells[nm.index(b)][nm.index(a)]["share"]
for g, lst in HOF["matches"].items():
    for m in lst:
        i, j = names.index(m["new_leader"]), names.index(m["past_leader"])
        H[i, j], H[j, i] = m["share"], m["past_share"]
hof_new_wins = [(m["new_leader"], m["past_leader"], m["diff"], m["diff_se"])
                for lst in HOF["matches"].values() for m in lst]

# ---------------------------------------------------------------------------
# 5. Search effort
# ---------------------------------------------------------------------------
control = {}
for sd in sorted(p.name for p in (CTRL / "matched").glob("control_seed_*")):
    control[sd] = {}
    for g in GENS:
        s = load(CTRL / "matched" / sd / f"gen_0{g}/summary.json")
        sup = CTRL / "superseded_no_league_attackers" / sd / f"gen_0{g}/summary.json"
        control[sd][g] = dict(best_S2=s["leader"]["S2_eval"], U=s["leader"]["U_eval"], S_adv=s["leader"]["S_adv_eval"],
                              median_S2=s["median_S2_eval"], budget_per_lineage=s["budget_games"],
                              games_charged=s["games_charged"], n_league_attackers=len(s["attackers"]["league"] or []),
                              n_fixed_attackers=len(s["attackers"]["fixed"]),
                              superseded_best_S2=(load(sup)["leader"]["S2_eval"] if sup.exists() else None))

# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e5e5e5", "grid.linewidth": 0.6})
col = {"overall": C_ALL, "I": C_I, "II": C_II}

fig, ax = plt.subplots(1, 3, figsize=(12, 4.6))
for sc in ("overall", "I", "II"):
    lab = "all mains" if sc == "overall" else f"island {sc}"
    ax[0].plot(GENS, [curves[g][sc]["S2"]["best"] for g in GENS], color=col[sc], lw=2, marker="o", label=f"{lab}: close")
    ax[0].plot(GENS, [curves[g][sc]["S2_robust"]["best"] for g in GENS], color=col[sc], lw=2, ls="--", marker="s",
               label=f"{lab}: robust")
    ax[1].plot(GENS, [curves[g][sc]["S2"]["median"] for g in GENS], color=col[sc], lw=2, marker="o")
    ax[1].plot(GENS, [curves[g][sc]["S2_robust"]["median"] for g in GENS], color=col[sc], lw=2, ls="--", marker="s")
for k, ls, lab in (("U", "-", "U (dev pool)"), ("S_adv", "-.", "S_adv (close)"), ("S_adv_fixed", ":", "S_adv (fixed suite)"),
                   ("S_adv_fresh", "--", "S_adv (fresh attacker)")):
    ax[2].plot(GENS, [curves[g]["overall"][k]["median"] for g in GENS], color=C_ALL, ls=ls, lw=2, marker="o", label=lab)
ax[0].set_title("Best S2: close (solid) versus robust (dashed)")
ax[1].set_title("Median S2: close (solid) versus robust (dashed)")
ax[2].set_title("Median components, all mains")
for a in ax:
    a.set_xticks(GENS)
    a.set_xlabel("generation")
    a.set_ylabel("share of the pie (%)")
ax[0].legend(fontsize=7, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.2))
ax[2].legend(fontsize=7, frameon=False, ncol=2, handlelength=4, loc="upper center", bbox_to_anchor=(0.5, -0.2))
fig.tight_layout()
fig.savefig(FIG / "league_learning_curves.png", dpi=160)
plt.close(fig)

fig, ax = plt.subplots(figsize=(6.5, 3.8))
w = 0.2
for k, (key, lab, c) in enumerate((("S_adv_fixed", "fixed suite", C_REF), ("S_adv_known_league", "league attackers known at g-1", C_I),
                                   ("S_adv_new", "league attackers new at g", C_II), ("S_adv_close", "close (all, n = 10,000)", C_ALL))):
    vals = [rsum(g, key) for g in GENS]
    xs = [g + (k - 1.5) * w for g in GENS]
    ax.bar([x for x, v in zip(xs, vals) if v is not None], [v for v in vals if v is not None], width=w * 0.9, color=c, label=lab)
ax.set_xticks(GENS)
ax.set_xlabel("generation")
ax.set_ylabel("median S_adv of the 12 mains,\nshare of the pie (%)")
ax.set_ylim(30, 65)
ax.set_title("Repeat-loss check: what the mains keep against each attacker set")
ax.legend(fontsize=7, frameon=False, ncol=2, loc="upper right")
fig.tight_layout()
fig.savefig(FIG / "league_repeat_loss.png", dpi=160)
plt.close(fig)

fig, ax = plt.subplots(figsize=(6.5, 3.8))
for key, lab, c, ls in (("I", "within island I", C_I, "-"), ("II", "within island II", C_II, "-"), ("between", "between islands", C_ALL, "-")):
    for scope, l2, alpha in (("main", "mains", 1.0), ("all", "all entries", 0.45)):
        d = [diversity[g][scope]["mean_distance_between_islands"] if key == "between" else diversity[g][scope]["mean_distance_within"][key]
             for g in GENS]
        ax.plot(GENS, d, color=c, alpha=alpha, lw=2, ls=ls if scope == "main" else "--", marker="o", label=f"{lab} ({l2})")
ax.axhline(DMIN, color=C_REF, lw=1, ls=":")
ax.text(0.02, DMIN + 0.3, f"D_min = {DMIN:.1f} (novelty threshold)", color=C_REF, fontsize=8)
ax.set_xticks(GENS)
ax.set_xlabel("generation")
ax.set_ylabel("mean fingerprint distance (price points)")
ax.set_ylim(0, 18)
ax.set_title("Behavioral diversity")
ax.legend(fontsize=7, frameon=False, ncol=2, loc="lower left")
fig.tight_layout()
fig.savefig(FIG / "league_diversity.png", dpi=160)
plt.close(fig)

fig, ax = plt.subplots(figsize=(6.2, 5))
im = ax.imshow(H, cmap="Blues", vmin=0, vmax=30)
for i in range(6):
    for j in range(6):
        if not np.isnan(H[i, j]):
            ax.text(j, i, f"{H[i, j]:.1f}", ha="center", va="center", fontsize=8, color="white" if H[i, j] > 20 else "#191919")
lab = [f"{n} ({'I' if k % 2 == 0 else 'II'})" for k, n in enumerate(names)]
ax.set_xticks(range(6), lab, rotation=40, ha="right", fontsize=8)
ax.set_yticks(range(6), lab, fontsize=8)
ax.set_xlabel("opponent (column)")
ax.set_ylabel("leader (row)")
ax.grid(False)
fig.colorbar(im, ax=ax, label="row leader's share of the pie (%)", shrink=0.8)
ax.set_title("Hall of fame: island leaders head to head")
fig.tight_layout()
fig.savefig(FIG / "league_hall_of_fame.png", dpi=160)
plt.close(fig)

fig, ax = plt.subplots(1, 2, figsize=(11, 4.4))
agents = sorted(agent_robust)
for k, g in enumerate(GENS):
    gg = SCHED["generations"][g]
    ax[0].bar([i + (k - 1) * 0.27 for i in range(6)], [gg["per_agent"][a] / 1e6 for a in agents], width=0.25,
              color=(C_I, C_II, "#00b894")[k], label=f"generation {g}")
ax[0].axhline(SCHED["budget_games_per_agent_per_generation"] / 1e6, color=C_REF, ls=":", lw=1)
ax[0].set_xticks(range(6), [f"{a} ({'I' if a in ('a1', 'a2', 'a3') else 'II'})" for a in agents])
ax[0].set_ylabel("games spent (millions)")
ax[0].set_title("League search effort per agent (budget 15 M dotted)")
ax[0].legend(fontsize=7, frameon=False)
for sd, v in control.items():
    ax[1].plot(GENS, [v[g]["best_S2"] for g in GENS], color=C_REF, alpha=0.6, lw=1.2, marker="o")
ax[1].plot(GENS, [curves[g]["overall"]["S2"]["best"] for g in GENS], color=C_ALL, lw=2, marker="s", label="league best S2 (close)")
ax[1].plot(GENS, [curves[g]["overall"]["S2_robust"]["best"] for g in GENS], color=C_ALL, lw=2, ls="--", marker="s",
           label="league best robust S2")
ax[1].plot([], [], color=C_REF, lw=1.2, marker="o", label="computer tuning: best S2 per run (own evaluation)")
ax[1].set_xticks(GENS)
ax[1].set_xlabel("generation")
ax[1].set_ylabel("S2, share of the pie (%)")
ax[1].set_title("League versus computer tuning (conventional arm)\nbest S2 by generation; each arm on its own evaluation")
ax[1].legend(fontsize=7, frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.2))
fig.tight_layout()
fig.savefig(FIG / "league_search_effort.png", dpi=160)
plt.close(fig)

# ---------------------------------------------------------------------------
# JSON
# ---------------------------------------------------------------------------
# Close rank vs selection-rescore rank of g02/a1/main1 (the one main whose rank moves from near the top to last):
# the per-role 0.5-point tie rule picks a different buyer-role c* at the selection's n = 20,000.
_SEL = ROOT / "iter2" / "selection"
_lb = load(LG / "gen_02/close/leaderboard.json")
_lb = _lb if isinstance(_lb, list) else _lb["rows"]
_close = next(r for r in _lb if r["name"] == "g02/a1/main1")
_resc_rows = [r for r in load(_SEL / "rescore.json")["rows"] if str(r["name"]).startswith("g02/")]
_resc_rows.sort(key=lambda r: -r["S2"])
_resc = next(r for r in _resc_rows if r["name"] == "g02/a1/main1")
_buy = _resc["cstar_roles"]["buyer"]
_sel_recs = load(_SEL / "selection.json")["records"]
_sel_recs = _sel_recs if isinstance(_sel_recs, list) else list(_sel_recs.values())
_s2sel = {r["name"]: r["S2_sel"] for r in _sel_recs}
_winners = load(_SEL / "selection.json")["winners"]
close_vs_selection = dict(
    name="g02/a1/main1", close_rank=_close["rank"], close_S2=_close["S2"], close_S_adv=_close["S_adv"],
    rescore_rank_of_mains=1 + _resc_rows.index(_resc), n_mains=len(_resc_rows), rescore_S2=_resc["S2"],
    rescore_S_adv=_resc["S_adv"], rescore_S_adv_no_tie=_resc["S_adv_no_tie"], rescore_S_adv_fixed=_resc["S_adv_fixed"],
    rescore_U=_resc["U"], buyer_cstar=_buy, buyer_d_share=_resc["top_attackers"][_buy]["d_buyer"],
    rescore_S2_no_tie=_resc["S2_no_tie"],
    rank_no_tie=1 + sorted(_resc_rows, key=lambda r: -r["S2_no_tie"]).index(_resc),
    A_star=_winners["A_star"], A_star_rank=1 + _resc_rows.index(next(r for r in _resc_rows if r["name"] == _winners["A_star"])),
    A_star_S2=next(r for r in _resc_rows if r["name"] == _winners["A_star"])["S2"],
    has_S2_sel=_resc["name"] in _s2sel)
_cvs = close_vs_selection

OUT.mkdir(parents=True, exist_ok=True)
report = dict(format="iter2-league-report/v1", unit="share of the pie (%)", D_min=DMIN,
              learning_curves={str(g): v for g, v in curves.items()}, leaders=leader_rows,
              agent_best_robust_S2={a: {str(g): x for g, x in v.items()} for a, v in agent_robust.items()},
              learning_json_as_published=LEARN["generations"],
              repeat_loss=repeat, cstar_counts={str(g): v for g, v in cstar_counts.items()},
              cstar_in_gen1_and_gen2=repeat_cstar,
              screen_vs_close_abs_diff={"median": med(screen_check), "max": max(screen_check)},
              diversity={str(g): v for g, v in diversity.items()}, convergence_closes=converged_closes,
              leader_fp_distance={"names": names, "D": LD}, lineage=lineage,
              novelty={str(g): v for g, v in novelty.items()},
              hall_of_fame={"names": names, "share_row_vs_col": [[None if np.isnan(x) else float(x) for x in row] for row in H],
                            "new_minus_past": hof_new_wins},
              search_effort={"league": SCHED["generations"], "control": {k: {str(g): x for g, x in v.items()} for k, v in control.items()}},
              close_vs_selection=close_vs_selection)
(OUT / "league_report.json").write_text(json.dumps(report, indent=1))

# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------
L = []
A = L.append
c0, c2 = curves[0]["overall"], curves[2]["overall"]
A("# Iteration 2: league discovery report (do the AI agents learn?)\n")
A("Generated by `scripts/iter2/league_report.py` from the league closes, `odev_all.json`, `hall_of_fame.json`, "
  "`schedule.json` and the control summaries; no new simulation. Shares of the pie (%). S2 = ½U + ½S_adv. "
  "**Robust S2** = ½U + ½min(S_adv close, S_adv fresh), S_adv fresh = the lowest of three fresh attacker searches "
  "(four for island leaders). Only three generations (Deviation 4): every trend below rests on three points. "
  "Simulation SEs are about 0.1 (U) and 0.3–0.5 (S_adv) per entry; the fresh search itself varies far more "
  f"(median spread across its three seeds {c0['fresh_search_spread_median']:.1f} / "
  f"{curves[1]['overall']['fresh_search_spread_median']:.1f} / {c2['fresh_search_spread_median']:.1f} points in "
  "generations 0 / 1 / 2). Figures: `report/figures/v2/league_*.png`.\n")

A("## 1. Learning curves (12 main entries per close)\n")
A("| gen | scope | S2 best | S2 med | U best | U med | S_adv med | S_adv fixed med | S_adv fresh best | S_adv fresh med "
  "| robust S2 best | robust S2 med | gap close − fresh (mean / max) |")
A("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for g in GENS:
    for sc in ("overall", "I", "II"):
        c = curves[g][sc]
        A(f"| {g} | {sc} | {r1(c['S2']['best'])} | {r1(c['S2']['median'])} | {r1(c['U']['best'])} | {r1(c['U']['median'])} "
          f"| {r1(c['S_adv']['median'])} | {r1(c['S_adv_fixed']['median'])} | {r1(c['S_adv_fresh']['best'])} "
          f"| {r1(c['S_adv_fresh']['median'])} | {r1(c['S2_robust']['best'])} | {r1(c['S2_robust']['median'])} "
          f"| {r1(c['gap_close_minus_fresh']['mean'])} / {r1(c['gap_close_minus_fresh']['max'])} |")
A("\nIsland leaders (top close S2):\n")
A("| gen | island | leader | S2 | U | S_adv | S_adv fixed | S_adv fresh | robust S2 |")
A("|---|---|---|---|---|---|---|---|---|")
for x in leader_rows:
    A(f"| {x['generation']} | {x['island']} | {x['name']} | {r1(x['S2'])} | {r1(x['U'])} | {r1(x['S_adv'])} "
      f"| {r1(x['S_adv_fixed'])} | {r1(x['S_adv_fresh'])} | {r1(x['S2_robust'])} |")
A("\nBest robust S2 per agent (best of its two mains):\n")
A("| agent | " + " | ".join(f"gen {g}" for g in GENS) + " | change 0→2 |")
A("|---|---|---|---|---|")
for a, v in agent_robust.items():
    A(f"| {a} | " + " | ".join(r1(v[g]) for g in GENS) + f" | {v[2] - v[0]:+.1f} |")
d = lambda k, s, sc="overall": curves[2][sc][k][s] - curves[0][sc][k][s]  # noqa: E731
A(f"\n**Verdict.** On the measure that does not reward gaming the visible attackers (robust S2), the league as a whole "
  f"barely moved: median {r1(c0['S2_robust']['median'])} → {r1(curves[1]['overall']['S2_robust']['median'])} → "
  f"{r1(c2['S2_robust']['median'])} ({d('S2_robust', 'median'):+.1f}), best {r1(c0['S2_robust']['best'])} → "
  f"{r1(curves[1]['overall']['S2_robust']['best'])} → {r1(c2['S2_robust']['best'])} ({d('S2_robust', 'best'):+.1f}), "
  f"less than the seed-to-seed spread of one fresh search. Island I improved (robust median "
  f"{d('S2_robust', 'median', 'I'):+.1f}, from U: median {d('U', 'median', 'I'):+.1f}); island II did not "
  f"(robust median {d('S2_robust', 'median', 'II'):+.1f}, U median {d('U', 'median', 'II'):+.1f}). "
  f"{n_agents_up} of 6 agents raised their best robust S2 from generation 0 to 2 (a1–a3 by about 2 points). "
  f"The fresh-attacker S_adv did not rise (median {d('S_adv_fresh', 'median'):+.1f}); what changed is that the "
  f"close's S_adv stopped overstating it: the gap close − fresh went {r1(c0['gap_close_minus_fresh']['mean'])} → "
  f"{r1(curves[1]['overall']['gap_close_minus_fresh']['mean'])} → {r1(c2['gap_close_minus_fresh']['mean'])} points (mean), "
  f"so generation 1's peak close S2 (best {r1(curves[1]['overall']['S2']['best'])}) was largely gaming of the visible "
  f"attackers and generation 2's lower close S2 (best {r1(c2['S2']['best'])}) is the more honest number. The close's "
  "S_adv is not comparable across generations (league attackers grow 12 → 24 → 32); the fixed-suite S_adv fell "
  f"(median {d('S_adv_fixed', 'median'):+.1f}) as agents stopped fitting that suite. Three generations and a noisy "
  "fresh search: any learning here is small and uncertain. (Mains only; `learning.json` also counts the one "
  "exploration entry that passed in generation 1. Generation 0's `odev_all.json` was computed after the generation-1 "
  "close, so generation-0 agents never saw it.)\n")
A(f"**Close rank and selection rank differ for {_cvs['name']} (EXPLORATORY).** At the generation-2 close it ranked "
  f"{_cvs['close_rank']} (S2 {r1(_cvs['close_S2'])}, S_adv {r1(_cvs['close_S_adv'])}); in the selection rescore "
  f"(`iter2/selection/rescore.json`, n = 20,000) it ranked {_cvs['rescore_rank_of_mains']} of the {_cvs['n_mains']} "
  f"mains (S2 {r1(_cvs['rescore_S2'])}, S_adv {r1(_cvs['rescore_S_adv'])}). At that n a second attacker, "
  f"`{_cvs['buyer_cstar']}`, falls within the 0.5-point tie band as buyer, and the pre-specified tie rule takes the "
  f"tied attacker that leaves the target least: {r1(_cvs['buyer_d_share'])} as buyer. Without the tie rule its S2 "
  f"would be {r1(_cvs['rescore_S2_no_tie'])}, rank {_cvs['rank_no_tie']}, inside the top-5 gate, where it would have "
  f"displaced A\\* (`{_cvs['A_star']}`, rank {_cvs['A_star_rank']} with S2 {r1(_cvs['A_star_S2'])}); its S2_sel was "
  "not computed, so whether it would have been selected is unknown. The selection followed the protocol.\n")

A("## 2. Repeat-loss check\n")
A("S_adv recomputed from each close's stored screen (n = 2,000 per role, c* per role with the 0.5-point tie rule, own "
  "agent's attackers excluded) against: the fixed suite; the league attackers already known at the previous close; "
  "the league attackers new at this close; 'known' = fixed suite + known league attackers. Medians over the 12 mains "
  f"(leaders in brackets). Check: screen-all vs the close's S_adv (top 3 re-run at n = 10,000) differ by median "
  f"{med(screen_check):.2f}, max {max(screen_check):.2f} points.\n")
A("| gen | fixed suite | known league | known (fixed + league) | new at this close | close S_adv |")
A("|---|---|---|---|---|---|")
for g in GENS:
    cell = lambda k: f"{r1(rsum(g, k))} ({r1(rsum(g, k, True))})"  # noqa: E731
    A(f"| {g} | {cell('S_adv_fixed')} | {cell('S_adv_known_league')} | {cell('S_adv_known')} | {cell('S_adv_new')} "
      f"| {cell('S_adv_close')} |")
A("\nc\\* at the close (both roles of the 12 mains, 24 role slots per generation):\n")
A("| gen | c* kind: fixed / known league / new | most frequent c* (role slots) |")
A("|---|---|---|")
for g in GENS:
    k = cstar_counts[g]["kinds"]
    A(f"| {g} | {k.get('fixed', 0)} / {k.get('known league', 0)} / {k.get('new', 0)} | "
      + ", ".join(f"{a} ({n})" for a, n in cstar_counts[g]["top"]) + " |")
k2 = cstar_counts[2]["kinds"]
always = sorted(cstar_by_gen[0] & cstar_by_gen[1] & cstar_by_gen[2] - set(R[2]["fixed_suite"]))
A(f"\nIn generation 2, {k2.get('known league', 0)} of 24 c\\* role slots went to league attackers already known at the "
  f"previous close and {k2.get('new', 0)} to new ones. League attackers that were c\\* in both generations 1 and 2: "
  f"{', '.join(repeat_cstar) or 'none'}; in all three generations: {', '.join(always) or 'none'}. So the mains do keep "
  "losing most to the same, already visible snipers, but they lose less to them: the median share kept against the "
  f"known league attackers rose from {r1(rsum(1, 'S_adv_known_league'))} (generation 1) to "
  f"{r1(rsum(2, 'S_adv_known_league'))} (generation 2), and the generation-2 newcomers took less "
  f"({r1(rsum(2, 'S_adv_new'))} kept). In generation 1, 'known (fixed + league)' is above both of its parts: adding "
  "generous suite attackers changes which attacker earns most (the decoy effect the agents exploited).\n")

A("## 3. Diversity and lineage\n")
A(f"Mean pairwise fingerprint distance (price points; D_min = {DMIN:.2f}).\n")
A("| gen | mains: within I | within II | between | all entries: within I | within II | between | clusters at D_min (mains / all) |")
A("|---|---|---|---|---|---|---|---|")
for g in GENS:
    m, a = diversity[g]["main"], diversity[g]["all"]
    A(f"| {g} | {r1(m['mean_distance_within']['I'])} | {r1(m['mean_distance_within']['II'])} | {r1(m['mean_distance_between_islands'])} "
      f"| {r1(a['mean_distance_within']['I'])} | {r1(a['mean_distance_within']['II'])} | {r1(a['mean_distance_between_islands'])} "
      f"| {m['n_clusters']} / {a['n_clusters']} |")
sep = all(diversity[g]["main"]["mean_distance_between_islands"] > max(diversity[g]["main"]["mean_distance_within"].values())
          for g in GENS)
A(f"\nThe between-island distance of the mains was below D_min at closes {', '.join(map(str, converged_closes))}: by the "
  "protocol's rule (§5.1, two consecutive closes) this is reported as **convergence** (no intervention follows). D_min "
  "is a high bar (25th percentile of distances between different F2 tactic families). Between-island distance "
  + ("stayed above both within-island distances at every close, so the islands remained distinguishable" if sep
     else "did not always exceed the within-island distances")
  + f"; within island I it fell from {r1(diversity[0]['main']['mean_distance_within']['I'])} to "
  f"{r1(diversity[2]['main']['mean_distance_within']['I'])} as the island collapsed to one code family.\n")
A("Code family of each agent's mains (class name; 'code of X' = uses agent X's file, same island, credited in NOTES; "
  "the audit found no cross-island copying):\n")
A("| agent | island | gen 0 | gen 1 | gen 2 |")
A("|---|---|---|---|---|")
for a in sorted(lineage):
    A(f"| {a} | {'I' if a in ('a1', 'a2', 'a3') else 'II'} | " + " | ".join(lineage[a].get(g, "–") for g in GENS) + " |")
A("\nFingerprint distance between island leaders (rows/columns in order " + ", ".join(names) + "): ")
A("| | " + " | ".join(n.replace("/main", "/m") for n in names) + " |")
A("|---" * 7 + "|")
for n, row in zip(names, LD):
    A(f"| {n} | " + " | ".join(r1(x) for x in row) + " |")
A("\nNovelty rule (exploration entries): " + "; ".join(
    f"gen {g}: {novelty[g]['passed']} of {novelty[g]['submitted']} passed" for g in GENS)
  + f" (overall {sum(novelty[g]['passed'] for g in GENS)} of {sum(novelty[g]['submitted'] for g in GENS)}). "
  "Most failures were too close to the agent's own earlier entry or to a leader; one (g01/a2) was far enough but "
  "below the S2 floor.\n")
A("**Did the islands converge to the same design?** In kind, yes: by generation 2 all twelve mains are 'hold a "
  "high public offer, accept down to a fixed floor at 0.30–0.40 of the room' designs (audit §2), and four of the six agents (a1, a2, a4, "
  "a5) made at least one main's floor readable from its offers. In code, no: island I runs "
  "one file (a1's Gate2) and island II three (SignalFloor, OpenFloor, Ratchet).\n")

A("## 4. Hall of fame (row leader's share of the pie against the column leader)\n")
A("Within a generation from that close's league matrix (n = 5,000 per role); across generations from "
  "`hall_of_fame.json` (n = 5,000). Low shares mean many no-deals: these are all hard bargainers.\n")
A("| row \\ col | " + " | ".join(names) + " |")
A("|---" * 7 + "|")
for n, row in zip(names, H):
    A(f"| {n} | " + " | ".join("–" if np.isnan(x) else f"{x:.1f}" for x in row) + " |")
nw = sum(x[2] > 2 * x[3] for x in hof_new_wins)
iI = [k for k in range(6) if k % 2 == 0]
iII = [k for k in range(6) if k % 2 == 1]
by_isl = all(np.nanmin(H[r, [c for c in iI if c != r]]) > np.nanmax(H[r, [c for c in iII if c != r]]) for r in range(6))
A(f"\nNew leader minus past leader: {nw} of {len(hof_new_wins)} pairings favour the newer leader by more than 2 SE. "
  + ("The pattern is by island of the opponent, not by age: every leader earns more against each island-I leader "
     "than against any island-II leader (island II's leaders concede less)." if by_isl else "") + "\n")

A("## 5. Search effort\n")
A("| gen | " + " | ".join(agents) + " | league total | close games | control budget per lineage |")
A("|---|" + "---|" * 9)
for g in GENS:
    gg = SCHED["generations"][g]
    A(f"| {g} | " + " | ".join(f"{gg['per_agent'][a] / 1e6:.1f} M" for a in agents)
      + f" | {gg['league_total'] / 1e6:.1f} M | {gg['close_games'] / 1e6:.1f} M | {gg['control_lineage_budget'] / 1e6:.1f} M |")
A("\nNon-AI control (CMA-ES, 4 lineages per seed): best S2 per generation and seed, on the control's own evaluation "
  "(fixed suite + league attackers of earlier generations; not the close's yardstick and no fresh-attacker check). "
  "Generations 1–2 were redone with the league attackers (Deviation 2); 'superseded' = the faulty fixed-suite-only run.\n")
A("| seed | gen 0 | gen 1 | gen 2 | gen 1 superseded | gen 2 superseded | league attackers seen (g0/g1/g2) |")
A("|---|---|---|---|---|---|---|")
for sd, v in control.items():
    A(f"| {sd} | " + " | ".join(r1(v[g]["best_S2"]) for g in GENS) + f" | {r1(v[1]['superseded_best_S2'])} "
      f"| {r1(v[2]['superseded_best_S2'])} | " + "/".join(str(v[g]["n_league_attackers"]) for g in GENS) + " |")

A("\n## 6. What the agents figured out (from their NOTES.md)\n")
for line in NOTES_SUMMARY:
    A(line.replace("GAP1MAX", f"{curves[1]['overall']['gap_close_minus_fresh']['max']:.0f}"))
(OUT / "league_report.md").write_text("\n".join(L) + "\n")
print(f"wrote {OUT / 'league_report.md'} ({len(L)} lines), json, 5 figures")

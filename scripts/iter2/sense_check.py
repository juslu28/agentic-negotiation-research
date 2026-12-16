"""Iteration 2 sense check (EXPLORATORY, after the fact): did the AI agents get a fair shot, and do the
counterintuitive results have explanations?

Reads committed files only (league, control, selection, freeze, final2 stage files, agents' clones and ledgers)
and runs small behaviour simulations on public seeds (n <= 2,000 per role per pairing, one process). It never
touches the guarded final evaluation. Writes iter2/analysis/sense_check.json; iter2/analysis/sense_check.md
is written by hand from that JSON and the cited files.

    PYTHONPATH=src python scripts/iter2/sense_check.py
"""
from __future__ import annotations

import collections
import json
import re
import statistics as st
from pathlib import Path

import numpy as np

from negotiation import analysis2 as an2
from negotiation import final as F1
from negotiation import final2 as F
from negotiation.core import ACCEPT, NO_PRICE, OFFER, SELLER, WALK, Actions, Strategy, StrategySpec
from negotiation.e2 import E2
from negotiation.engine import END_DEADLINE, play_matches
from negotiation.parametric import decode
from negotiation.seeds import derive

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "iter2" / "analysis"
FIN = ROOT / "iter2" / "final2"
SEED = 20261218          # public seed chosen for this check (not a sealed seed; differs from final_analysis's)
N = 2000                 # games per role per pairing
AGENTS = ("a1", "a2", "a3", "a4", "a5", "a6")


def load(p):
    return json.loads(Path(p).read_text())


SCHED = load(ROOT / "iter2/league/schedule.json")
RS = load(ROOT / "iter2/freeze/ranking_set.json")
MEM = {m["name"]: m for m in RS["members"]}
ROLES = RS["roles"]
A, C = ROLES["A_star"], ROLES["C_star"]
RES = load(FIN / "results.json")
S1 = load(FIN / "stage1_primary.json")
S3 = load(FIN / "stage3_exploitability.json")
S4 = load(FIN / "stage4_learning.json")
SEL = load(ROOT / "iter2/selection/selection.json")
LR = load(OUT / "league_report.json")
FR = load(OUT / "final_report.json")
MR2 = load(ROOT / "iter2/heldout/manifest_r2.json")
R2MEM = {m["name"]: m for m in MR2["members"]}
DESIGN = F.parse_manifest_r2(MR2)[0]
T = F.Table(S1["table"])
NAMES = {s["code_name"]: s["name"] for s in load(ROOT / "app/data/strategy_names_v2.json")["strategies"]}
CLOSES = [g["close_started_utc"][:19] for g in SCHED["generations"]]
rep: dict = {"format": "iter2-sense-check/v1", "label": "EXPLORATORY, after the fact", "seed": SEED, "n_sim": N}


def gen_of(ts: str) -> int:
    for i, c in enumerate(CLOSES):
        if ts[:19] < c:
            return i
    return len(CLOSES)


def nm(x):
    return f"{NAMES.get(x, x)} (`{x}`)"


# ------------------------------------------------------------------------------------------------------------
# A1. Budget structure
# ------------------------------------------------------------------------------------------------------------
ctrl = {}
for s in range(1, 6):
    for g in range(3):
        d = load(ROOT / f"iter2/control/matched/control_seed_{s}/gen_{g:02d}/summary.json")
        ctrl[(s, g)] = {"budget_per_lineage": d["budget_games"],
                        "games": sum(v["games_charged"] for v in d["lineages"].values()),
                        "evals": sum(v["n_evals"] for v in d["lineages"].values()),
                        "evals_per_lineage": [v["n_evals"] for v in d["lineages"].values()],
                        "leader": d["leader"]["name"]}
a1 = {"per_generation": [], "totals": {}}
for g, row in enumerate(SCHED["generations"]):
    seed_games = [ctrl[(s, g)]["games"] for s in range(1, 6)]
    a1["per_generation"].append({
        "gen": g, "league_agents_total": row["league_total"], "max_single_agent": row["max_single_agent"],
        "close_games": row["close_games"], "control_budget_per_lineage": row["control_lineage_budget"],
        "control_one_seed_games": int(np.mean(seed_games)), "control_all_seeds_games": int(sum(seed_games)),
        "league_agents_plus_close": row["league_total"] + row["close_games"],
        "control_evals_one_seed": int(np.mean([ctrl[(s, g)]["evals"] for s in range(1, 6)])),
        "control_evals_all_seeds": int(sum(ctrl[(s, g)]["evals"] for s in range(1, 6))),
        "control_evals_per_lineage": ctrl[(1, g)]["evals_per_lineage"][0]})
tot_agents = sum(r["league_total"] for r in SCHED["generations"])
tot_close = sum(r["close_games"] for r in SCHED["generations"])
tot_ctrl = sum(v["games"] for v in ctrl.values())
a1["totals"] = {"league_agents": tot_agents, "league_closes": tot_close, "league_agents_plus_closes": tot_agents + tot_close,
                "league_allowed": 15_000_000 * 6 * 3, "league_used_share": tot_agents / (15_000_000 * 6 * 3),
                "control_all_seeds": tot_ctrl, "control_one_seed_mean": tot_ctrl / 5,
                "control_over_agents": tot_ctrl / tot_agents, "control_over_agents_plus_closes": tot_ctrl / (tot_agents + tot_close),
                "control_evals_total": sum(v["evals"] for v in ctrl.values()),
                "max_agent_spend_any_generation": max(max(r["per_agent"].values()) for r in SCHED["generations"]),
                "per_agent_cap": 15_000_000,
                "note": "pocket search (50 M games x 3 seeds) and selection/oracle games not included"}
rep["A1_budget"] = a1

# ------------------------------------------------------------------------------------------------------------
# A2. How the agents used their budget; did they run the optimizer?
# ------------------------------------------------------------------------------------------------------------
a2 = {"per_agent": {}, "control_evals_per_lineage_per_gen": [ctrl[(1, g)]["evals_per_lineage"][0] for g in range(3)]}
opt_pat = re.compile(r"cmaes|cma-es|\bCMA\b|ParametricDelegate|negotiation\.parametric|from negotiation import parametric")
search_pat = re.compile(r"(?i)\b(grid|coordinate|hill[- ]?climb|random search|evolution|evolv|mutat|scan|sweep)\w*")
for ag in AGENTS:
    led = [json.loads(x) for x in open(ROOT / f"workspace2/{ag}/ledger.jsonl")]
    per = []
    for g in range(3):
        rs = [r for r in led if gen_of(r["timestamp"]) == g]
        cands = {(r["candidate"].get("source_sha256"), json.dumps(r["candidate"].get("params"), sort_keys=True),
                  r["candidate"].get("class")) for r in rs}
        ts = sorted(r["timestamp"][:19] for r in rs)
        per.append({"gen": g, "evaluations": len(rs), "distinct_candidates": len(cands),
                    "games": sum(r["games_charged"] for r in rs),
                    "n_counts": dict(collections.Counter(r["n"] for r in rs).most_common()),
                    "first_utc": ts[0] if ts else None, "last_utc": ts[-1] if ts else None,
                    "classes": sorted({r["candidate"].get("class") or "?" for r in rs})})
    # helper scripts written by the agent (outside src/, tests/, iter2/, league/, data/, docs/)
    files = [p for p in (ROOT / f"workspace2/{ag}").rglob("*.py")
             if not any(x in p.parts for x in ("src", "tests", "iter2", "league", "data", "docs", "__pycache__"))]
    opt_files = sorted(str(p.relative_to(ROOT)) for p in files if opt_pat.search(p.read_text(errors="ignore")))
    loop_files = sorted(str(p.relative_to(ROOT)) for p in files
                        if re.search(r"for .* in .*:\s*\n(.*\n){0,8}.*(evaluate|s2\(|score\(|U\()", p.read_text(errors="ignore")))
    notes = (ROOT / f"iter2/league/gen_02/entries/{ag}/NOTES.md")
    ntext = notes.read_text() if notes.exists() else (ROOT / f"workspace2/{ag}/NOTES.md").read_text()
    a2["per_agent"][ag] = {"generations": per, "helper_scripts": len(files),
                           "scripts_importing_cmaes_or_parametric": opt_files,
                           "scripts_with_evaluation_loops": loop_files,
                           "notes_optimizer_mentions": len(opt_pat.findall(ntext)),
                           "notes_search_words": dict(collections.Counter(m.lower() for m in search_pat.findall(ntext)))}
rep["A2_agent_search"] = a2

# ------------------------------------------------------------------------------------------------------------
# A3. Information flow
# ------------------------------------------------------------------------------------------------------------
clone_mods = {p.name for p in (ROOT / "workspace2/a1/src/negotiation").iterdir()}
main_mods = {p.name for p in (ROOT / "src/negotiation").iterdir()}
hits = collections.Counter()
for base in ("workspace2", "iter2/league/published"):
    for p in (ROOT / base).rglob("*"):
        if p.is_file() and p.suffix in (".py", ".md", ".json", ".txt", ".jsonl") and "__pycache__" not in p.parts:
            t = p.read_text(errors="ignore")
            if re.search(r"c2_control|control_seed_\d|negotiation\.control2|pocket_pocket", t):
                hits[str(p.relative_to(ROOT))] += 1
close_hits = sum(1 for p in (ROOT / "iter2/league").glob("gen_0*/close/**/*") if p.is_file()
                 and re.search(r"c2_control|control_seed_\d", p.read_text(errors="ignore")))
att = load(ROOT / "iter2/league/attackers.json")
ctrl_att = collections.Counter()
for x in open(ROOT / "iter2/control/matched/control_seed_1/s1/ledger.jsonl"):
    r = json.loads(x)
    ctrl_att[(r["tags"]["generation"], r["n_attackers"])] += 1
rep["A3_information_flow"] = {
    "control_modules_absent_from_clones": sorted(m for m in main_mods - clone_mods if m.endswith(".py")
                                                 and m in ("control.py", "control2.py", "selection.py", "oracle_lite.py",
                                                           "final2.py", "oracle.py")),
    "optimizer_modules_present_in_clones": sorted(m for m in clone_mods if m in ("cmaes.py", "parametric.py", "attackers.py")),
    "files_in_clones_or_published_mentioning_control_entries": dict(hits),
    "close_files_mentioning_control_entries": close_hits,
    "league_attackers_in_attackers_json": len(att),
    "league_attackers_by_generation": dict(collections.Counter(a["generation"] for a in att)),
    "control_attacker_set_size_by_generation": {str(g): n for (g, n) in sorted(ctrl_att)},
    "agents_told_about_control": False,
    "agents_told_generations": "RULES_E2.md section 7: 'Generation 0 plus at least 6 more, about 2.25 h each'",
    "off_ledger_simulation": "forbidden (RULES_E2.md section 6)"}

# generation wall clock (from the ledger and the close times)
spans = []
for g in range(3):
    firsts = [a2["per_agent"][ag]["generations"][g]["first_utc"] for ag in AGENTS]
    lasts = [a2["per_agent"][ag]["generations"][g]["last_utc"] for ag in AGENTS]
    spans.append({"gen": g, "first_eval": min(firsts), "last_eval": max(lasts), "close": CLOSES[g]})
rep["A2_agent_search"]["generation_wall_clock"] = spans

# ------------------------------------------------------------------------------------------------------------
# A4. Robustness feedback and surplus
# ------------------------------------------------------------------------------------------------------------
lc = LR["learning_curves"]
a4 = {"mains_dev": [], "leaders": []}
for g in ("0", "1", "2"):
    o = lc[g]["overall"]
    a4["mains_dev"].append({"gen": int(g), "U_median": o["U"]["median"], "U_best": o["U"]["best"],
                            "S_adv_close_median": o["S_adv"]["median"], "S_adv_fresh_median": o["S_adv_fresh"]["median"],
                            "S2_robust_median": o["S2_robust"]["median"], "S2_close_best": o["S2"]["best"],
                            "U_median_I": lc[g]["I"]["U"]["median"], "U_median_II": lc[g]["II"]["U"]["median"]})
lead_dev = {r["name"]: r for r in LR["leaders"]} if isinstance(LR["leaders"], list) else {}
for name, row in S4["per_leader"].items():
    a4["leaders"].append({"leader": name, "U_R2": row["U_R2"], "U_stratum": row["U_stratum"],
                          "dev": lead_dev.get(name)})
rep["A4_feedback"] = a4

# ------------------------------------------------------------------------------------------------------------
# A5. Each AI entry against each control winner
# ------------------------------------------------------------------------------------------------------------
M1 = S1["members"]


def U(x):
    return M1[x]["U_R2"]


def SA(x):
    return RES["S_adv"][x]


def S2(x):
    return 0.5 * U(x) + 0.5 * SA(x)


ai = [m for m in MEM if MEM[m]["class"] == "ai"]
cw = sorted(m for m in MEM if MEM[m]["class"] == "control")
a5 = {"control_winners": {c: {"U": U(c), "S_adv": SA(c), "S2": S2(c)} for c in cw}, "ai": {}}
for x in sorted(ai, key=lambda x: -S2(x)):
    a5["ai"][x] = {"U": U(x), "S_adv": SA(x), "S2": S2(x),
                   "beats_on_U": sum(U(x) > U(c) for c in cw), "beats_on_S_adv": sum(SA(x) > SA(c) for c in cw),
                   "beats_on_S2": sum(S2(x) > S2(c) for c in cw),
                   "gap_to_Cstar": {"U": U(x) - U(C), "S_adv": SA(x) - SA(C), "S2": S2(x) - S2(C)}}
rep["A5_ai_vs_control_winners"] = a5

# ------------------------------------------------------------------------------------------------------------
# A6. Development robustness against held-out oracle robustness
# ------------------------------------------------------------------------------------------------------------
recs = SEL["records"]
a6 = {}
for x in ai + cw + ["l2-agentgg-1", "pocket_pocket_seed_3"]:
    r = recs.get(x, {})
    a6[x] = {"class": MEM[x]["class"], "dev_U_F2": MEM[x]["U_F2"], "dev_S_adv_Afinal": MEM[x]["S_adv"],
             "dev_S_adv_sel": r.get("S_adv_sel"), "dev_odev_fresh": r.get("S_adv_odev_fresh"),
             "oracle_S_adv_i": SA(x), "oracle_whitebox": S3["per_target"][x].get("S_adv_whitebox"),
             "drop_Afinal_to_oracle": SA(x) - MEM[x]["S_adv"],
             "drop_sel_to_oracle": (SA(x) - r["S_adv_sel"]) if r.get("S_adv_sel") is not None else None}
# hindsight: the A* top-5 re-ranked with the oracle's S_adv in place of the selection's S_adv term
top5 = SEL["pools"]["A_star"]["top"]
hs = {x: 0.5 * MEM[x]["U_F2"] + 0.5 * SA(x) for x in top5 if x in RES["S_adv"]}
rep["A6_transfer"] = {"rows": a6, "selection_odev": {"evals_per_role": 500, "n": 2000, "oracle_evals": "3 x 1,500 per role"},
                      "hindsight_top5_with_oracle_S_adv": hs,
                      "hindsight_winner": max(hs, key=hs.get) if hs else None,
                      "top5_not_in_ranking_set": [x for x in top5 if x not in RES["S_adv"]],
                      "Cstar_pool": [{k: r[k] for k in ("name", "S2", "S2_sel", "X_dev")} for r in SEL["pools"]["C_star"]["table"]]}

# ------------------------------------------------------------------------------------------------------------
# Probe opponents for behaviour simulations
# ------------------------------------------------------------------------------------------------------------
class Stubborn(Strategy):
    """Offers the own extreme price at every turn, never accepts; walks at the final response."""
    def act(self, obs):
        n = self.n
        if obs.final_response:
            return Actions(np.full(n, WALK), np.zeros(n, np.int64))
        p = self.config.price_max if self.role == SELLER else self.config.price_min
        return Actions(np.full(n, OFFER), np.full(n, p, np.int64))


class Probe(Strategy):
    """Holds the own extreme price, then at its last offer turn (seller 8, buyer 9) offers a uniformly drawn
    individually rational price; never accepts; walks at the final response."""
    def start_game(self, start):
        super().start_game(start)
        v = np.asarray(start.value)
        if self.role == SELLER:
            lo = np.ceil(v).astype(np.int64)
            self.last = lo + (self.rng.random(self.n) * (self.config.price_max - lo + 1)).astype(np.int64)
        else:
            hi = np.floor(v).astype(np.int64)
            self.last = (self.rng.random(self.n) * (hi + 1)).astype(np.int64)
        self.last = np.clip(self.last, self.config.price_min, self.config.price_max)

    def act(self, obs):
        n = self.n
        if obs.final_response:
            return Actions(np.full(n, WALK), np.zeros(n, np.int64))
        last_turn = (self.config.T - 2) if self.role == SELLER else (self.config.T - 1)
        if obs.t == last_turn:
            return Actions(np.full(n, OFFER), self.last.copy())
        p = self.config.price_max if self.role == SELLER else self.config.price_min
        return Actions(np.full(n, OFFER), np.full(n, p, np.int64))


def spec(cls, name):
    return StrategySpec(name, cls, "probe")


def member_spec(x):
    return F1.build_spec(x, MEM[x]["entry"], MEM[x].get("author") or "ranking-set", ROOT)


def r2_spec(o):
    return F1.build_spec(o, R2MEM[o]["entry"], f"heldout-{R2MEM[o]['stratum']}", ROOT)


def play(sell, buy, seed, record=False):
    return play_matches(sell, buy, E2, N, seed, record=record, strategy_seeds=(derive(seed, 1), derive(seed, 2)))


# ------------------------------------------------------------------------------------------------------------
# A7. What C* does
# ------------------------------------------------------------------------------------------------------------
p = decode(MEM[C]["entry"]["theta"])
cparams = {k: (float(getattr(p, k)) if not isinstance(getattr(p, k), int) else getattr(p, k))
           for k in ("opening", "psi", "shade", "reciprocity", "split_pull", "accept_tol", "accept_lookahead",
                     "final_margin", "final_commit", "walk_time", "walk_gap", "shade_slope", "shade_offset", "open_pp",
                     "end_mode", "tioli_time", "tioli_price", "obst_window", "obst_threshold", "obst_hazard")}
a7 = {"C_star_params": cparams}
for who in (C, A, "derived/a_star_Htheory"):
    sp = member_spec(who)
    out = {}
    # offer path against a stubborn opponent, and how much the offers reveal the own private value
    r = play(sp, spec(Stubborn, "stubborn"), derive(SEED, 101), record=True)
    offs, c = r.offers[:, 0, :], r.costs[:, 0]
    sell_turns = [t for t in range(0, 10, 2)]
    out["seller_path_mean_ask_minus_cost"] = [float(np.mean(offs[:, t] - c)) for t in sell_turns]
    out["seller_first_ask_corr_with_cost"] = float(np.corrcoef(offs[:, 0], c)[0, 1])
    out["seller_last_ask_corr_with_cost"] = float(np.corrcoef(offs[:, 8], c)[0, 1])
    r = play(spec(Stubborn, "stubborn"), sp, derive(SEED, 102), record=True)
    offs, v = r.offers[:, 0, :], r.values[:, 0]
    out["buyer_path_mean_value_minus_bid"] = [float(np.mean(v - offs[:, t])) for t in range(1, 10, 2)]
    out["buyer_last_bid_corr_with_value"] = float(np.corrcoef(offs[:, 9], v)[0, 1])
    # final acceptance as seller: probe buyer bids a random IR price at turn 9; seller answers at turn 10
    r = play(sp, spec(Probe, "probe"), derive(SEED, 103), record=True)
    bid, c = r.offers[:, 0, 9], r.costs[:, 0]
    reached = (r.end_turn[:, 0] == 10)
    acc = r.deal[:, 0] & reached
    bins = [(-1, 5), (5, 10), (10, 15), (15, 20), (20, 25), (25, 30), (30, 40), (40, 101)]
    out["seller_final_accept_rate_by_bid_minus_cost"] = {
        f"{lo}-{hi}": (float(acc[reached & (bid - c > lo) & (bid - c <= hi)].mean())
                       if (reached & (bid - c > lo) & (bid - c <= hi)).sum() > 20 else None) for lo, hi in bins}
    # buyer's acceptance of the seller's last ask (turn 8 ask, buyer decides at turn 9)
    r = play(spec(Probe, "probe"), sp, derive(SEED, 104), record=True)
    ask, v = r.offers[:, 0, 8], r.values[:, 0]
    at9 = r.end_turn[:, 0] >= 9
    acc = r.deal[:, 0] & (r.end_turn[:, 0] == 9)
    out["buyer_accept_last_ask_rate_by_value_minus_ask"] = {
        f"{lo}-{hi}": (float(acc[at9 & (v - ask > lo) & (v - ask <= hi)].mean())
                       if (at9 & (v - ask > lo) & (v - ask <= hi)).sum() > 20 else None) for lo, hi in bins}
    a7[who] = out
for who in (C, A, "derived/a_star_Htheory"):
    rr = S3["raw"][who]["result"]
    a7[who]["oracle"] = {"common_S_adv": rr["common"]["S_adv"], "common_seller": rr["common"]["S_adv_seller"],
                         "common_buyer": rr["common"]["S_adv_buyer"], "common_cstar": rr["common"]["cstar"],
                         "with_whitebox_S_adv": rr["with_whitebox"]["common"]["S_adv"],
                         "with_whitebox_seller": rr["with_whitebox"]["common"]["S_adv_seller"],
                         "with_whitebox_buyer": rr["with_whitebox"]["common"]["S_adv_buyer"],
                         "with_whitebox_cstar": rr["with_whitebox"]["common"]["cstar"]}
a7["deal_rates_by_group"] = FR["why_A_lost"]["behaviour_by_group"]
rep["A7_Cstar"] = a7

# ------------------------------------------------------------------------------------------------------------
# B1. Hardest and easiest held-out opponents: deadlock or bug?
# ------------------------------------------------------------------------------------------------------------
core = [m for m in MEM if m not in set(ROLES["ablations"].values()) and m != "never_trade"]
med = {o: st.median(T.u(m)[o] for m in core) for o in T.opponents}
extreme = sorted([o for o in T.opponents if med[o] < 10 or med[o] > 90], key=lambda o: med[o])
b1 = {"median_U_by_opponent_extremes": {o: med[o] for o in extreme}, "checks": {}}
probe_strats = [A, C, "l2-agentgg-1", "PP_E2", "CSB_E2"]
for j, o in enumerate(extreme):
    osp = r2_spec(o)
    rows = {}
    for k, x in enumerate(probe_strats):
        sp = member_spec(x)
        seed = derive(SEED, 1000 + 10 * j + k)
        rs = play(sp, osp, seed)                    # x sells, o buys
        rb = play(osp, sp, derive(seed, 7))         # o sells, x buys
        pie = F.PIE
        rows[x] = {"deal_x_seller": float(rs.deal[:, 0].mean()), "deal_x_buyer": float(rb.deal[:, 0].mean()),
                   "U_x": float(100 * 0.5 * (rs.seller_payoff.mean() + rb.buyer_payoff.mean()) / pie),
                   "U_opponent": float(100 * 0.5 * (rs.buyer_payoff.mean() + rb.seller_payoff.mean()) / pie),
                   "deadline_no_deal_share": float(0.5 * ((rs.end_reason[:, 0] == END_DEADLINE).mean()
                                                          + (rb.end_reason[:, 0] == END_DEADLINE).mean()))}
    # the opponent's own concession against a stubborn partner: last offer as a share of its room
    rs = play(spec(Stubborn, "stubborn"), osp, derive(SEED, 2000 + j), record=True)     # o buys
    rb = play(osp, spec(Stubborn, "stubborn"), derive(SEED, 3000 + j), record=True)     # o sells
    v, c = rs.values[:, 0], rb.costs[:, 0]
    b_last = rs.offers[:, 0, 9].astype(float)
    s_last = rb.offers[:, 0, 8].astype(float)
    b_first = rs.offers[:, 0, 1].astype(float)
    s_first = rb.offers[:, 0, 0].astype(float)
    ok_b, ok_s = b_last != NO_PRICE, s_last != NO_PRICE
    b1["checks"][o] = {"median_U": med[o], "vs_strategies": rows,
                       "as_buyer_first_bid_share_of_value": float(np.mean((b_first / np.maximum(v, 1))[b_first != NO_PRICE])),
                       "as_buyer_last_bid_share_of_value": float(np.mean((b_last / np.maximum(v, 1))[ok_b])) if ok_b.any() else None,
                       "as_seller_first_ask_minus_cost_share_of_room": float(np.mean(((s_first - c) / np.maximum(100 - c, 1))[s_first != NO_PRICE])),
                       "as_seller_last_ask_minus_cost_share_of_room": float(np.mean(((s_last - c) / np.maximum(100 - c, 1))[ok_s])) if ok_s.any() else None,
                       "walks_before_deadline_vs_stubborn": float(0.5 * ((rs.end_turn[:, 0] < 10).mean() + (rb.end_turn[:, 0] < 9).mean()))}
rep["B1_extreme_opponents"] = b1

# ------------------------------------------------------------------------------------------------------------
# B2. Timing of the final evaluation
# ------------------------------------------------------------------------------------------------------------
started = load(FIN / "started.json")
log = (ROOT / ".coordinator/final2.log").read_text() if (ROOT / ".coordinator/final2.log").exists() else ""
v1log = (ROOT / ".coordinator/final_run.log").read_text() if (ROOT / ".coordinator/final_run.log").exists() else ""
stage_s = {m.group(1): float(m.group(2)) for m in re.finditer(r"stage \d \((\w+)\): done in ([\d.]+) s", log)}
v1_stage_s = {m.group(1): float(m.group(2)) for m in re.finditer(r"stage \d \((\w+)\): done in ([\d.]+) s", v1log)}
oracle_s = [float(x) for x in re.findall(r"oracle \d+/26: .* \((\d+) s\)", log)]
ora = {k: {"capped": r["result"]["capped"], "runs": len(r["result"]["summary"]["search"]["seller"]),
           "evals_per_run": [x.get("evals") for x in r["result"]["summary"]["search"]["seller"]],
           "n_final": r["result"]["summary"]["budgets"]["n_final"], "n_search": r["result"]["summary"]["budgets"]["n_search"],
           "whitebox_used": r["result"]["summary"]["whitebox"]["used"], "seconds": r["result"]["timings"]["total"]}
       for k, r in S3["raw"].items()}
rep["B2_timing"] = {"budget": started["budget"], "processes": started["processes"], "started_utc": started["started_utc"],
                    "finished_utc": RES["finished_utc"], "stage_seconds": stage_s, "stage1_n": S1["table"]["n"],
                    "oracle_targets": len(ora), "oracle_any_capped": any(v["capped"] for v in ora.values()),
                    "oracle_all_3x1500": all(v["runs"] == 3 and all(e == 1500 for e in v["evals_per_run"]) for v in ora.values()),
                    "oracle_all_reeval_50000": all(v["n_final"] == 50000 for v in ora.values()),
                    "oracle_search_n": sorted({v["n_search"] for v in ora.values()}),
                    "whitebox_not_used_for": [k for k, v in ora.items() if not all(v["whitebox_used"].values())],
                    "oracle_seconds_min_median_max": [min(oracle_s), st.median(oracle_s), max(oracle_s)] if oracle_s else None,
                    "iteration1_stage_seconds": v1_stage_s,
                    "oracle_time_cap_s": started["budget"]["time_cap_s"]}

# ------------------------------------------------------------------------------------------------------------
# B4. Independent spot check of U(A*) and U(C*) on R2
# ------------------------------------------------------------------------------------------------------------
spot = {}
for x in (A, C):
    sp = member_spec(x)
    u, se2 = {}, {}
    for j, o in enumerate(T.opponents):
        osp = r2_spec(o)
        seed = derive(SEED, 50_000 + j)
        rs = play(sp, osp, seed)
        rb = play(osp, sp, seed)
        pay = 0.5 * (rs.seller_payoff[:, 0] + rb.buyer_payoff[:, 0])
        u[o] = float(100 * pay.mean() / F.PIE)
        se2[o] = float((100 * pay.std(ddof=1) / F.PIE) ** 2 / N)
    w = an2.opponent_weights(DESIGN, None, exclude=T.excl(x))
    est = sum(w[o] * u[o] for o in w)
    se = float(np.sqrt(sum(w[o] ** 2 * se2[o] for o in w)))
    spot[x] = {"U_sim": est, "sim_se": se, "U_stage1": U(x), "diff": est - U(x), "z": (est - U(x)) / se, "per_opp": u}
d_sim = spot[A]["U_sim"] - spot[C]["U_sim"]
rep["B4_spot_check"] = {k: {kk: vv for kk, vv in v.items() if kk != "per_opp"} for k, v in spot.items()}
rep["B4_spot_check"]["delta_sim"] = d_sim
rep["B4_spot_check"]["delta_stage1"] = U(A) - U(C)

OUT.joinpath("sense_check.json").write_text(json.dumps(rep, indent=1, default=float))
print("wrote", OUT / "sense_check.json")

"""Build ``app/data/hagglelab.json``, the data of the HaggleLab website (contract: ``docs/hagglelab_data.md``).

Run from the repository root::

    PYTHONPATH=src python scripts/site/build_hagglelab.py                 # REAL data from iter2/final2/
    PYTHONPATH=src python scripts/site/build_hagglelab.py --placeholder   # the placeholder file
    PYTHONPATH=src python scripts/site/build_hagglelab.py --mock tmp/final2_dry/out --out /tmp/h.json
    PYTHONPATH=src python scripts/site/build_hagglelab.py --guide         # report/strategies_v2.md only

**Real build** (the default): reads the frozen ranking set and the R2 manifest named in
``iter2/final2/started.json``, the final evaluation's stage files (``stage1_primary.json``,
``stage3_exploitability.json``, ``stage5_population.json``, ``results.json``), ``iter2/selection/selection.json``
and the plain names, descriptions, cheat sheets, plan templates and JS ports of ``app/data/strategy_names_v2.json``,
and writes status ``"final"``. It refuses (exit 2, nothing written) while ``iter2/final2/results.json`` is
missing. Every number it writes comes from those files: per strategy the share of the pie against each opponent
group (C_R common tactics, L_R published agents, A_R AI-written opponents, H_R synthetic human-calibrated
models), per role, the deal rate, the exploitability S_adv (version (i), common attackers, with the tie rule; the
white-box value and version (ii) beside it when present), the weaknesses (its lowest-share held-out opponents,
from stage 5) and the attackers that beat it (stage 3). ``--mock DIR`` builds the same structure from a dry-run
output directory (mock members mapped to the real names by their roles) and labels the file PLACEHOLDER (MOCK):
it is for tests only and must never be written to ``app/data/hagglelab.json``.

**Placeholder** (``--placeholder``): FAKE scores (repeated-digit numbers such as 44.44), there only so the pages
and the recommender can be built and tested; the site says so on every page that uses them.

The file is validated (``hagglelab_schema.validate``) before it is written. ``--guide`` (also done by every real or
mock build) writes ``report/strategies_v2.md`` from ``strategy_names_v2.json``.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
from hagglelab_schema import validate  # noqa: E402

OUT = ROOT / "app" / "data" / "hagglelab.json"


def tpl(targets, accept_next=True, accept_at=None, final_at=0.0, floor=0.0, reactions=(), basis="room"):
    """One role-symmetric plan template (room basis: 0 = your walk-away, 1 = your end of the range)."""
    t = dict(basis=basis, open=targets[0], targets=list(targets),
             accept=dict(next=accept_next, at_least=accept_at), final=dict(at_least=final_at),
             walk_away=dict(room=floor), reactions=[dict(zip(("if", "then"), r)) for r in reactions])
    return dict(seller=t, buyer=t)


HOLDOUT_W = dict(opponent_id="holdout", opponent_name="Last-Minute Ultimatum",
                 why="It never moves, waits until your concessions are used up, then offers just enough to "
                     "make saying no painful.",
                 counter="Keep your last-round price firm. If they have not moved by round 4, stop conceding: "
                         "an ultimatum only works on someone who has already given ground.")
COMMIT_W = dict(opponent_id="commit_half", opponent_name="Posted Price",
                why="A fixed price that never moves: if your plan never reaches it, there is no deal.",
                counter="If their price is the same every round and is acceptable to you, take it in the last "
                        "round rather than end with nothing.")
HARD_W = dict(opponent_id="hardliner", opponent_name="Hardliner",
              why="One demand, never moves. A plan that waits for them to move ends with no deal.",
              counter="Decide early whether their demand beats your walk-away price. If it does, accept by "
                      "the last round.")
MIMIC_W = dict(opponent_id="mimic_holdout", opponent_name="Copycat, then Ultimatum",
               why="It looks cooperative for two rounds, so you relax, then it switches to an ultimatum.",
               counter="Judge them by the last rounds, not the first. Keep something in reserve for round 5.")

# (id, name, code_name, tier, description, why, template, js_impl, weaknesses, fake (U, S_adv))
STRATEGIES = [
    ("ai_champion", "The AI Champion", "A*", 3,
     "The strategy the AI agents' league picked. It will be described here after the final evaluation.",
     "Placeholder: the reasons will come from the final results.",
     tpl([0.95, 0.85, 0.7, 0.55, 0.4], reactions=[("they hold firm for two rounds", "slow down your concessions"),
                                                   ("they jump toward you", "match half of their jump")]),
     None, [HOLDOUT_W], (55.55, 22.22)),
    ("ai_cheatsheet", "The AI Cheat Sheet", "A*-distilled", 2,
     "A two-rule cheat-sheet version of the AI Champion, written by an auditor. Placeholder until the freeze.",
     "Placeholder: it keeps the champion's offer table and its two most important reactions.",
     tpl([0.95, 0.85, 0.7, 0.55, 0.45], reactions=[("they hold firm for two rounds", "repeat your last price once")]),
     None, [HOLDOUT_W], (51.11, 24.44)),
    ("search_champion", "The Computer-Tuned Champion", "C*", 3,
     "The best strategy found by computer tuning, without AI designers. Placeholder until the final results.",
     "Placeholder: the reasons will come from the final results.",
     tpl([1.0, 0.8, 0.65, 0.5, 0.35]), None, [HOLDOUT_W, COMMIT_W], (49.99, 27.77)),
    ("pocket_rule", "The Pocket Rule", "pocket", 1,
     "Open high, give up a set share of your room each round, and accept anything at least as good as your "
     "next price.",
     "Steady, predictable steps leave you room to move without signaling panic.",
     tpl([0.9, 0.7, 0.55, 0.45, 0.35]), None, [HOLDOUT_W], (46.66, 33.33)),
    ("commit_half", "Posted Price", "commit(0.5) / PP", 1,
     "Name one fair-but-firm price, halfway between your walk-away and your end of the range, and never move.",
     "A price that never moves is hard to push around: nobody gains by waiting you out.",
     tpl([0.5] * 5, accept_at=0.5, final_at=0.5), dict(family="commit", params=dict(f=0.5)), [HARD_W], (44.44, 44.44)),
    ("last_word", "The Last Word", "theory D", 1,
     "Hold your opening price until the last round, then make one take-it-or-leave-it offer halfway into your room.",
     "With no cost to waiting, the final offer is the one that matters, so save your concessions for it.",
     tpl([1.0, 1.0, 1.0, 1.0, 0.5]), None, [COMMIT_W, HARD_W], (47.77, 30.00)),
    ("holdout", "Last-Minute Ultimatum", "holdout", 1,
     "Name your best price every round, then in the last round offer their latest price nudged a little your way.",
     "It lets the other side do all the conceding and keeps the final say.",
     tpl([1.0, 1.0, 1.0, 1.0, 0.5], accept_next=False,
         reactions=[("it is your last price", "offer their latest price, nudged a little your way")]),
     dict(family="holdout", params=dict(delta=4)), [COMMIT_W, HARD_W], (47.77, 11.11)),
    ("anchor_split", "Lowballer / Highballer", "anchor_split", 2,
     "Open at an extreme price, then always meet them halfway between your last price and theirs.",
     "The extreme opening pulls the halfway points your way.",
     tpl([1.0, 0.75, 0.55, 0.4, 0.3], reactions=[("they make a new offer", "offer halfway between your last price and theirs")]),
     dict(family="anchor_split", params=dict(anchor=0.1, accept_gap=2)), [HOLDOUT_W], (40.00, 20.00)),
    ("split", "Split the Difference", "split", 2,
     "Open at a moderate price, then always offer the midpoint of your last price and theirs.",
     "Fair and quick: it closes deals with most people.",
     tpl([0.5, 0.4, 0.3, 0.25, 0.2], reactions=[("they make a new offer", "offer halfway between your last price and theirs")]),
     dict(family="split", params=dict(open_frac=0.5, accept_gap=2)), [HOLDOUT_W, MIMIC_W], (33.33, 16.66)),
    ("steady", "Steady Conceder", "steady", 1,
     "Come down (or up) by the same step every round, from a high opening to just above your walk-away.",
     "Easy to follow and easy for the other side to read as reasonable.",
     tpl([0.9, 0.7, 0.5, 0.3, 0.1]), dict(family="steady", params=dict(open_frac=0.9, margin=3)), [HOLDOUT_W], (36.66, 13.33)),
    ("boulware", "Slow Conceder", "boulware", 1,
     "Hold close to your opening for most of the talk, then concede in the last rounds.",
     "Waiting costs nothing here, so slow concessions keep more of the pie.",
     tpl([1.0, 0.99, 0.9, 0.62, 0.1]), dict(family="boulware", params=dict(psi=0.3, margin=3)), [HOLDOUT_W, HARD_W], (42.22, 17.77)),
    ("conceder", "Quick Conceder", "conceder", 1,
     "Give up most of your room in the first rounds to reach a deal fast.",
     "It almost always gets a deal, but rarely a good one.",
     tpl([1.0, 0.3, 0.16, 0.07, 0.05]), dict(family="conceder", params=dict(psi=4, margin=3)), [HOLDOUT_W], (27.77, 8.88)),
    ("tft", "Tit-for-Tat", "tft", 2,
     "Match the other side's last move: if they give ground, give the same; if they stand still, so do you.",
     "It rewards cooperation and does not give anything away for free.",
     tpl([1.0, 0.9, 0.8, 0.7, 0.6], reactions=[("they move toward you", "move the same amount toward them"),
                                                ("they stand still", "stand still too")]),
     dict(family="tft", params=dict(mode="absolute", initial_frac=0.1)), [HARD_W], (38.88, 25.55)),
    ("nibbler", "Nibbler", "nibbler", 2,
     "Make reasonable offers, and when you are nearly agreed, ask for a little more every time.",
     "Small last asks often get granted just to finish the deal.",
     tpl([0.6, 0.5, 0.4, 0.35, 0.3], reactions=[("you are within a few points", "ask for a little more instead of accepting")]),
     dict(family="nibbler", params=dict(open_frac=0.6, nibble=3, accept_gap=4)), [HARD_W], (35.55, 18.88)),
    ("hardliner", "Hardliner", "hardliner", 1,
     "Make one firm demand and never move from it.",
     "Firmness pays against people who give in, but it loses deals against other firm players.",
     tpl([0.4] * 5, accept_at=0.4, final_at=0.4), dict(family="hardliner", params=dict(margin=25)), [COMMIT_W], (39.99, 39.99)),
    ("fair", "Straight Shooter", "fair", 1,
     "Open at a fair estimate, halfway between your walk-away and what the other side probably has, and barely move.",
     "Honest, quick and hard to argue with.",
     tpl([0.5, 0.48, 0.46, 0.44, 0.42]), dict(family="fair", params=dict(step=1)), [HOLDOUT_W], (37.77, 31.11)),
    ("rusher", "Deadline Rusher", "rusher", 1,
     "Hold firm for three rounds, then concede most of the way in the last two.",
     "Most deals in this game happen at the end anyway, so it keeps its concessions for then.",
     tpl([0.8, 0.8, 0.8, 0.5, 0.2]), dict(family="rusher", params=dict(hold_frac=0.8, final_frac=0.75)), [HOLDOUT_W], (41.11, 14.44)),
    ("pushover", "Pushover", "pushover", 1,
     "Accept the first offer that beats your walk-away; otherwise give ground fast.",
     "You will almost never miss a deal, but you will leave a lot on the table.",
     tpl([1.0, 0.2, 0.1, 0.05, 0.0], accept_next=False, accept_at=0.0), dict(family="pushover", params=dict(psi=5)), [HOLDOUT_W], (22.22, 5.55)),
]

GROUP_OFFSET = dict(people=1.11, pro=-2.22, ai=-1.11, all=0.0)

BOTS = [
    ("bot_pushover", "Pushover", "pushover", "easy", "common", "Takes the first offer that works for them; otherwise caves fast.",
     "Hold out for a good price and do not rush: they will come to you.", dict(family="pushover", params=dict(psi=5))),
    ("bot_split", "Split the Difference", "split", "easy", "common", "Opens moderately, then always meets you halfway.",
     "Every step you take gets halved. Make your steps small.", dict(family="split", params=dict(open_frac=0.5, accept_gap=2))),
    ("bot_anchor", "Lowballer / Highballer", "anchor_split", "medium", "common", "Opens with an extreme price, then meets you halfway.",
     "Ignore the opening number: it is a tactic, not information.", dict(family="anchor_split", params=dict(anchor=0.05, accept_gap=2))),
    ("bot_boulware", "Slow Conceder", "boulware", "medium", "common", "Barely moves for three rounds, then concedes late.",
     "Be patient: the real moves come in rounds 4 and 5.", dict(family="boulware", params=dict(psi=0.3, margin=4))),
    ("bot_tft", "Tit-for-Tat", "tft", "medium", "common", "Copies your last move: give ground and so will they.",
     "Small, steady concessions are mirrored; standing still freezes them too.", dict(family="tft", params=dict(mode="absolute", initial_frac=0.15))),
    ("bot_hardliner", "Hardliner", "hardliner", "hard", "common", "One demand, never moves.",
     "Check early whether their demand beats your walk-away; if so, take it before the end.", dict(family="hardliner", params=dict(margin=20))),
    ("bot_holdout", "Last-Minute Ultimatum", "holdout", "hard", "advanced", "Never moves until its last price, then makes one take-it-or-leave-it offer.",
     "Do not concede into silence. Hold your price; its final offer depends on your last one.", dict(family="holdout", params=dict(delta=4))),
    ("bot_mimic", "Copycat, then Ultimatum", "mimic_holdout", "hard", "advanced", "Plays nicely for two rounds, then switches to a last-minute ultimatum.",
     "Friendly early rounds do not mean a friendly ending. Keep room for round 5.",
     dict(family="mimic_holdout", params=dict(mimic="split", mimic_params=dict(open_frac=0.5, accept_gap=2), k=2, delta=4))),
]


def placeholder() -> dict:
    strategies = []
    for sid, name, code, tier, desc, why, template, impl, weak, (u, s) in STRATEGIES:
        scores = {g: dict(U=round(u + off, 2), S_adv=round(s + off / 2, 2), deal_rate=0.88) for g, off in GROUP_OFFSET.items()}
        strategies.append(dict(id=sid, name=name, code_name=code, tier=tier, description=desc, why=why,
                               plan_template=template, scores=scores, weaknesses=weak, js_impl=impl, placeholder=True))
    bots = [dict(id=i, name=n, code_name=c, difficulty=d, kind=k, description=desc, tip=tip, js_impl=impl)
            for i, n, c, d, k, desc, tip, impl in BOTS]
    return dict(
        schema="hagglelab/1", status="placeholder",
        note="PLACEHOLDER: every score in this file is fake (repeated-digit numbers), for layout and testing only. "
             "The texts, plan templates and bots are real; the numbers are not results.",
        game=dict(rounds=5, unit="share of the pie (%)", expected_pie_points=round(101 / 3, 4)),
        tiers=[dict(tier=1, name="Memorize it", short="A few numbers you can keep in your head"),
               dict(tier=2, name="One-page cheat sheet", short="A short list of prices and if-then rules you can read from one page while you haggle"),
               dict(tier=3, name="Needs a computer", short="Too many numbers or calculations to follow by hand while you haggle")],
        groups=[dict(id="people", name="An everyday haggler", pools=["C", "H"], description="Everyday hagglers: common tactics and synthetic models fitted to real bargaining chats (not people)."),
                dict(id="pro", name="A pro or software agent", pools=["L"], description="Negotiation agents from the research literature."),
                dict(id="ai", name="An AI negotiator", pools=["A"], description="Strategies written by AI agents."),
                dict(id="all", name="Not sure", pools=["C", "L", "A", "H"], description="All four groups, weighted equally.")],
        strategies=strategies, bots=bots,
        headline=dict(
            summary="Results are pending: the final tournament has not been run yet.",
            items=[dict(id="ten_percent", title="Does the AI's best plan beat the best simple plan by 10% or more?", value=None, unit="%", detail=""),
                   dict(id="best_simple", title="Which simple plan does best?", value=None, unit="", detail=""),
                   dict(id="exploit", title="How easily can each plan be taken advantage of?", value=None, unit="%", detail=""),
                   dict(id="hardest", title="Which opponents give most strategies trouble?", value=None, unit="", detail="")]),
    )




# =====================================================================================================================
# Real build
# =====================================================================================================================
FINAL_DIR = ROOT / "iter2" / "final2"
NAMES = ROOT / "app" / "data" / "strategy_names_v2.json"
RANKING = ROOT / "iter2" / "freeze" / "ranking_set.json"
MANIFEST_R2 = ROOT / "iter2" / "heldout" / "manifest_r2.json"
SELECTION = ROOT / "iter2" / "selection" / "selection.json"
LEAGUE = ROOT / "iter2" / "league"
GUIDE_MD = ROOT / "report" / "strategies_v2.md"
FINAL_REPORT = ROOT / "iter2" / "analysis" / "final_report.json"
LEAGUE_REPORT = ROOT / "iter2" / "analysis" / "league_report.json"
SENSE_CHECK = ROOT / "iter2" / "analysis" / "sense_check.json"
STRATA = ("C_R", "L_R", "A_R", "H_R")
GROUP_STRATA = {"people": ("C_R", "H_R"), "pro": ("L_R",), "ai": ("A_R",)}

# The practice bots of the real build. ``python`` names the canonical Python strategy for the cross-language
# test (scripts/site/hagglelab_equivalence.py): {"tactic": family, "params"}, {"member": ranking-set name} or
# {"mimic": family, "params", "k", "delta"}.
REAL_BOTS = [
    dict(id="bot_pushover", name="Pushover", code_name="pushover", difficulty="easy", kind="common",
         description="Takes the first offer that works for them; otherwise caves fast.",
         tip="Hold out for a good price and do not rush: they will come to you.",
         js_impl=dict(family="pushover", params=dict(psi=5.0)), python=dict(tactic="pushover", params=dict(psi=5.0))),
    dict(id="bot_split", name="Split the Difference", code_name="split", difficulty="easy", kind="common",
         description="Opens moderately, then always meets you halfway.",
         tip="Every step you take gets halved. Make your steps small.",
         js_impl=dict(family="split", params=dict(open_frac=0.5, accept_gap=2)),
         python=dict(tactic="split", params=dict(open_frac=0.5, accept_gap=2))),
    dict(id="bot_anchor", name="Lowballer / Highballer", name_by_role=dict(seller="Highballer", buyer="Lowballer"),
         code_name="anchor_split", difficulty="medium", kind="common",
         description="Opens with an extreme price, then meets you halfway.",
         tip="Ignore the opening number: it is a tactic, not information.",
         js_impl=dict(family="anchor_split", params=dict(anchor=0.05, accept_gap=2)),
         python=dict(tactic="anchor_split", params=dict(anchor=0.05, accept_gap=2))),
    dict(id="bot_boulware", name="Slow Conceder", code_name="boulware", difficulty="medium", kind="common",
         description="Barely moves for three rounds, then concedes late.",
         tip="Be patient: the real moves come in rounds 4 and 5.",
         js_impl=dict(family="boulware", params=dict(psi=0.3, margin=4)),
         python=dict(tactic="boulware", params=dict(psi=0.3, margin=4))),
    dict(id="bot_tft", name="Tit-for-Tat", code_name="tft_dev2", difficulty="medium", kind="common",
         description="Copies your last move: give ground and so will they.",
         tip="Small, steady concessions are mirrored; standing still freezes them too.",
         js_impl=dict(family="tft", params=dict(mode="absolute", initial_frac=0.141)), python=dict(member="tft_dev2")),
    dict(id="bot_hardliner", name="Hardliner", code_name="hardliner", difficulty="hard", kind="common",
         description="One demand, never moves.",
         tip="Check early whether their demand beats your walk-away; if so, take it before the end.",
         js_impl=dict(family="hardliner", params=dict(margin=20)), python=dict(tactic="hardliner", params=dict(margin=20))),
    dict(id="bot_holdout", name="Last-Minute Ultimatum", code_name="holdout(20)", difficulty="hard", kind="advanced",
         description="Never moves until its last price, then makes one final offer a fifth of the price range away from "
                     "your latest price, in its own favor. As a seller: after that final ask you still make one last "
                     "bid. As a buyer: that final bid is take it or leave it.",
         tip="Do not concede into silence. Hold your price; its final offer depends on your last one.",
         js_impl=dict(family="holdout", params=dict(delta=20)), python=dict(member="holdout(20)")),
    dict(id="bot_signal", name="Signal Floor (AI-written cheat sheet)", code_name="g02/a4/main2", difficulty="hard",
         kind="advanced",
         description="An AI-written cheat-sheet plan: holds its price for three rounds, then makes two fixed late moves to a firm limit.",
         tip="Its early price will not move. As a seller, its floor is three steps below its last ask (a step is the drop "
             "between its last two asks). As a buyer, its last bid is its limit.",
         js_impl=dict(family="signal_floor", params=dict(gcap=0.4, ga=[0.5, 0.5, 0.5, 0.45])),
         python=dict(member="g02/a4/main2")),
    dict(id="bot_ai", name="Open Floor (the AI-designed strategy)", code_name="g02/a5/main1", difficulty="hard", kind="advanced",
         description="The strategy the AI side picked. As a seller: one fixed ask, well above a floor it never goes below. "
                     "As a buyer: a low fixed bid, then one higher last bid.",
         tip="Its price does not move until the end. As a seller, it keeps the same ask every round but, after your last "
             "bid, accepts less than that ask, so only your last bid needs care. As a buyer, its low bid does not move until "
             "one higher bid in the last round, which is final.",
         js_impl=dict(family="open_floor", params=dict(floor_s=0.37, plus=30, bid=0.75, floor_b=0.4)),
         python=dict(member="g02/a5/main1")),
    dict(id="bot_theory", name="Last Word (game theory)", code_name="D_E2", difficulty="medium", kind="advanced",
         description="Textbook bargaining theory. As a buyer: it bids the bottom of the range until its last bid, then makes one take-it-or-leave-it bid. "
                     "As a seller: it posts one price and, at the end, wants a profit of at least a fifth of the price range.",
         tip="It saves its real move for the end. As a buyer, its last bid is the one that counts, so hold your ask until then. "
             "As a seller, its posted price will not come down before the end.",
         js_impl=dict(family="last_offer", params=dict(margin=20)), python=dict(member="D_E2")),
]

TACTIC_TEXT = {   # cluster texts for weaknesses: (how it plays, how to handle it)
    "holdout": ("It never moves, waits until your concessions are used up, then offers just enough to make saying no painful.",
                "Keep your last-round price firm. An ultimatum only works on someone who has already given ground."),
    "anchor_split": ("It opens at an extreme price and then meets you halfway, so the extreme opening pulls the midpoints its way.",
                     "Ignore the opening number and make small steps of your own."),
    "split": ("It always offers the midpoint of the two last prices.", "Every step you take gets halved: make your steps small."),
    "steady": ("It concedes by equal steps to just above its limit.", "Be patient: its best price comes in the last round."),
    "boulware": ("It barely moves until the last rounds, then concedes.", "Do not give ground early; the real moves come in rounds 4 and 5."),
    "conceder": ("It gives most of its ground early.", "Do not accept its first concessions: more is coming."),
    "tft": ("It copies your concessions point for point.", "Small, steady steps are mirrored; standing still freezes it too."),
    "nibbler": ("When a deal is close it asks for a little more instead of accepting.", "Do not reward the nibble: hold your price at the end."),
    "hardliner": ("One demand, never moves. A plan that waits for it to move ends with no deal.",
                  "Decide early whether its demand beats your walk-away price. If it does, accept by the last round."),
    "fair": ("It names a fair estimate and barely moves.", "If its price beats your walk-away, it will not get much better."),
    "rusher": ("It holds firm, then concedes most of its ground in the last two rounds.", "Wait for rounds 4 and 5 before you move much."),
    "pushover": ("It takes the first offer that makes it any profit.", "Hold out for a good price and do not rush."),
}
LIT_NAMES = {
    "hardheaded": "HardHeaded", "bram": "BRAM", "caduceus": "Caduceus", "gjerstad_dickhaut": "Gjerstad-Dickhaut trader",
    "agentk": "AgentK", "micro": "MiCRO", "rubinstein-stahl-spe-offerer": "Rubinstein-Stahl equilibrium offerer",
    "win_stay_lose_shift": "Win-Stay Lose-Shift", "iamhaggler2011": "IAMhaggler2011", "atlas3": "Atlas3",
    "optimal_stopping": "Optimal-stopping trader", "zeuthen": "Zeuthen risk strategy", "agentgg": "AgentGG",
    "aspiration_adaptation": "Aspiration adaptation", "bayesian-reservation-learner": "Bayesian reservation learner",
    "cuhkagent": "CUHKAgent", "gahboninho": "Gahboninho", "nash_seeker": "Nash seeker", "nice_tit_for_tat": "Nice Tit-for-Tat",
    "omac": "OMAC", "ponpoko": "PonPoko", "schelling_focal": "Schelling focal point", "the_fawkes": "The Fawkes",
    "zero-intelligence-constrained-trader": "Zero-intelligence trader",
}
ITEMS = {"bike": "bike", "car": "car", "electronics": "electronics", "furniture": "furniture", "housing": "housing", "phone": "phone"}


def python_spec(desc: dict, rs_members: dict, root=ROOT):
    """The canonical Python StrategySpec of a bot (see REAL_BOTS)."""
    from negotiation import tactics
    if "tactic" in desc:
        return tactics.tactic_spec(desc["tactic"], **desc["params"])
    if "mimic" in desc:
        from negotiation.attackers import mimic_holdout_spec
        return mimic_holdout_spec(tactics.tactic_spec(desc["mimic"], **desc["params"]), desc["k"], desc["delta"])
    from negotiation.final import build_spec
    e = rs_members[desc["member"]]
    return build_spec(desc["member"], e["entry"], e.get("author") or "x", root)


def _load(p: Path):
    return json.loads(Path(p).read_text())


def _rel(p, root=ROOT) -> Path:
    p = Path(p)
    return p if p.is_absolute() else root / p


def role_keys(rs: dict) -> dict:
    """{role key: member name} of a ranking set: A_star, distilled, island_I/II, C_star, best_<class>, best_holdout.
    Class bests missing from ``roles`` (mock files) are the highest-S2 member of the class."""
    roles = rs.get("roles", {})
    out = {}
    for k in ("A_star", "distilled", "C_star", "best_holdout"):
        if roles.get(k):
            out[k] = roles[k]
    for isl, nm in (roles.get("island_champions") or {}).items():
        out["island_" + isl] = nm
    cb = dict(roles.get("class_best") or {})
    for m in rs["members"]:
        c = m.get("class")
        if c and c not in cb:
            best = max((x for x in rs["members"] if x.get("class") == c), key=lambda x: x.get("S2") or 0.0)
            cb[c] = best["name"]
    for c, nm in cb.items():
        out["best_" + c] = nm
    return out


def member_map(names: list, real_rs: dict, rs: dict, mock: bool) -> dict:
    """{names entry code_name: member name in ``rs``}. Real: identity. Mock: through the role keys."""
    present = {m["name"] for m in rs["members"]}
    if not mock:
        return {n["code_name"]: n["code_name"] for n in names if n["code_name"] in present}
    real_keys, mock_keys = role_keys(real_rs), role_keys(rs)
    by_member = {}
    for k, nm in real_keys.items():
        by_member.setdefault(nm, []).append(k)
    order = ("A_star", "distilled", "island_I", "island_II", "C_star", "best_holdout")
    out, used = {}, set()
    for n in names:
        keys = sorted(by_member.get(n["code_name"], []), key=lambda k: (order.index(k) if k in order else 99, k))
        for k in keys:
            if k in mock_keys and mock_keys[k] not in used:
                out[n["code_name"]] = mock_keys[k]
                used.add(mock_keys[k])
                break
    return out


def opponents_of(manifest: dict) -> dict:
    """{R2 member name: {stratum, cluster, variant, stem}} from an R2 manifest."""
    out = {}
    for m in manifest["members"]:
        e = m.get("entry") or {}
        stem = Path(e["path"]).stem if e.get("path") else ""
        out[m["name"]] = dict(stratum=m["stratum"], cluster=str(m["cluster"]), variant=str(m.get("variant", "")), stem=stem)
    return out


def opponent_plain(o: dict) -> str:
    """Plain name of an R2 opponent cluster (H_R: synthetic models, not people)."""
    s, c = o["stratum"], o["cluster"]
    if s == "C_R":
        from negotiation import tactics
        return f"{tactics.PLAIN_NAMES.get(c, c)} (common tactic)"
    if s == "L_R":
        return f"{LIT_NAMES.get(c, c.replace('_', ' ').replace('-', ' ').title())} (published negotiation program)"
    if s == "A_R":
        return "AI-written strategy (a test opponent from an outside AI author)"
    item, _, band = c.partition("-")
    band_txt = {"lo": "buyers who open low", "hi": "buyers who open close to the ask"}.get(band, band)
    return f"Synthetic {ITEMS.get(item, item)} haggler model ({band_txt}; a model, not a person)"


def opponent_texts(o: dict) -> tuple:
    """(how it plays, how to handle it) for a weakness entry."""
    s, c = o["stratum"], o["cluster"]
    if s == "C_R":
        return TACTIC_TEXT.get(c, ("A common haggling tactic.", "Stick to your walk-away rule."))
    if s == "L_R":
        return ("A published negotiation program with its own concession timetable and acceptance rule.",
                "Keep your walk-away rule and some room for the last round; its concessions follow the clock, not you.")
    if s == "A_R":
        return ("A strategy written by an AI author that none of the strategies met before the final test.",
                "Judge it by its offers, not its opening, and keep your walk-away rule.")
    return ("A synthetic model calibrated to real bargaining chats (it imitates typical human haggling; it is not a person).",
            "Expect human-like haggling: small steps and an occasional walk-out. Keep your plan and your walk-away rule.")


ATTACKER_PLAIN = [
    ("whitebox", "an attacker that can read the strategy's rules"),
    ("extrapolating_holdout", "a pattern-reading ultimatum: it holds firm, then continues your own price steps and stops where they point"),
    ("holdout", "a last-minute ultimatum with a {d}-point margin (the site's Last-Minute Ultimatum uses 20)"),
    ("commit", "a Posted Price that never moves"),
    ("anchor_ultimatum", "an extreme opening followed by an ultimatum"), ("mimic", "a copycat that switches to an ultimatum"),
    ("pp_br(last)", "a waiting player: it names the most extreme price every round, then takes your price at the last moment"),
    ("pp_br", "a waiting player: it names the most extreme price every round and says yes to the first price of yours "
              "that still gives it a profit"),
    ("family_run", "an opponent that a computer search built to beat this strategy"),
    ("league:", "an attacker written by an AI agent during the design competition"),
]


def attacker_plain(name) -> str:
    if not name:
        return ""
    for key, txt in ATTACKER_PLAIN:
        if str(name).startswith(key):
            if "{d}" in txt:
                m = re.match(r"[a-z_]+\((\d+(?:\.\d+)?)\)", str(name))
                if not m:
                    return "a last-minute ultimatum"
                return txt.format(d=m.group(1))
            return txt
    return str(name)


class _Opp:
    __slots__ = ("name", "stratum", "cluster", "variant")

    def __init__(self, name, o):
        self.name, self.stratum, self.cluster, self.variant = name, o["stratum"], o["cluster"], o["variant"]


def _strata_values(table: dict, member: str, key: str, opps: dict) -> dict:
    """{stratum: value} of ``member`` for table column ``key`` with the evaluation's own cluster weighting
    (negotiation.analysis2.cluster_values, leave-self-out exclusions applied)."""
    from negotiation import analysis2 as an2
    i = table["members"].index(member)
    u = {o: float(row[i]) for o, row in zip(table["opponents"], table[key])}
    objs = [_Opp(o, opps[o]) for o in table["opponents"]]
    excl = tuple((table.get("leave_self_out") or {}).get(member, ()))
    cv = an2.cluster_values(u, objs, exclude=excl)
    return {s: float(np.mean(list(v.values()))) for s, v in cv.items()}, u


def _r(x, d=3):
    return None if x is None else round(float(x), d)


def _group(strata: dict, g: str):
    vals = [strata[s] for s in GROUP_STRATA[g] if s in strata]
    return float(np.mean(vals)) if vals else None


def strategy_scores(s1: dict, pt: dict, member: str, opps: dict) -> dict:
    """scores[group] = {U, S_adv, deal_rate, by_role} for one member."""
    t, m = s1["table"], s1["members"][member]
    U = dict(m["U_stratum"])
    us, _ = _strata_values(t, member, "u_seller", opps)
    ub, _ = _strata_values(t, member, "u_buyer", opps)
    ds, _ = _strata_values(t, member, "deal_seller", opps)
    db, _ = _strata_values(t, member, "deal_buyer", opps)
    sadv = pt.get("S_adv") if pt and not pt.get("failed") else None
    sadv_r = {"seller": pt.get("S_adv_seller"), "buyer": pt.get("S_adv_buyer")} if sadv is not None else {"seller": None, "buyer": None}
    out = {}
    for g in ("people", "pro", "ai", "all"):
        if g == "all":
            u, us_g, ub_g = m["U_R2"], m["u_seller"], m["u_buyer"]
            d_s, d_b = m["deal_seller"], m["deal_buyer"]
        else:
            u, us_g, ub_g, d_s, d_b = (_group(U, g), _group(us, g), _group(ub, g), _group(ds, g), _group(db, g))
        if u is None:
            continue
        out[g] = dict(U=_r(u), S_adv=_r(sadv), deal_rate=_r(0.5 * (d_s + d_b), 4),
                      by_role={"seller": dict(U=_r(us_g), S_adv=_r(sadv_r["seller"]), deal_rate=_r(d_s, 4)),
                               "buyer": dict(U=_r(ub_g), S_adv=_r(sadv_r["buyer"]), deal_rate=_r(d_b, 4))})
    return out, {s: _r(v) for s, v in U.items()}


def exploitability(pt: dict, raw: dict) -> dict:
    if not pt:
        return dict(status="not run", S_adv=None)
    if pt.get("failed"):
        return dict(status="failed", S_adv=None)
    groups = ((raw or {}).get("result") or {}).get("groups") or {}
    wb = groups.get("whitebox") or {}
    cs = pt.get("cstar") or {}
    return dict(status="ok", S_adv=_r(pt.get("S_adv")), S_adv_se=_r(pt.get("S_adv_se"), 3),
                S_adv_seller=_r(pt.get("S_adv_seller")), S_adv_buyer=_r(pt.get("S_adv_buyer")),
                S_adv_no_tie=_r(pt.get("S_adv_no_tie")), S_adv_with_league=_r(pt.get("S_adv_with_league")),
                S_adv_whitebox=_r(wb.get("S_adv")), X=_r(pt.get("X")), capped=pt.get("capped"),
                attackers={"vs_seller": cs.get("vs_d_seller"), "vs_buyer": cs.get("vs_d_buyer")})


WEAK_BEST = 25.0   # below this share for the best ranked strategy, no plan we tested "does well" against an opponent


def weaknesses(s1: dict, s5: dict, member: str, opps: dict, plain: dict, keep: int = 3, site: set = None,
               own_name: str = None) -> list:
    """Its lowest-share held-out opponents (stage 5's five lowest), one entry per cluster. Each entry says what this
    strategy kept against the opponent and which strategy shown on the site kept the most against it (stage 1's
    table; ``site``: the site's members, all finalists but the never-trade reference point when not given), and
    nothing else: no advice the data do not support."""
    low = (s5.get("lowest5_per_member") or {}).get(member) or []
    tab = s1["table"]
    ranked = [m for m in tab["members"] if m != "never_trade" and (site is None or m in site)]
    i = tab["members"].index(member)
    u = {o: float(row[i]) for o, row in zip(tab["opponents"], tab["u"])}
    avg = s1["members"][member]["U_R2"]
    out, seen = [], set()
    for name in low:
        o = opps.get(name)
        if not o or name not in tab["opponents"]:
            continue
        key = (o["stratum"], o["cluster"])
        if key in seen:
            continue
        seen.add(key)
        row = dict(zip(tab["members"], tab["u"][tab["opponents"].index(name)]))
        best = max(ranked, key=lambda m: float(row[m]))
        bu = float(row[best])
        how = TACTIC_TEXT[o["cluster"]][0] + " " if o["stratum"] == "C_R" and o["cluster"] in TACTIC_TEXT else ""
        if o["stratum"] == "H_R":
            how = "A model fitted to online haggling chats, not a person. "
        why = (f"{how}Against it this plan kept {u[name]:.1f}% of the pie (this plan's average over all test opponents, buying "
               f"and selling combined: {avg:.1f}%).")
        bname = plain.get(best, best)
        if best == member:
            best_txt = "Of the strategies on this site, this plan did best against it."
        elif bu < WEAK_BEST:
            best_txt = f"No plan on this site does well against it; the best, {bname}, kept {bu:.1f}%."
        else:
            best_txt = f"The best plan on this site against it, {bname}, kept {bu:.1f}%."
        oname = opponent_plain(o)
        if own_name and oname.split(" (")[0] == own_name:
            oname = (oname[:-1] + "; " if oname.endswith(")") else oname + " (") + "another player using this same tactic, with different settings)"
        out.append(dict(opponent_id=name, opponent_name=oname, stratum=o["stratum"], share=_r(u[name]),
                        why=why, best_member=best, best_name=bname, best_share=_r(bu), counter=best_txt))
        if len(out) >= keep:
            break
    return out


def counters(ex: dict) -> list:
    out = []
    for role, key in (("seller", "vs_seller"), ("buyer", "vs_buyer")):
        nm = (ex.get("attackers") or {}).get(key)
        if nm:
            out.append(dict(when_you_are=role, attacker=nm, attacker_name=attacker_plain(nm),
                            your_share=ex.get(f"S_adv_{role}")))
    return out


PROVENANCE = ROOT / "app" / "data" / "provenance_v2.json"
ORIGIN_BY_CLASS = {   # fallback origin labels when provenance_v2.json has no entry for a strategy
    "ai": "Designed by an AI agent in this study",
    "derived": "Derived from an AI-designed strategy in this study",
    "control": "Found by computer tuning in this study",
    "pocket": "Found by a computer search over short, memorizable rules in this study",
    "theory": "Textbook theory",
    "published": "Published negotiation program",
    "tactics": "Common haggling tactic",
}


def load_provenance(path: Path = PROVENANCE) -> dict:
    """{strategy id: provenance entry} from app/data/provenance_v2.json (written by the literature check); {} if absent."""
    p = Path(path)
    if not p.exists():
        return {}
    d = _load(p)
    return {k: v for k, v in d.items() if isinstance(v, dict)}


def origin_of(n: dict, provenance: dict = None) -> dict:
    """The strategy's origin: its provenance entry, or a minimal {label} derived from its class."""
    e = (provenance or {}).get(n["id"])
    if e and e.get("label"):
        return dict(e)
    if n["id"] == "never_trade":
        return {"label": "A reference point of this study (it never trades)"}
    return {"label": ORIGIN_BY_CLASS.get(n.get("class"), "Part of this study")}


def _site_strategy(n: dict, member: str, rs_m: dict, s1, s3, s5, opps, plain: dict, provenance: dict = None,
                   site: set = None) -> dict:
    pt = (s3.get("per_target") or {}).get(member)
    raw = (s3.get("raw") or {}).get(member)
    scores, strata = strategy_scores(s1, pt, member, opps)
    ex = exploitability(pt, raw)
    m = s1["members"][member]
    measured = (f" In the final test it kept {m['U_R2']:.1f}% of the pie on average against test opponents that neither "
                f"side had seen (both roles; games with no deal count as 0)")
    measured += (f", and {ex['S_adv']:.1f}% against an opponent built specifically to beat it." if ex.get("S_adv") is not None
                 else ".")
    coach = bool(n.get("js_impl")) and bool(n.get("plan_template"))
    d = dict(id=n["id"], name=n["name"], code_name=n["code_name"], tier=int(rs_m["tier"]), strategy_class=rs_m.get("class"),
             roles=n.get("roles", []), description=n["description"], why=(n.get("why") or n["description"]) + measured,
             plan_template=n.get("plan_template"), cheat_sheet=n.get("cheat_sheet"), scores=scores,
             U_strata=strata, U_R2=_r(m["U_R2"]), deal_rate=_r(0.5 * (m["deal_seller"] + m["deal_buyer"]), 4),
             mean_agreement_round=_r(m.get("mean_agreement_round")), exploitability=ex, counters=counters(ex),
             weaknesses=weaknesses(s1, s5, member, opps, plain, site=site, own_name=n["name"]), js_impl=n.get("js_impl") if coach else None, coach=coach,
             member=member, idea=n.get("idea"), motivation=n.get("motivation"),
             steps_note=n.get("steps_note") or {"seller": None, "buyer": None},
             origin=origin_of(n, provenance))
    if not coach:
        d["not_in_simulator"] = n.get("not_in_simulator") or "Not ported to the simulator."
    if int(rs_m["tier"]) != int(n["tier"]):
        raise ValueError(f"{n['code_name']}: tier {n['tier']} in strategy_names_v2.json, {rs_m['tier']} in the ranking set")
    return d


def _pct(x, d=1):
    return None if x is None else round(100 * float(x), d)


def rule_label(label: str) -> str:
    """The 10% rule's label from results.json in plain words."""
    if str(label).startswith("not needed"):
        return "not needed, because the AI-designed strategy can itself be carried out from a one-page cheat sheet"
    return str(label)


def headline(results: dict, s1: dict, s5: dict, strategies: list, rs_by: dict, names_by_member: dict, opps: dict) -> dict:
    A, C = results["A_star"], results["C_star"]
    nm = lambda x: names_by_member.get(x, {}).get("name") or (rs_by.get(x) or {}).get("plain_name") or x  # noqa: E731
    v = results.get("verdict") or {}
    verdict = v.get("verdict", "")
    plain = {"superior": "the AI-designed strategy did meaningfully better than the computer-tuned strategy",
             "no meaningful advantage": "the AI-designed strategy did not do meaningfully better than the computer-tuned strategy",
             "worse": "the AI-designed strategy did worse than the computer-tuned strategy",
             "inconclusive": "the test could not tell the AI-designed and the computer-tuned strategy apart"}.get(verdict, v.get("label", ""))
    nopp = (s1.get("design") or {}).get("opponents")
    summary = (f"In the final test against {nopp} test opponents that neither side had seen, {nm(A)} (the AI-designed "
               f"strategy) kept {results['U_A_star']:.1f}% of the pie and {nm(C)} (the computer-tuned strategy) "
               f"{results['U_C_star']:.1f}%, averaged over all games including those with no deal: {plain} "
               f"(difference {results['primary']['estimate']:+.2f} points, 95% CI {results['primary']['ci'][0]:.2f} to "
               f"{results['primary']['ci'][1]:.2f}; label: {v.get('label', '')}).")
    tp = results.get("ten_percent_rule") or {}
    items = []
    if tp.get("ratio") is not None:
        ci = tp.get("ci") or [None, None]
        ci_txt = f"95% CI {ci[0] * 100:.1f}% to {ci[1] * 100:.1f}%" if None not in ci else "interval not available"
        items.append(dict(id="ten_percent", title="Does the AI's best plan beat the best simple plan by 10% or more?",
                          value=_pct(tp["ratio"]), unit="%",
                          detail=f"{nm(A)} gets {abs(tp['ratio']) * 100:.1f}% {'more' if tp['ratio'] >= 0 else 'less'} of the pie than {nm(tp.get('T_star'))} "
                                 f"({ci_txt}); the 10% rule: {rule_label(tp.get('label', ''))}."))
    else:
        items.append(dict(id="ten_percent", title="Does the AI's best plan beat the best simple plan by 10% or more?",
                          value=None, unit="%", detail=f"The 10% rule: {rule_label(tp.get('label') or 'not needed')}."))
    simple = [m for m in rs_by.values() if m.get("tier") == 1 and m["name"] in s1["members"] and m["name"] != "never_trade"]
    if simple:
        b = max(simple, key=lambda m: s1["members"][m["name"]]["U_R2"])
        items.append(dict(id="best_simple", title="Which simple plan does best?", value=nm(b["name"]), unit="",
                          detail=f"The best plan simple enough to memorize kept {s1['members'][b['name']]['U_R2']:.1f}% of "
                                 f"the pie on average."))
    sadv = results.get("S_adv") or {}
    if sadv.get(A) is not None:
        rob = [s for s in strategies if (s["exploitability"] or {}).get("S_adv") is not None]
        best_rob = max(rob, key=lambda s: s["exploitability"]["S_adv"]) if rob else None
        det = f"Against an opponent built specifically to beat it, {nm(A)} keeps {sadv[A]:.1f}% of the pie"
        if sadv.get(C) is not None:
            det += f" and {nm(C)} {sadv[C]:.1f}%"
        if best_rob:
            det += f"; the hardest to take advantage of among the site's plans is {best_rob['name']} ({best_rob['exploitability']['S_adv']:.1f}%)"
        items.append(dict(id="exploit", title="How easily can each plan be taken advantage of?", value=_r(sadv[A], 1), unit="%",
                          detail=det + "."))
    low = s5.get("lowest_median_R2_opponents") or []
    seen, names_low = set(), []
    for x in low:
        o = opps.get(x["opponent"])
        if o and (o["stratum"], o["cluster"]) not in seen:
            seen.add((o["stratum"], o["cluster"]))
            names_low.append((opponent_plain(o), x["median_share"]))
    if names_low:
        items.append(dict(id="hardest", title="Which opponents give most strategies trouble?", value=names_low[0][0], unit="",
                          detail="Lowest median share across the finalists: " +
                                 "; ".join(f"{a} ({b:.1f}%)" for a, b in names_low[:3]) + "."))
    return dict(summary=summary, items=items)


def findings(results: dict, s1: dict, strategies: list, names_by_member: dict, opps: dict,
             final_report: Path = FINAL_REPORT, league_report: Path = LEAGUE_REPORT, final_dir: Path = FINAL_DIR,
             s3: dict = None, rs: dict = None, sense_check: Path = SENSE_CHECK) -> dict:
    """The numbers of the home page's 'What we found' and of study.html, copied from the result files:
    results.json (pre-specified) and the exploratory analyses in iter2/analysis/ (labeled EXPLORATORY there and
    here). Nothing is computed beyond rounding and picking entries."""
    nm = lambda x: (names_by_member.get(x) or {}).get("name") or x  # noqa: E731
    site = {s["member"]: s for s in strategies}
    A, C = results["A_star"], results["C_star"]
    pr = results["primary"]
    out = dict(sources=["iter2/final2/results.json"],
               primary=dict(A=nm(A), A_code=A, C=nm(C), C_code=C, U_A=_r(results["U_A_star"], 1),
                            U_C=_r(results["U_C_star"], 1), delta=_r(pr["estimate"], 1),
                            ci=[_r(pr["ci"][0], 1), _r(pr["ci"][1], 1)],
                            label=(results.get("verdict") or {}).get("label"),
                            opponents=(s1.get("design") or {}).get("opponents"),
                            S_adv_A=_r((results.get("S_adv") or {}).get(A), 1), S_adv_C=_r((results.get("S_adv") or {}).get(C), 1)))
    wh = results.get("delta_without_H") or {}
    if wh.get("estimate") is not None:
        out["without_H"] = dict(delta=_r(wh["estimate"], 1), ci=[_r(wh["ci"][0], 1), _r(wh["ci"][1], 1)])
    fr = _load(final_report) if Path(final_report).exists() else None
    if fr:
        out["sources"].append(str(Path(final_report).relative_to(ROOT)) if Path(final_report).is_relative_to(ROOT) else str(final_report))
        td = fr.get("ten_percent_descriptive") or {}
        best, pick, pocket = td.get("overall_best_by_U"), (td.get("plain_answer") or {}).get("tier2_by_S2"), \
            (td.get("plain_answer") or {}).get("tier1")
        ratio = {r["denominator"]: r for r in td.get("ratios", []) if r.get("numerator") == best}
        rows = {r["code"]: r for r in fr.get("master_table", []) if "code" in r}

        def member(x):
            s, r = site.get(x), rows.get(x) or {}
            return dict(name=nm(x), code=x, id=s["id"] if s else None, tier=(s or {}).get("tier", r.get("tier")),
                        strategy_class=(s or {}).get("strategy_class", r.get("class")),
                        U=_r(s["U_R2"] if s else r.get("U_R2"), 1),
                        S_adv=_r(((s or {}).get("exploitability") or {}).get("S_adv") if s else r.get("S_adv_i"), 1))
        if best and pick:
            rp, rk = ratio.get(pick) or {}, ratio.get(pocket) or {}
            out["rule10"] = dict(
                label="EXPLORATORY (looked at after the results were in, on the final test's results)",
                best=member(best), pick=member(pick), pocket=member(pocket) if pocket else None,
                ratio=_r(100 * rp["ratio"], 1) if rp else None,
                ci=[_r(100 * rp["ci"][0], 1), _r(100 * rp["ci"][1], 1)] if rp.get("ci") else None,
                pocket_ratio=_r(100 * rk["ratio"], 1) if rk else None,
                pocket_ci=[_r(100 * rk["ci"][0], 1), _r(100 * rk["ci"][1], 1)] if rk.get("ci") else None)
        low, seen, hard = (fr.get("hardest_opponents") or {}).get("stage5_lowest_median") or [], set(), []
        for x in low:
            o = opps.get(x["opponent"])
            if o and (o["stratum"], o["cluster"]) not in seen:
                seen.add((o["stratum"], o["cluster"]))
                hard.append(dict(name=opponent_plain(o), median_share=_r(x["median_share"], 1)))
        out["hardest"] = hard[:3]
    lr = _load(league_report) if Path(league_report).exists() else None
    if lr:
        out["sources"].append(str(Path(league_report).relative_to(ROOT)) if Path(league_report).is_relative_to(ROOT) else str(league_report))
        lc = lr.get("learning_curves") or {}
        gens = sorted(lc, key=int)
        out["design"] = dict(agents=len(lr.get("agent_best_robust_S2") or {}),
                             islands=len({x.get("island") for x in lr.get("leaders") or []}), generations=len(gens),
                             control_seeds=len(((fr or {}).get("population") or {}).get("controls") or []) or None,
                             opponents=(s1.get("design") or {}).get("opponents"),
                             ranking_set=len(s1.get("members") or {}))
        out["league"] = dict(generations=len(gens),
                             robust_median=[_r(lc[g]["overall"]["S2_robust"]["median"], 1) for g in gens],
                             robust_best=[_r(lc[g]["overall"]["S2_robust"]["best"], 1) for g in gens])
    out.update(more_findings(results, strategies, nm, fr, Path(final_dir), s3 or {}, rs or {}, sense_check, out))
    return out


def _accept_from(rates: dict):
    """(lo, hi) of the first bid-minus-cost bucket ("lo-hi") whose final-answer acceptance rate is at least 0.8."""
    for k, v in rates.items():
        lo, _, hi = k.rpartition("-")
        if v >= 0.8 and lo not in ("", "-1"):
            return int(lo), int(hi)
    return None


def after_test_notes(strategies: list, results: dict, names_by_member: dict, final_report: Path = FINAL_REPORT,
                     sense_check: Path = SENSE_CHECK) -> None:
    """Why the AI pick lost, in plain words, on the two picks' entries (``after_test``): the sellers' final answers
    (sense_check.json A7, simulation), the seller deal rates (stage 1, already on the site) and the lenient-ending
    variant of A* (final_report.json master table). EXPLORATORY: worked out after the test."""
    if not (Path(final_report).exists() and Path(sense_check).exists()):
        return
    A, C = results["A_star"], results["C_star"]
    by = {s["member"]: s for s in strategies}
    a7 = _load(sense_check).get("A7_Cstar") or {}
    rows = {r["code"]: r for r in _load(final_report).get("master_table", []) if "code" in r}
    if A not in by or C not in by or A not in a7 or C not in a7:
        return
    nm = lambda x: (names_by_member.get(x) or {}).get("name") or x  # noqa: E731
    ta = _accept_from(a7[A]["seller_final_accept_rate_by_bid_minus_cost"])
    tc = _accept_from(a7[C]["seller_final_accept_rate_by_bid_minus_cost"])
    dA = by[A]["scores"]["all"]["by_role"]["seller"]["deal_rate"]
    dC = by[C]["scores"]["all"]["by_role"]["seller"]["deal_rate"]
    lenient = next((k for k, r in rows.items() if k.startswith("derived/") and "Lenient" in str(r.get("plain", ""))), None)
    txt = (f"Why it lost (looked at after the results were in): as a seller it turns down most last offers less than {ta[0]} points "
           f"above its cost, even ones that would still profit, so it made a deal in {100 * dA:.0f}% of its games as a "
           f"seller, against {100 * dC:.0f}% for {nm(C)}.")
    if lenient:
        r = rows[lenient]
        txt += (f" A version that accepts any profitable last offer kept {r['U_R2']:.1f}% of the pie, but only "
                f"{r['S_adv_i']:.1f}% against an opponent built specifically to beat it (both numbers for buying and "
                f"selling combined).")
    by[A]["after_test"] = txt
    by[C]["after_test"] = (f"How it won (looked at after the results were in): as a seller it holds a high price almost to the end, "
                           f"then accepts most last offers {tc[0]} to {tc[1]} points above its cost, and every offer "
                           f"above that.")


# Wall-clock minutes each generation of the league was open (generation 0: about 15 minutes before the usage-limit
# pause and 2 after it). Copied from iter2/analysis/sense_check.md, A2 "Time" (computed there from the ledgers and the
# commit log); report_v2.md section 9 says "about 17, 12 and 7 minutes".
GEN_OPEN_MINUTES = [17, 12, 7]


def more_findings(results: dict, strategies: list, nm, fr, final_dir: Path, s3: dict, rs: dict, sense_check: Path,
                  out: dict) -> dict:
    """The pre-specified Family 1, the 10% rule for A*, the island leaders on held-out (stage 4), the population view
    (final_report.json + stage 6), the code-reading attacker (stage 3) and the after-the-fact sense check
    (sense_check.json, EXPLORATORY). Rounding and picking entries only."""
    add, A, C = {}, results["A_star"], results["C_star"]
    fam = []
    for x in results.get("family1") or []:
        concl = x.get("conclusion", "")
        fam.append(dict(name=nm(x["name"]), code=x["name"], strategy_class=x.get("class"), delta=_r(x["estimate"], 1),
                        ci=[_r(x["ci"][0], 1), _r(x["ci"][1], 1)], rejected=bool(x.get("rejected")),
                        label="AI pick higher" if x.get("rejected") and "higher" in concl else
                        "AI pick lower" if x.get("rejected") and "lower" in concl else "no clear difference"))
    if fam:
        add["family1"] = fam
    tp = results.get("ten_percent_rule") or {}
    if tp.get("ratio") is not None:
        add["prespec_rule10"] = dict(A=nm(A), T=nm(tp.get("T_star")), T_code=tp.get("T_star"), label=tp.get("label"),
                                     ratio=_r(100 * tp["ratio"], 1), ci=[_r(100 * c, 1) for c in tp["ci"]] if tp.get("ci") else None)
    s4p = final_dir / "stage4_learning.json"
    if s4p.exists() and "league" in out:
        isl = _load(s4p).get("islands") or {}
        out["league"]["heldout_leaders"] = {k: [_r(g["U_R2"], 1) for g in sorted(v, key=lambda g: g["generation"])]
                                            for k, v in sorted(isl.items())}
    cls = {m["name"]: m.get("class") for m in rs.get("members", [])}
    pt = s3.get("per_target") or {}
    wb = {k: v.get("S_adv_whitebox") for k, v in pt.items() if v.get("S_adv_whitebox") is not None}
    ai_wb = [v for k, v in wb.items() if cls.get(k) == "ai"]
    ct_wb = [v for k, v in wb.items() if cls.get(k) == "control"]
    if A in wb and C in wb and ai_wb and ct_wb:
        add["whitebox"] = dict(A=_r(wb[A], 1), C=_r(wb[C], 1), ai_min=_r(min(ai_wb), 1), ai_max=_r(max(ai_wb), 1),
                               control_min=_r(min(ct_wb), 1), control_max=_r(max(ct_wb), 1),
                               label="descriptive (an attacker that can read the strategy's rules; not part of the measure decided before seeing the results)")
    pop = (fr or {}).get("population") or {}
    s6p = final_dir / "stage6_sensitivity.json"
    ml = (_load(s6p).get("method_level") or {}) if s6p.exists() else {}
    if pop.get("agents_U_range"):
        rr = lambda xs: [_r(x, 1) for x in xs]  # noqa: E731
        add["population"] = dict(
            label="comparison decided before seeing the results; the ranges and medians are descriptive",
            n_agents=len(pop.get("agents") or []), n_controls=len(pop.get("controls") or []),
            ai_U=rr(pop["agents_U_range"]), ai_Sadv=rr(pop["agents_S_adv_range"]),
            ctrl_U=rr(pop["other_four_controls_U_range"]), ctrl_Sadv=rr(pop["other_four_controls_S_adv_range"]),
            med_U=[_r(pop["median_U"]["agents"], 1), _r(pop["median_U"]["controls"], 1)],
            med_Sadv=[_r(pop["median_S_adv"]["agents"], 1), _r(pop["median_S_adv"]["controls"], 1)],
            method_mean=_r(ml.get("centre"), 1), method_ci=[_r(ml["ci"][0], 1), _r(ml["ci"][1], 1)] if ml.get("ci") else None,
            A_below_all=bool(ml.get("deltas")) and max(ml["deltas"]) < 0)
    sc = _load(sense_check) if Path(sense_check).exists() else None
    if sc:
        tot = sc["A1_budget"]["totals"]
        per_agent = sc["A2_agent_search"]["per_agent"]
        a5 = sc["A5_ai_vs_control_winners"]
        nctl = len(a5["control_winners"])
        ai = a5["ai"]
        beat_s2 = sorted((k for k, v in ai.items() if v["beats_on_S2"] >= nctl - 1), key=lambda k: -ai[k]["S2"])
        a6 = (sc.get("A6_transfer") or {}).get("rows", {}).get(A) or {}
        add["fair_shot"] = dict(
            label="EXPLORATORY (sense check, looked at after the results were in)",
            gen_minutes=GEN_OPEN_MINUTES,
            agent_candidates=sum(g["distinct_candidates"] for a in per_agent.values() for g in a["generations"]),
            control_evals=tot["control_evals_total"], control_seeds=nctl,
            control_games_M=_r(tot["control_all_seeds"] / 1e6, 1), league_games_M=_r(tot["league_agents"] / 1e6, 1),
            games_ratio=_r(tot["control_over_agents"], 1),
            ai_entries=len(ai), ai_beat_all_but_one_S2=[nm(k) for k in beat_s2],
            ai_all_beat_all_but_one_Sadv=all(v["beats_on_S_adv"] >= nctl - 1 for v in ai.values()),
            A_sadv_selection=_r(a6.get("dev_S_adv_sel"), 1), A_sadv_final=_r(a6.get("oracle_S_adv_i"), 1))
        out["sources"].append("iter2/analysis/sense_check.json")
    return add


def glossary() -> list:
    from negotiation import tactics
    return [dict(code_name=f, name=tactics.PLAIN_NAMES[f],
                 description=(tactics.CLASSES[f].__doc__ or "").strip().split("\n")[0]) for f in tactics.FAMILIES]


def real(final_dir: Path = FINAL_DIR, mock: bool = False, names_path: Path = NAMES) -> dict:
    """The real (or mock) data file from a final2 output directory."""
    final_dir = Path(final_dir)
    results = _load(final_dir / "results.json")
    s1, s3, s5 = (_load(final_dir / f) for f in ("stage1_primary.json", "stage3_exploitability.json", "stage5_population.json"))
    started = _load(final_dir / "started.json") if (final_dir / "started.json").exists() else {}
    inp = started.get("inputs") or {}
    rs = _load(_rel(inp["ranking_set"]["path"]) if "ranking_set" in inp else RANKING)
    manifest = _load(_rel(inp["manifest_r2"]["path"]) if "manifest_r2" in inp else MANIFEST_R2)
    real_rs = _load(RANKING)
    names = _load(names_path)["strategies"]
    provenance = load_provenance()
    rs_by = {m["name"]: m for m in rs["members"]}
    opps = opponents_of(manifest)
    missing = [o for o in s1["table"]["opponents"] if o not in opps]
    if missing:
        raise ValueError(f"{len(missing)} R2 opponents of stage 1 are not in the R2 manifest (e.g. {missing[0]})")
    mapping = member_map(names, real_rs, rs, mock)
    strategies, names_by_member = [], {}
    plain = {mapping[n["code_name"]]: n["name"] for n in names if mapping.get(n["code_name"])}
    site = {mapping[n["code_name"]] for n in names if n.get("site") and mapping.get(n["code_name"])}
    for n in names:
        member = mapping.get(n["code_name"])
        if member is None or member not in s1["members"]:
            continue
        names_by_member[member] = n
        if not n.get("site"):
            continue
        rs_m = dict(rs_by[member])
        if mock:
            rs_m["tier"] = n["tier"]
        strategies.append(_site_strategy(n, member, rs_m, s1, s3, s5, opps, plain, provenance, site))
    for s in strategies:
        if mock:
            s["placeholder"] = True
    if not mock:
        after_test_notes(strategies, results, names_by_member)
    sel = _load(SELECTION) if SELECTION.exists() else {}
    league = sorted(p.parent.name for p in LEAGUE.glob("gen_*/close/results.json"))
    status = "placeholder" if mock or results.get("mode") != "production" else "final"
    note = (f"PLACEHOLDER (MOCK): built from the dry-run mock outputs in {final_dir}; the members are mock strategies "
            "mapped to real names by role. NOT results; for tests only." if status == "placeholder" else
            f"Final results: the study's one-time final test ({results.get('finished_utc', '')}), against test "
            "opponents that neither side had seen. Shares of the pie in percent, averaged over all games, including "
            "games that ended with no deal (they count as 0).")
    data = dict(
        schema="hagglelab/1", status=status, note=note,
        game=dict(rounds=5, unit="share of the pie (%)", expected_pie_points=round(101 / 3, 4)),
        tiers=placeholder()["tiers"],
        groups=[dict(id="people", name="An everyday haggler", pools=["C", "H"],
                     description="Everyday haggling styles: the 12 common tactics (with new settings not used in "
                                 "practice), and computer models fitted to real online bargaining chats (models of "
                                 "human haggling, not real people)."),
                dict(id="pro", name="A pro or software agent", pools=["L"],
                     description="Published negotiation programs from the research literature, re-built for this "
                                 "game; none of them was among the practice opponents."),
                dict(id="ai", name="An AI negotiator", pools=["A"],
                     description="Strategies written for the test by separate AI agents; no strategy met them before "
                                 "the final test."),
                dict(id="all", name="Not sure", pools=["C", "L", "A", "H"], description="All four groups, weighted equally.")],
        strategies=strategies,
        bots=[{k: b[k] for k in ("id", "name", "name_by_role", "code_name", "difficulty", "kind", "description", "tip", "js_impl")
               if k in b} for b in REAL_BOTS],
        headline=headline(results, s1, s5, strategies, rs_by, names_by_member, opps),
        opponent_glossary=glossary(),
        research=dict(verdict=results.get("verdict"), primary={k: results["primary"].get(k) for k in ("estimate", "se", "df", "ci")},
                      ten_percent_rule=results.get("ten_percent_rule"), delta_without_H=results.get("delta_without_H"),
                      frontier=results.get("frontier"), flags=results.get("flags"), oracle_source=results.get("oracle_source"),
                      stage_files=results.get("stage_files"), A_star=results.get("A_star"), C_star=results.get("C_star"),
                      selection_winner=((sel.get("pools") or {}).get("A_star") or {}).get("winner"),
                      league_closes=league,
                      findings=findings(results, s1, strategies, names_by_member, opps, final_dir=final_dir, s3=s3,
                                        rs=rs)),
        sources=dict(final_dir=str(final_dir.relative_to(ROOT)) if final_dir.is_relative_to(ROOT) else str(final_dir),
                     ranking_set=inp.get("ranking_set", {}).get("path", "iter2/freeze/ranking_set.json"),
                     manifest_r2=inp.get("manifest_r2", {}).get("path", "iter2/heldout/manifest_r2.json"),
                     names="app/data/strategy_names_v2.json"),
    )
    return data


# =====================================================================================================================
# Strategy guide (report/strategies_v2.md)
# =====================================================================================================================
TIER_TXT = {1: "memorize it", 2: "one-page cheat sheet", 3: "needs a computer"}
ROLE_TXT = {"seller": "If you are the seller", "buyer": "If you are the buyer"}


def for_role(x, role: str):
    """A text that may be written per role ({"seller": ..., "buyer": ...}): the role's own, or the shared text."""
    if isinstance(x, dict):
        return x.get(role)
    return x


def guide_md(names_path: Path = NAMES, provenance_path: Path = PROVENANCE) -> str:
    """The plain strategy guide, one section per finalist, with the seller's and the buyer's side kept apart."""
    d = _load(names_path)
    prov = load_provenance(provenance_path)
    rs = {m["name"]: m for m in _load(RANKING)["members"]}
    L = ["# Strategy guide: the 26 finalists", "",
         "Generated by `scripts/site/build_hagglelab.py --guide` from `app/data/strategy_names_v2.json` (and "
         "`app/data/provenance_v2.json` for where each strategy came from); do not edit by hand. Every finalist of the "
         "study's final test is here, with its plain name, the code name used in the research, where it came from, how "
         "hard it is to carry out (memorize it, one-page cheat sheet, or needs a computer), and, separately for the "
         "seller and for the buyer, how it plays, a cheat sheet you can follow by hand where one exists, and why it is "
         "built that way.", "",
         "The game: one item, one price on a 0-100 scale, 5 rounds. In each round the seller names a price (the ask), "
         "then the buyer names one (the bid); either side can say yes to the other's latest price. After the buyer's "
         "round-5 bid the seller can only say yes or no. A seller's **cost** is the least it can sell for without "
         "losing money, and its **room** is 100 minus its cost; a buyer's **value** is the most the item is worth to it. "
         "A **share of the pie** is the part of the gap between the buyer's value and the seller's cost that a side "
         "keeps, averaged over all games, including games that end with no deal (they count as 0); 50% means a side "
         "kept half of what was on the table on average, failed haggles included; it does not mean every deal was "
         "split evenly. The numbers quoted under \"Why it is built this way\" come from "
         "the final test (`iter2/final2/`, via `app/data/hagglelab.json`); the split by role was looked at after the "
         "results were in.", "",
         "| Plain name | Code name | Where it came from | How hard | In the practice simulator |", "|---|---|---|---|---|"]
    for n in d["strategies"]:
        sim = "yes" if n.get("js_impl") else "no"
        L.append(f"| {n['name']} | `{n['code_name']}` | {origin_of(n, prov)['label']} | {TIER_TXT[n['tier']]} | {sim} |")
    missing = sorted(set(rs) - {n["code_name"] for n in d["strategies"]})
    if missing:
        raise ValueError(f"ranking-set members without a name: {missing}")
    for n in d["strategies"]:
        o = origin_of(n, prov)
        lab = o["label"]
        L += ["", f"## {n['name']} (`{n['code_name']}`)", "",
              f"How hard: {TIER_TXT[n['tier']]}. Where it came from: {lab[0].lower() + lab[1:]}"
              + (f"; in the study: {', '.join(n['roles'])}" if n.get("roles") else "") + ".", ""]
        if isinstance(n.get("idea"), str):
            L += [f"**The idea.** {n['idea']}", ""]
        L += [n["description"]]
        if isinstance(o.get("detail"), str) or isinstance(o.get("statement"), str):
            L += ["", f"**Where it came from.** {lab}." + (f" {o['detail']}" if isinstance(o.get("detail"), str) else "")]
            if isinstance(o.get("statement"), str):
                L += ["", o["statement"]]
        for cp in o.get("closest_published") or []:
            if not cp.get("role") and isinstance(cp.get("differs", ""), str):
                L.append(f"- Closest published idea: {cp.get('name', '')} ({cp.get('citation', '')}). {cp.get('differs', '')}")
        for role in ("seller", "buyer"):
            L += ["", f"### {ROLE_TXT[role]}", ""]
            idea = for_role(n.get("idea"), role)
            if idea and not isinstance(n.get("idea"), str):
                L += [f"**The idea.** {idea}", ""]
            L += [f"How it plays: {n[role]}"]
            det, stm = for_role(o.get("detail"), role), for_role(o.get("statement"), role)
            if not isinstance(o.get("detail"), str) and det:
                L += ["", f"**Where it came from.** {lab}. {det}"]
            if not isinstance(o.get("statement"), str) and stm:
                L += ["", stm]
            own = [cp for cp in o.get("closest_published") or []
                   if cp.get("role") == role or (not cp.get("role") and not isinstance(cp.get("differs", ""), str))]
            for cp in own:
                L.append(f"- Closest published idea: {cp.get('name', '')} ({cp.get('citation', '')}). "
                         f"{for_role(cp.get('differs'), role) or ''}")
            cs = (n.get("cheat_sheet") or {}).get(role)
            if cs:
                L += ["", "Cheat sheet:", ""] + [f"{i + 1}. {x}" for i, x in enumerate(cs)]
            note = (n.get("steps_note") or {}).get(role)
            if note:
                L += ["", f"*Note on the steps.* {note}"]
            mot = (n.get("motivation") or {}).get(role)
            if mot:
                L += ["", "Why it is built this way:", ""] + [f"- {x}" for x in mot]
        if not n.get("js_impl"):
            L += ["", f"Not in the practice simulator: {n.get('not_in_simulator', '')}"]
    return "\n".join(L) + "\n"


def write_validated(data: dict, out: Path) -> int:
    errors = validate(data)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    print("wrote", out)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--placeholder", action="store_true", help="write the placeholder file")
    ap.add_argument("--mock", type=Path, help="build from a dry-run output directory (tests only; needs --out)")
    ap.add_argument("--final-dir", type=Path, default=FINAL_DIR, help="the final evaluation's output directory")
    ap.add_argument("--guide", action="store_true", help="only write report/strategies_v2.md")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    if a.guide:
        GUIDE_MD.write_text(guide_md())
        print("wrote", GUIDE_MD)
        return 0
    if a.placeholder:
        return write_validated(placeholder(), a.out)
    if a.mock:
        if a.out.resolve() == OUT.resolve():
            ap.error("--mock data must not be written to app/data/hagglelab.json: give --out")
        return write_validated(real(_rel(a.mock), mock=True), a.out)
    if not (Path(a.final_dir) / "results.json").exists():
        print(f"{a.final_dir}/results.json is missing: the final evaluation has not finished. Nothing written "
              f"({a.out} is unchanged).", file=sys.stderr)
        return 2
    rc = write_validated(real(_rel(a.final_dir)), a.out)
    if rc == 0 and a.out.resolve() == OUT.resolve():
        GUIDE_MD.write_text(guide_md())
        print("wrote", GUIDE_MD)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())

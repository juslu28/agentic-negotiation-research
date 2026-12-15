"""Build ``app/data/hagglelab.json``, the data of the HaggleLab website (contract: ``docs/hagglelab_data.md``).

Run from the repository root::

    python scripts/site/build_hagglelab.py --placeholder      # the placeholder file (status "placeholder")

Only the placeholder mode exists so far. Its scores are FAKE (repeated-digit numbers such as 44.44), there only
so the pages and the recommender can be built and tested; the site says so on every page that uses them. The
real build (status "preliminary" or "final") will fill ``scores``, ``weaknesses`` and ``headline`` from the
iteration-2 results and keep the texts, templates and bots below. The file is validated before it is written.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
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
    ("search_champion", "The Search Champion", "C*", 3,
     "The best strategy found by automated search without AI designers. Placeholder until the final results.",
     "Placeholder: the reasons will come from the final results.",
     tpl([1.0, 0.8, 0.65, 0.5, 0.35]), None, [HOLDOUT_W, COMMIT_W], (49.99, 27.77)),
    ("pocket_rule", "The Pocket Rule", "pocket", 1,
     "Open high, give up a set share of your room each round, and accept anything at least as good as your "
     "next price.",
     "Steady, predictable steps leave you room to move without signalling panic.",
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
     "Ask high and do not rush: they will come to you.", dict(family="pushover", params=dict(psi=5))),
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
     "Do not concede into silence. Hold your price; their final offer depends on your last one.", dict(family="holdout", params=dict(delta=4))),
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
        tiers=[dict(tier=1, name="Simple", short="Pocket rule: a few numbers you can keep in your head"),
               dict(tier=2, name="Moderate", short="Cheat sheet: a price table plus one or two if-then reactions"),
               dict(tier=3, name="Needs a computer", short="Computer-assisted: use the practice coach to work out each move")],
        groups=[dict(id="people", name="A typical person", pools=["C", "H"], description="Everyday hagglers: common tactics and models fitted to real bargaining chats."),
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--placeholder", action="store_true", help="write the placeholder file")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    if not a.placeholder:
        ap.error("only --placeholder exists so far; the real build comes with the final results")
    data = placeholder()
    errors = validate(data)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    a.out.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    print("wrote", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

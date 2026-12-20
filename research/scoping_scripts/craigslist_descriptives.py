"""Quick descriptives for CraigslistBargain (He et al. 2018).

Usage: python -I research/scoping_scripts/craigslist_descriptives.py <dir with train_parsed.json dev_parsed.json test.json>
Raw files come from the CodaLab bundles used by the HuggingFace loader.
Nothing here writes data to disk; it only prints aggregate statistics.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import mean

import numpy as np

root = Path(sys.argv[1])
splits = {
    "train": json.loads((root / "train_parsed.json").read_text()),
    "dev": json.loads((root / "dev_parsed.json").read_text()),
    "test": json.loads((root / "test.json").read_text()),
}

OFFER_INTENTS = {"init-price", "counter-price", "insist"}  # utterances that propose a price
CLAIMS = {
    "final": re.compile(r"\bfinal\b", re.I),
    "lowest/highest/best I can": re.compile(r"\b(lowest|highest|bottom|best i can|best i could)\b", re.I),
    "firm": re.compile(r"\bfirm\b", re.I),
    "another buyer/offer": re.compile(
        r"\b(an?other|other|second|more) (buyers?|offers?|people|person|interested)\b"
        r"|\bsomeone else\b|\b(other|another) (one|place|seller|listing)\b",
        re.I),
    # stricter: speaker asserts an outside option ("I have another offer", "someone else is interested")
    "outside option (strict)": re.compile(
        r"\b(i|we)('ve| have|'ve got| got| already have)( got)? (an?other|other|\d+|two|three|several|more) "
        r"(other )?(buyers?|offers?|people|person|interested|listing|deal)\b"
        r"|\bsomeone else (is |who is |that is |who's |that's )?(interested|looking|offer|willing|coming)"
        r"|\bbetter (deal|offer|price) (for|at|on|from|elsewhere)\b",
        re.I),
    "cash": re.compile(r"\bcash\b", re.I),
    "budget/afford": re.compile(r"\b(budget|afford)\b", re.I),
    "walk away/deal-breaker": re.compile(r"\b(walk away|no deal|take it or leave it|deal breaker)\b", re.I),
}


def q(xs, ps=(5, 10, 25, 50, 75, 90, 95)):
    xs = np.asarray([x for x in xs if x is not None and np.isfinite(x)])
    return "n=%d mean=%.3f " % (len(xs), xs.mean()) + " ".join(
        "p%d=%.3f" % (p, np.percentile(xs, p)) for p in ps)


def roles(d):
    kbs = d["scenario"]["kbs"]
    role = {i: kb["personal"]["Role"] for i, kb in enumerate(kbs)}
    tgt = {kb["personal"]["Role"]: kb["personal"]["Target"] for kb in kbs}
    listing = kbs[0]["item"]["Price"]
    return role, tgt, listing


def is_deal(d):
    o = d.get("outcome") or {}
    return o.get("reward") == 1 and o.get("offer") is not None


all_d = [d for s in splits.values() for d in s]
parsed = splits["train"] + splits["dev"]

print("== Sizes")
for k, v in splits.items():
    print(k, len(v), "dialogues; deal share = %.3f" % mean(is_deal(d) for d in v))
print("all", len(all_d), "deal share = %.3f" % mean(is_deal(d) for d in all_d))
print("unique scenarios", len({d["scenario_uuid"] for d in all_d}),
      "unique Craigslist posts", len({d["scenario"]["post_id"] for d in all_d}))
print("posts shared across splits:",
      len({d["scenario"]["post_id"] for d in splits["train"]}
          & {d["scenario"]["post_id"] for d in splits["test"] + splits["dev"]}))
print("categories", Counter(d["scenario"]["category"] for d in all_d))

print("\n== Outcome types (all splits)")
oc = Counter()
for d in all_d:
    acts = [e["action"] for e in d["events"]]
    if is_deal(d):
        oc["deal (offer accepted)"] += 1
    elif "reject" in acts:
        oc["final offer rejected"] += 1
    elif "quit" in acts:
        oc["quit"] += 1
    else:
        oc["other / no formal outcome"] += 1
print(oc)

print("\n== Targets relative to listing price")
print("buyer target / listing:", Counter(round(roles(d)[1]["buyer"] / roles(d)[2], 2)
                                         for d in all_d if roles(d)[2] > 0).most_common(6))
print("seller target == listing:", mean(roles(d)[1]["seller"] == roles(d)[2] for d in all_d))
print("deal share by buyer target ratio:")
by = {}
for d in all_d:
    _, t, L = roles(d)
    if L > 0:
        by.setdefault(round(t["buyer"] / L, 1), []).append(is_deal(d))
for k in sorted(by):
    print("  %.1f  n=%d  deal=%.3f" % (k, len(by[k]), mean(by[k])))

print("\n== First offers (train+dev, rule-based parser prices)")
b_first, s_counter, first_mover = [], [], Counter()
for d in parsed:
    role, t, L = roles(d)
    if L <= 0:
        continue
    bf = None
    for e in d["events"]:
        if e["action"] != "message":
            continue
        m = e.get("metadata") or {}
        if m.get("intent") in OFFER_INTENTS and m.get("price"):
            r = role[e["agent"]]
            if bf is None:
                first_mover[r] += 1
                if r == "seller":
                    break  # seller opened; buyer-first stats use buyer-opened dialogues
                bf = m["price"] / L
            elif r == "seller":
                b_first.append(bf)
                s_counter.append(m["price"] / L)
                bf = "done"
                break
    if isinstance(bf, float):
        b_first.append(bf)  # buyer opened but seller never countered with a price
print("who names the first price:", first_mover)
print("buyer first offer / listing:", q(b_first))
print("  share > 1.0 (likely parser error or anchoring above list):",
      round(mean(x > 1 for x in b_first), 3))
print("seller first counter / listing:", q(s_counter))
print("  share of seller counters exactly at listing: %.3f" % mean(abs(x - 1) < 1e-9 for x in s_counter))

print("\n== Buyer opening vs private target; concession paths (train+dev)")
eq, below, nprop, steps = [], [], Counter(), {"buyer": [], "seller": []}
for d in parsed:
    role, t, L = roles(d)
    if L <= 0:
        continue
    path = {"buyer": [], "seller": []}
    for e in d["events"]:
        m = e.get("metadata") or {}
        if e["action"] == "message" and m.get("intent") in OFFER_INTENTS and m.get("price"):
            path[role[e["agent"]]].append(m["price"] / L)
    if path["buyer"]:
        bt = t["buyer"] / L
        eq.append(abs(path["buyer"][0] - bt) < 0.005)
        below.append(path["buyer"][0] < bt - 0.005)
    for r in path:
        nprop[(r, min(len(path[r]), 4))] += 1
        p = path[r]
        steps[r] += [abs(b - a) for a, b in zip(p, p[1:]) if b != a]
print("buyer opening == own target: %.3f; below target: %.3f" % (mean(eq), mean(below)))
print("parsed price proposals per side (4 = 4+):", sorted(nprop.items()))
for r in steps:
    print("%s concession step (|change|/listing), non-zero steps:" % r, q(steps[r]))

print("\n== Final price (deals, all splits)")
fl, fb, fn = [], [], []
for d in all_d:
    if not is_deal(d):
        continue
    _, t, L = roles(d)
    p = d["outcome"]["offer"]["price"]
    if L <= 0 or p is None:
        continue
    fl.append(p / L)
    fb.append(p / t["buyer"])
    if L != t["buyer"]:
        fn.append((p - t["buyer"]) / (L - t["buyer"]))  # 0 = buyer target, 1 = listing
print("final / listing:", q(fl))
print("final / buyer target:", q(fb))
print("(final - buyer target)/(listing - buyer target):", q(fn))
print("share of deals above listing: %.3f; below buyer target: %.3f"
      % (mean(x > 1 for x in fl), mean(x < 1 for x in fb)))

print("\n== Length")
msgs = [sum(e["action"] == "message" for e in d["events"]) for d in all_d]
print("messages per dialogue:", q(msgs))
print("events per dialogue (incl. offer/accept/quit):", q([len(d["events"]) for d in all_d]))

print("\n== Dialogue acts (train+dev message events)")
ic = Counter((e.get("metadata") or {}).get("intent") for d in parsed for e in d["events"]
             if e["action"] == "message")
tot = sum(ic.values())
for k, v in ic.most_common():
    print("  %-14s %6d  %.3f" % (k, v, v / tot))

print("\n== Claim keywords (all splits, message events)")
utt = [(roles(d)[0][e["agent"]], e["data"]) for d in all_d for e in d["events"]
       if e["action"] == "message" and isinstance(e["data"], str)]
print("utterances:", len(utt))
for name, rx in CLAIMS.items():
    hits = Counter(r for r, u in utt if rx.search(u))
    dial = mean(any(rx.search(e["data"]) for e in d["events"]
                    if e["action"] == "message" and isinstance(e["data"], str)) for d in all_d)
    print("  %-26s utt share=%.4f (buyer %d, seller %d); dialogues with >=1: %.3f"
          % (name, sum(hits.values()) / len(utt), hits["buyer"], hits["seller"], dial))

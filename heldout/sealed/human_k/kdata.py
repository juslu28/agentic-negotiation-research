"""Variant K, data side: decision records from CraigslistBargain (SEALED).

K reads the repository's text-free schema (``negotiation.data.craigslist``)
read-only. DEV only, unless the freeze manifest exists (the repository's guard
plus K's own check in ``fit_k``). This module does not import the repository's
human-model code (``negotiation.opponents.human``, ``negotiation.data.fit_human``).

What is extracted
-----------------
* Alternating E0-analog moves per dialogue. The listing is the seller's turn-0
  offer, and consecutive same-side proposals merge (the latest stands). A
  proposal or structured offer at or beyond the opponent's standing price is an
  ACCEPT, and reject or quit is a WALK. Parsed prices outside [0.2, 1.5] x
  listing are parser noise. Only dialogues with parser metadata and at least
  one valid parsed proposal are used.
* Decision records: one per response to a standing opponent offer, with:
    x     relative gap |own last - opponent standing| / seller's effective opening
    r     own offers made so far (1, 2, 3+; the seller's opening counts)
    kopp  opponent's last concession fraction (NaN if none yet)
    cown  own cumulative concession / effective opening
    act   0 counter, 1 accept, 2 walk
    kappa concession fraction of the gap for counters (0 = insist)
    cell  category x buyer-target band (index into CELLS)
* Buyer first responses to the seller's opening: act and rho1 (counter / opening).
* Effective seller openings omega (/ listing).
* Level-mapping ratios (K3 in SPEC.md), one per usable dialogue:
    seller: effective opening / buyer target   (the seller's markup over the zone's low end)
    buyer:  buyer's first counter / listing    (the buyer's opening below the zone's high end)
"""
from __future__ import annotations

import numpy as np

from negotiation.data import craigslist as cl

VALID = (0.2, 1.5)
TOL = 0.005
CATEGORIES = ("bike", "car", "electronics", "furniture", "housing", "phone")
BANDS = ("lo", "hi")
CELLS = tuple(f"{c}-{b}" for c in CATEGORIES for b in BANDS)
OPP = {"buyer": "seller", "seller": "buyer"}
COUNTER, ACCEPT_A, WALK_A = 0, 1, 2
_KIND = {"offer": COUNTER, "accept": ACCEPT_A, "walk": WALK_A}


def cell_of(d) -> str:
    return f"{d.category}-{'lo' if d.buyer_target_ratio <= 0.705 else 'hi'}"


def _valid(r) -> bool:
    return r is not None and VALID[0] <= r <= VALID[1]


def usable(d) -> bool:
    return (d.has_parser_metadata and d.listing_price > 0
            and any(_valid(p) for _, p in d.proposals()))


def moves(d) -> list:
    mv = [["seller", "offer", 1.0]]
    for e in d.events:
        if mv[-1][1] != "offer":
            break
        r = e.role
        prop = e.is_price_proposal or e.action == "offer"
        if prop and not _valid(e.price_ratio):
            if e.action == "offer":
                break
            prop = False
        if not prop:
            if e.action == "accept" and mv[-1][0] == OPP[r]:
                mv.append([r, "accept", mv[-1][2]])
            elif e.action in ("reject", "quit"):
                mv.append([r, "walk", None])
            continue
        p = e.price_ratio
        opp = next((m for m in reversed(mv) if m[0] == OPP[r] and m[1] == "offer"), None)
        if opp is not None and ((r == "seller" and p <= opp[2] + TOL)
                                or (r == "buyer" and p >= opp[2] - TOL)):
            mv.append([r, "accept", opp[2]])
            continue
        if mv[-1][0] == r:
            mv[-1][2] = p
        else:
            mv.append([r, "offer", p])
    return mv


def records(dialogues) -> dict:
    """All K inputs from a list of (usable) dialogues, as plain lists."""
    dec = {r: {k: [] for k in ("x", "r", "kopp", "cown", "act", "kappa", "cell")}
           for r in ("seller", "buyer")}
    first = {"act": [], "rho": [], "cell": []}
    omega = {"v": [], "cell": []}
    level = {"seller": {"v": [], "cell": []}, "buyer": {"v": [], "cell": []}}
    for d in dialogues:
        mv = moves(d)
        if len(mv) < 2:
            continue
        ci = CELLS.index(cell_of(d))
        R = mv[0][2]
        omega["v"].append(R)
        omega["cell"].append(ci)
        offers = {"seller": [R], "buyer": []}
        lastk = {"seller": None, "buyer": None}
        for role, kind, p in mv[1:]:
            o = OPP[role]
            if role == "buyer" and not offers["buyer"]:
                first["act"].append(_KIND[kind])
                first["rho"].append(p / R if kind == "offer" else float("nan"))
                first["cell"].append(ci)
            elif offers[o]:
                a, s = offers[role][-1], offers[o][-1]
                gap = (a - s) if role == "seller" else (s - a)
                own0 = offers[role][0]
                kap = 0.0
                if kind == "offer" and gap > 1e-9:
                    kap = min(max(((a - p) if role == "seller" else (p - a)) / gap, 0.0), 1.0)
                rr = dec[role]
                rr["x"].append(min(max(gap / R, 0.0), 1.0))
                rr["r"].append(min(len(offers[role]), 3))
                rr["kopp"].append(float("nan") if lastk[o] is None else lastk[o])
                rr["cown"].append(max(((own0 - a) if role == "seller" else (a - own0)) / R, 0.0))
                rr["act"].append(_KIND[kind])
                rr["kappa"].append(kap)
                rr["cell"].append(ci)
                if kind == "offer" and gap > 1e-9:
                    lastk[role] = kap
            if kind == "offer":
                offers[role].append(p)
        # K3 scenario-zone mapping: seller's cost <-> the scenario's buyer target b*L,
        # buyer's value <-> the listing L (see SPEC.md)
        level["seller"]["v"].append(R / d.buyer_target_ratio)     # effective opening / (b*L)
        level["seller"]["cell"].append(ci)
        if offers["buyer"]:
            level["buyer"]["v"].append(offers["buyer"][0])          # first counter / L
            level["buyer"]["cell"].append(ci)
    return {"decisions": dec, "first": first, "omega": omega, "level": level}


def load_partition(partition: str = "dev", allow_heldout: bool = False) -> list:
    """Usable dialogues of one partition through the repository's guarded loader."""
    return [d for d in cl.load_dialogues(partition, allow_heldout=allow_heldout) if usable(d)]

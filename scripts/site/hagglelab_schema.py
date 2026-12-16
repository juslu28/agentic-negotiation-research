"""Validator for ``app/data/hagglelab.json`` (the HaggleLab data contract, ``docs/hagglelab_data.md``).

``validate(data)`` returns a list of error strings (empty when the file is valid). It is used by
``scripts/site/build_hagglelab.py`` before writing and by ``tests/test_hagglelab_data.py``.
"""
from __future__ import annotations

import re
from pathlib import Path

STATUSES = ("placeholder", "preliminary", "final")
GROUPS = ("people", "pro", "ai", "all")
ROLES = ("seller", "buyer")
BASES = ("room", "range")
BOTS_JS = Path(__file__).resolve().parents[2] / "app" / "js" / "hagglelab" / "bots.js"


def js_families() -> set:
    """Family names registered in bots.js (the FAMILIES table)."""
    text = BOTS_JS.read_text()
    block = text[text.index("var FAMILIES = {"):]
    block = block[:block.index("};")]
    return set(re.findall(r"(\w+)\s*:", block))


def _num(x, lo=None, hi=None):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and (lo is None or x >= lo) and (hi is None or x <= hi)


def _template(tpl, where, err):
    if not isinstance(tpl, dict):
        return err.append(f"{where}: plan template must be an object")
    if tpl.get("basis") not in BASES:
        err.append(f"{where}: basis must be one of {BASES}")
    t = tpl.get("targets")
    if not (isinstance(t, list) and len(t) == 5 and all(_num(x, 0, 1) for x in t)):
        err.append(f"{where}: targets must be 5 fractions in [0, 1]")
    elif tpl.get("open") != t[0]:
        err.append(f"{where}: open must equal targets[0]")
    acc = tpl.get("accept", {})
    if not isinstance(acc, dict) or ("at_least" in acc and acc["at_least"] is not None and not _num(acc["at_least"], 0, 1)):
        err.append(f"{where}: accept must be {{next, at_least}}")
    fin = tpl.get("final", {})
    if not isinstance(fin, dict) or ("at_least" in fin and fin["at_least"] is not None and not _num(fin["at_least"], 0, 1)):
        err.append(f"{where}: final must be {{at_least}}")
    elif fin.get("plus") is not None and not _num(fin["plus"], 0, 100):
        err.append(f"{where}: final.plus must be whole points in 0..100")
    off = tpl.get("offsets")
    if off is not None and not (isinstance(off, list) and len(off) == 5 and all(_num(x, -100, 100) and int(x) == x for x in off)):
        err.append(f"{where}: offsets must be 5 whole numbers of points")
    wa = tpl.get("walk_away", {})
    if not isinstance(wa, dict) or not _num(wa.get("room", 0), 0, 1):
        err.append(f"{where}: walk_away.room must be a fraction")
    r = tpl.get("reactions", [])
    if not (isinstance(r, list) and len(r) <= 2 and all(isinstance(x, dict) and {"if", "then"} <= set(x) for x in r)):
        err.append(f"{where}: reactions must be at most 2 {{if, then}} items")


def _impl(impl, where, fams, err):
    if impl is None:
        return
    if not isinstance(impl, dict) or impl.get("family") not in fams or not isinstance(impl.get("params", {}), dict):
        err.append(f"{where}: js_impl must be null or {{family, params}} with a family from bots.js")


def validate(data: dict) -> list:
    err: list = []
    fams = js_families()
    if data.get("schema") != "hagglelab/1":
        err.append('schema must be "hagglelab/1"')
    if data.get("status") not in STATUSES:
        err.append(f"status must be one of {STATUSES}")
    groups = data.get("groups", [])
    if sorted(g.get("id") for g in groups) != sorted(GROUPS):
        err.append(f"groups must be exactly {GROUPS}")
    if sorted(t.get("tier") for t in data.get("tiers", [])) != [1, 2, 3]:
        err.append("tiers must describe tiers 1, 2 and 3")
    strategies, bots = data.get("strategies", []), data.get("bots", [])
    ids = [s.get("id") for s in strategies] + [b.get("id") for b in bots]
    known = set(ids)
    for s in strategies:
        w = f"strategy {s.get('id')}"
        for k in ("id", "name", "code_name", "description", "why"):
            if not (isinstance(s.get(k), str) and s[k].strip()):
                err.append(f"{w}: {k} is required text")
        if s.get("tier") not in (1, 2, 3):
            err.append(f"{w}: tier must be 1, 2 or 3")
        pt = s.get("plan_template", {})
        if pt is None and s.get("coach") is False:
            pass                                    # not in the simulator: no plan table, no coach
        else:
            for role in ROLES:
                _template((pt or {}).get(role), f"{w} plan_template.{role}", err)
        if s.get("coach") is False and s.get("js_impl"):
            err.append(f"{w}: a strategy outside the simulator (coach false) has no js_impl")
        sc = s.get("scores", {})
        for g in GROUPS:
            x = sc.get(g)
            sadv_ok = isinstance(x, dict) and "S_adv" in x and x["S_adv"] is None   # exploitability not run
            if not (isinstance(x, dict) and _num(x.get("U")) and (_num(x.get("S_adv")) or sadv_ok)
                    and _num(x.get("deal_rate"), 0, 1)):
                err.append(f"{w}: scores.{g} needs U, S_adv (null if not run) and deal_rate")
        for k, x in enumerate(s.get("weaknesses", [])):
            if not all(isinstance(x.get(f), str) and x[f] for f in ("opponent_id", "opponent_name", "why", "counter")):
                err.append(f"{w}: weakness {k} needs opponent_id, opponent_name, why and counter")
        _impl(s.get("js_impl"), w, fams, err)
        if data.get("status") == "placeholder" and s.get("placeholder") is not True:
            err.append(f"{w}: placeholder data must mark every strategy placeholder: true")
    for b in bots:
        w = f"bot {b.get('id')}"
        for k in ("id", "name", "code_name", "description", "tip"):
            if not (isinstance(b.get(k), str) and b[k].strip()):
                err.append(f"{w}: {k} is required text")
        if b.get("kind") not in ("common", "advanced") or b.get("difficulty") not in ("easy", "medium", "hard"):
            err.append(f"{w}: kind must be common/advanced and difficulty easy/medium/hard")
        if b.get("js_impl") is None:
            err.append(f"{w}: a bot needs a js_impl")
        _impl(b.get("js_impl"), w, fams, err)
    if len(ids) != len(known):
        err.append("strategy and bot ids must be unique")
    if not 6 <= len(bots) <= 10:
        err.append("the simulator should offer about 8 bots (6 to 10)")
    h = data.get("headline", {})
    if not isinstance(h.get("items"), list) or not h["items"]:
        err.append("headline.items is required")
    for it in h.get("items", []):
        if not (isinstance(it.get("title"), str) and "value" in it):
            err.append("each headline item needs a title and a value (null while pending)")
    return err

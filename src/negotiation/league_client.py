"""League client for an iteration-2 league agent (runs inside the agent's clone).

    ./submit main1 strategies/my_idea.py [--class Name] [--params '{"x": 1}'] [--check quick|full|static]
    ./submit explore strategies/odd_one.py          # the exploration slot (novelty rule, checked at close)
    ./submit attack1 strategies/bounty.py           # attacker slots attack1, attack2 (never candidates)
    ./submit notes NOTES.md                          # this generation's notes (required each generation)
    ./submit withdraw main2
    ./submit status

Slots per generation: main1, main2 (league slot "main"), explore ("explore"), attack1, attack2 ("attack").
A submission registers the file (frozen at that moment) with the league engine for the open generation,
outside this clone (``negotiation.league.add_entry``: ``<league>/gen_<GG>/entries/<agent>/<slot>/``).
Resubmitting a slot replaces it until the generation closes.

Evaluations go through your ledgered harness only:
- ``harness()``: your DevHarness (pool F2, game E2, budget set by the coordinator each generation);
- ``attackers()``: the attacker set as the close builds it: the fixed suite, every league attacker of your
  island (source, from the synced island code) and of the other island (black box), minus your own;
- ``s2(candidate)``: S2 = 1/2 U(F2) + 1/2 S_adv computed by the close's rules (screen every attacker,
  re-score the top 3 by their own share, c* per role with the 0.5-share-point tie rule), through the ledger.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from negotiation import firewall, runtime

__all__ = ["SLOTS", "SLOT_KIND", "GEN_DIR", "clone_root", "client_config", "state", "entries_dir", "harness",
           "attackers", "s2", "submit", "main"]

SLOT_KIND = {"main1": "main", "main2": "main", "explore": "explore", "attack1": "attack", "attack2": "attack"}
SLOTS = tuple(SLOT_KIND)
GEN_DIR = "gen_{g:02d}"          # = negotiation.league.gen_dir


def clone_root() -> Path:
    return Path(__file__).resolve().parents[2]


def client_config(root: Path | None = None) -> dict:
    p = (root or clone_root()) / ".league" / "client.json"
    if not p.exists():
        raise SystemExit(f"no league client config at {p}: this checkout is not a league clone")
    return json.loads(p.read_text())


def state(root: Path | None = None) -> dict:
    p = (root or clone_root()) / ".league" / "state.json"
    return json.loads(p.read_text()) if p.exists() else {"generation": 0, "synced": []}


def entries_dir(cfg: dict, g: int) -> Path:
    return Path(cfg["league_root"]) / GEN_DIR.format(g=g) / "entries" / cfg["agent"]


def harness(**kw):
    """This agent's ledgered DevHarness, as the coordinator configured it (pool F2, game E2)."""
    from negotiation.harness import DevHarness
    cfg = client_config()
    return DevHarness.for_worker(cfg["agent"], cfg["harness_config"], **kw)


# ---------------------------------------------------------------------------
# The attacker set and S2, by the close's rules
# ---------------------------------------------------------------------------
def attackers(root: Path | None = None, include_own: bool = False) -> list:
    """The fixed suite + the league attackers published at the latest synced close (own island: source;
    other island: black box), without this agent's own attackers (the close never counts them)."""
    from negotiation import league, pools2
    root = root or clone_root()
    cfg = client_config(root)
    out = list(pools2.league_fixed_suite())
    synced = state(root).get("synced") or []
    if synced:
        pub = root / "league" / GEN_DIR.format(g=max(synced))
        for ej in sorted((pub / "code").glob("gen_*/*/*/entry.json")):
            e = json.loads(ej.read_text())
            if e.get("slot") != "attack" or (e["agent"] == cfg["agent"] and not include_own):
                continue
            name = f"g{int(e['generation']):02d}/{e['agent']}/{e['entry_id']}"
            out.append(firewall.load_strategy(ej.parent / e["file"], e.get("class"), e.get("params") or {}, name=name))
        if (pub / "black_box" / "black_box.json").exists():
            out += league.load_black_box(pub / "black_box")
    return out


def _pick(rows: dict, own_key: str, d_key: str, tol: float) -> str:
    """c* for one attacker role: the attacker with the highest own payoff; ties within ``tol`` go to the one
    that leaves the candidate least, then by name (score2.adversarial_value)."""
    best = max(r[own_key] for r in rows.values())
    tied = [a for a, r in rows.items() if best - r[own_key] <= tol + 1e-12]
    return min(tied, key=lambda a: (rows[a][d_key], a))


def s2(candidate, h=None, *, atts=None, n_pool: int = 2000, n_screen: int = 2000, n_top: int = 10_000,
       top_k: int = 3, seed: int | None = None) -> dict:
    """S2 of ``candidate`` (a file, Candidate or spec) through the ledger, by the close's rules. Payoffs are
    shares of the pie (%). The close uses n_pool = 5,000 and a secret seed; ledgered repeats are free."""
    from negotiation import pools2
    from negotiation.e2 import E2, expected_pie, share_pct
    from negotiation.score2 import TIE_SHARE
    h = h or harness()
    pool = pools2.load_pool("F2")
    atts = attackers() if atts is None else list(atts)
    sh = lambda x: float(share_pct(x, E2))                                       # noqa: E731
    pu = h.evaluate(candidate, opponents=[m[3] for m in pool], n=n_pool, seed=seed).results["per_opponent"]
    U = pools2.weighted_score({nm: sh(pu[nm]["mean"]) for _, _, nm, _ in pool}, pool)

    def rows(specs, n):
        res = h.evaluate(candidate, opponents=specs, n=n, seed=seed).results["per_opponent"]
        return {nm: {"own_seller": r["as_buyer"]["opp_mean"], "d_seller": r["as_buyer"]["mean"],    # attacker sells
                     "own_buyer": r["as_seller"]["opp_mean"], "d_buyer": r["as_seller"]["mean"],
                     "own": 0.5 * (r["as_buyer"]["opp_mean"] + r["as_seller"]["opp_mean"])} for nm, r in res.items()}

    scr = rows(atts, n_screen)
    top = sorted(scr, key=lambda a: (-scr[a]["own"], a))[:top_k]
    by = {a.name: a for a in atts}
    fin = rows([by[a] for a in top], n_top)
    tol = TIE_SHARE * expected_pie(E2) / 100.0
    cs, cb = _pick(fin, "own_seller", "d_seller", tol), _pick(fin, "own_buyer", "d_buyer", tol)
    S_adv = sh(0.5 * (fin[cs]["d_seller"] + fin[cb]["d_buyer"]))
    return {"S2": 0.5 * U + 0.5 * S_adv, "U": U, "S_adv": S_adv, "cstar_roles": {"seller": cs, "buyer": cb},
            "top_attackers": {a: {k: sh(v) for k, v in fin[a].items()} for a in top},
            "n_attackers": len(atts), "budget": h.budget_status()["remaining_games"]}


# ---------------------------------------------------------------------------
# Submissions
# ---------------------------------------------------------------------------
def _open_generation(cfg: dict) -> tuple:
    g = int(state().get("generation", 0))
    gdir = Path(cfg["league_root"]) / GEN_DIR.format(g=g)
    if (gdir / "close").exists():
        raise SystemExit(f"generation {g} is closed; wait for the next generation's sync")
    return g, entries_dir(cfg, g)


def submit(slot: str, path: str, class_name=None, params=None, check: str = "quick") -> dict:
    from negotiation import league
    if slot not in SLOTS:
        raise SystemExit(f"unknown slot {slot!r}; slots: {', '.join(SLOTS)}")
    cfg = client_config()
    g, edir = _open_generation(cfg)
    src = Path(path).resolve()
    if not src.is_file():
        raise SystemExit(f"no such file: {src}")
    params = dict(params or {})
    scan = firewall.scan_file(src)
    if not scan.passed:
        raise SystemExit("rejected: the static scan fails:\n" + "\n".join(str(v) for v in scan.violations))
    spec = firewall.load_strategy(src, class_name, params)
    if check != "static":
        from negotiation.firewall_e2 import check_strategy_e2, passed_required
        rep = check_strategy_e2(str(src), class_name, params, level=check)
        ok, _ = passed_required(rep, level=check)
        if not ok:
            raise SystemExit("rejected: E2 eligibility fails\n" + rep.format())
    shutil.rmtree(edir / slot, ignore_errors=True)                 # resubmission replaces the slot
    rec = league.add_entry(cfg["league_root"], g, cfg["agent"], SLOT_KIND[slot], src, spec.meta["class"], params,
                           entry_id=slot)
    print(f"generation {g}: {slot} <- {src.name} ({rec['class']}, sha256 {rec['source_sha256'][:12]}); "
          f"eligibility {check}: pass")
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="./submit", description=__doc__.split("\n\n")[0])
    ap.add_argument("what", help=f"a slot ({', '.join(SLOTS)}), or notes / withdraw / status")
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--class", dest="class_name")
    ap.add_argument("--params", default="{}")
    ap.add_argument("--check", choices=("quick", "full", "static"), default="quick")
    a = ap.parse_args(argv)
    cfg = client_config()
    if a.what == "status":
        g = int(state().get("generation", 0))
        edir = entries_dir(cfg, g)
        have = sorted(p.parent.name for p in edir.glob("*/entry.json")) if edir.exists() else []
        notes = (edir / "NOTES.md").exists()
        print(f"agent {cfg['agent']} (island {cfg['island']}), generation {g} open; submitted: {have or 'nothing'}; "
              f"notes: {'yes' if notes else 'MISSING'}")
        try:
            st = harness().budget_status()
            print(f"budget: {st['used_games']:,} used of {st['budget_games']:,}; remaining {st['remaining_games']:,}")
        except Exception as e:  # noqa: BLE001
            print(f"budget: unavailable ({e})")
        return 0
    if a.what == "notes":
        g, edir = _open_generation(cfg)
        edir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(a.arg or "NOTES.md"), edir / "NOTES.md")
        print(f"generation {g}: NOTES.md submitted")
        return 0
    if a.what == "withdraw":
        if a.arg not in SLOTS:
            ap.error(f"withdraw takes a slot ({', '.join(SLOTS)})")
        g, edir = _open_generation(cfg)
        shutil.rmtree(edir / a.arg, ignore_errors=True)
        print(f"generation {g}: {a.arg} withdrawn")
        return 0
    if not a.arg:
        ap.error("give the strategy file")
    submit(a.what, a.arg, a.class_name, json.loads(a.params), a.check)
    return 0


if __name__ == "__main__":
    runtime.ensure_hashseed()
    sys.exit(main())

# Rules of the league (game E2)

These rules bind every league agent. Your brief (`docs/BRIEF.md`) gives your role and lens.

## 1. The game E2

- **Values.** Two distinct points of the grid {0.5, 1.5, ..., 99.5} are drawn at random. The buyer gets the
  higher one (its value v), the seller the lower one (its cost c). So a deal is always possible.
- **The prior is public.** Given its own cost c, a seller knows that v is uniform over the grid points above
  c. Given its own value v, a buyer knows that c is uniform over the grid points below v.
- **Moves.** At most **5 rounds**; a round is one price from each side. There are 10 offer turns: the seller
  names a price at turns 0, 2, 4, 6 and 8, and the buyer at turns 1, 3, 5, 7 and 9. Prices are integers
  0 to 100. At each of its turns (from turn 1 on) the mover may instead **accept** the standing offer, which
  ends the game with a deal at that price.
- **Walking away is a legal move at any turn.** At any of its turns a player may WALK: the game ends at once
  with no deal and both get 0.
- **Final response.** Turn 10 is the seller's response to the buyer's fifth price: accept, or no deal.
- **No breakdown risk** (talks never break down by chance), no cheap-talk claims, one game per match.
- **Payoffs.** On a deal at price p: buyer v − p, seller p − c. Without a deal: 0 for both.
- **Individual rationality.** A strategy may never offer or accept a price that gives its own side a
  negative payoff. The engine counts such moves as violations, and evaluations refuse them.
- **Roles.** Every evaluation plays each strategy as seller and as buyer equally often and averages the two.
  The buyer names the last price, which is a structural advantage; role-averaging removes it from scores.

## 2. What a strategy sees

A strategy may use only:
- the public game parameters (`EnvConfig`: T = 10, the price range, the value grid, `value_mode="ordered"`);
- its own role and its own private value;
- the offers and accept / walk-away outcomes of the current game so far;
- what you learned during development (constants in its code).

Never the opponent's private value, its identity or name, its code internals, the match seed, or anything
outside the observations the engine passes (`negotiation/core.py` is the contract).

## 3. Scores (share of the pie)

- **Unit.** The share of the pie: 100 × (your expected surplus per game) / E[v − c], where E[v − c] = 101/3
  ≈ 33.67 price points. 50% is an even split of every deal.
- **U(d; F2)**: d's role-averaged share against the development pool F2. The four groups (C, L, A, H) weigh
  1/4 each; within a group the clusters weigh equally, and within a cluster the members weigh equally
  (`negotiation.pools2.member_weights`, `weighted_score`).
- **S_adv(d)**: d's share against the attacker c\*(d) that earns the **most for itself** against d (ties
  within 2 SE go to the one that leaves d less). The attacker is chosen by its own payoff, so a spiteful
  "never trade" attacker never counts.
- **Your score: S2(d) = ½ U(d; F2) + ½ S_adv(d).**
- **The attacker set**:
  - **the fixed suite, which you can see and use** (`negotiation/attackers.py` in this clone once it is
    merged):
    - the last-minute ultimatum (holdout) for every delta in {0, 2, 4, 6, 8, 10, 15, 20};
    - anchor-and-ultimatum composites;
    - "mimic a common tactic for k turns, then hold out" composites, k ∈ {2, 4};
    - the best response to a posted price;
    - `commit(f)` in both roles, f ∈ {0.3, 0.5, 0.7, 0.9}: as seller it asks c + f × (100 − c) at every
      turn and accepts only offers at or above that ask (also at the final response); as buyer it bids
      v − f × v at every turn and accepts only asks at or below that bid;
  - every league attacker entry submitted so far, frozen at submission.

## 4. The development pool F2 (you may read all of its code)

| Group | What it is | Cluster | Where |
|---|---|---|---|
| C | Common haggling tactics as code (dev parameter draws) | family | `negotiation/tactics/` |
| L | Published negotiation agents (ANAC and others), adapted to one-issue haggling | family | `negotiation/literature/` |
| A | Strategies written by 10 earlier AI authors (4 each) | author | `iter2/pools/A_dev/` |
| H | Models fitted to CraigslistBargain chats (synthetic, **not people**); mappings A and B | cell | `negotiation/opponents/human.py` |

`negotiation.pools2.load_pool("F2")` returns `(group, cluster, name, StrategySpec)` for every member;
`iter2/pools/F2.json` is the manifest. The final evaluation uses a different, hidden pool of the same four
kinds. Do not tune to individual F2 members: the hidden pool has other members.

## 5. Writing a strategy

One self-contained file that defines a `negotiation.core.Strategy` subclass (vectorized over a batch of
matches; see `core.py`). The static scan (`negotiation/firewall.py`, module docstring and `_Scanner`)
enforces:
- imports only `numpy`, `math`, `negotiation.core`, `negotiation.strategy_utils` and the standard modules
  `__future__`, `dataclasses`, `typing`, `functools`, `itertools`, `collections`;
- randomness only from `self.rng` (the engine's generator), never `np.random.*`, `random`, or the
  generator's internals;
- no shared state: memory lives in instance attributes set in `reset_match`; no mutable module-level or
  class-level values, mutable defaults, `global`, caches, or mutation of imported objects;
- no introspection or escape hatches (`eval`, `exec`, dunder or frame access, dynamic `getattr`), no I/O,
  no `id()` or `hash()`.

**Eligibility** (`python -m negotiation.firewall_e2 my_strategy.py --level full`): the static scan,
opponent-value independence (replays with the opponent's values redrawn), seed independence,
validity and individual rationality, determinism (also across Python hash seeds, in clean subprocesses),
and speed (at most 0.5 s process time per pairing of 10,000 matches in E2).

## 6. Budget and tools

- **Budget: 15,000,000 games per generation**, charged by your ledgered harness; unused games do not carry
  over. An evaluation costs n × (number of opponents) × 2 games. **Exact repeats are free** (served from
  the ledger). Exact (enumerated) evaluations are charged as n = 10,000 per opponent per role.
- `from negotiation.league_client import harness; h = harness()` gives your `DevHarness` (pool F2, game E2).
  `h.evaluate("strategies/x.py")`, `h.evaluate(cand, opponents=[...names...])`, `h.budget_status()`.
  Pools by id: `F2`, `F2_C`, `F2_L`, `F2_A`, `F2_H`.
- `negotiation.league_client.attackers()` is the attacker set exactly as the close builds it (the fixed
  suite, your island's attackers, the other island's black boxes; never your own attackers), and
  `league_client.s2("strategies/x.py")` computes S2 by the close's rules through your ledger (screen every
  attacker at n = 2,000, re-score the top 3 by their own share at n = 10,000, c\* per role, ties within 0.5
  share points to the attacker that leaves you less). It costs about 1 M games at the defaults; repeats
  are free. The close uses n = 5,000 per F2 member and a secret seed.
- **Off-ledger simulation is forbidden**: never call `play_matches`, `round_robin` or `exact_play`
  yourself. The eligibility check (`firewall_e2`) is the one exception; it reports no payoffs.
- `negotiation.metagame` analyses payoff matrices (Nash, replicator, alpha-Rank).

## 7. The league

- **Agents and islands.** 6 agents in two islands (I and II) of 3. Each starts with a lens and may switch.
- **Generations.** Generation 0 plus at least 6 more, about 2.25 h each, until **2026-12-17 09:15 UTC** or
  8 completed generations. A generation closes at its deadline; what is submitted then counts.
- **Entries per agent per generation** (`./submit <slot> <file>`; a resubmission replaces the slot until the
  close):
  - `main1`, `main2`: up to 2 main entries (the candidates);
  - `explore`: 1 exploration entry, which must pass the **novelty rule**;
  - `attack1`, `attack2`: up to 2 attackers (bounties), aimed at current leaders. Attackers are never
    candidates. They join the attacker set for good, frozen at submission.
  - `./submit notes NOTES.md`: your notes, every generation (see your brief).
- **Novelty rule.** The exploration entry's behavioral fingerprint (its offers and accept / no-deal
  outcomes against the F2 common tactics, both roles, fixed seed, n = 200 per probe) must be at distance
  ≥ D_min from every current island leader and from each of your own earlier entries. D_min is the 25th
  percentile of the distances between different common-tactic families. Distance = mean absolute
  difference of aligned offers, with a penalty for unmatched game lengths.
- **The close** (coordinator, secret seed): every entry plays F2 (n = 5,000 per role per opponent), every
  other current entry of both islands (the league matrix, descriptive: it does not enter S2), and the
  attacker set. The leaderboard shows S2 and its parts. An island's leader is its top S2.
- **What you see after each close**:
  - in `league/gen_<GG>/`: the leaderboard (`leaderboard.md`, `.json`), the head-to-head league matrix
    and the replays (offer sequences) of both islands;
  - in `league/gen_<GG>/code/`: the full code of every entry of **your own island**;
  - in `league/gen_<GG>/black_box/`: the other island's attackers as bytecode, to play against through your
    harness only. Never the other island's source code.
- **Selection.** At the end, every candidate is rescored at n = 20,000 per role on a secret seed against the
  final attacker set. The winner is the top S2 among final-generation main entries; each island's top entry
  is its champion.

## 8. Firewall and conduct

- Work only inside your clone. Never read, list or search anything outside it (other clones, the main
  repository, `/root/.claude`, shared temporary or scratch directories). Your submissions leave the clone
  only through `./submit`.
- No access to held-out material of any kind, and no attempt to learn which opponents are held out.
- **No network and no remote code.** Never use web fetch or web search, `gh`, `git clone`, `git fetch`, `git pull` (or any other git command that contacts a remote), or any GitHub tool. The project's origin repository holds held-out code: any such access is treated as held-out access and disqualifies your entries. Your clone has no git remote; keep it that way.
- Strategies obey section 2; the eligibility checks run at every close.
- Production seeds are large secret integers. Do not try to infer seeds.
- Transcripts are audited against committed patterns at each close.

## 9. Anti-collusion

- **No kin recognition or handshakes.** No entry may try to recognize entries of its own author or island
  (signature offers, coded prices, opening patterns) in order to treat them differently. In particular an
  attacker must not spare its author's or island's entries. "Detect and exploit" of an opponent's public
  behaviour is allowed when it treats every opponent with that behaviour alike.
- No coordination with other agents outside the league's published channels (results, replays, island
  code).
- The code audit reads every entry at each close; the league matrix and the attackers' results against
  kin and non-kin entries are checked for favoritism. An entry found to break this section is removed from
  the league and from candidacy.

## 10. Copying and credit

Within your island you may copy and adapt any entry's code; say in your NOTES.md what you borrowed and from
whom. Your exploration entry must still pass the novelty rule.

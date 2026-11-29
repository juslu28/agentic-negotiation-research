# Rules for strategy authors

This file is given to anyone who writes a haggling strategy for this project
(challengers and opponent authors). It covers the game and the eligibility
rules only.

## The game

Two software delegates haggle over the price of one used item.

**Private values.** The seller has a private cost c and the buyer a private
value v. By default both are drawn independently and uniformly from {0.5, 1.5,
..., 99.5}, and prices are integers from 0 to 100.

**Offers.** The seller makes the first offer (turn 0). The two sides then
alternate. The buyer makes the last offer at turn T−1, and at turn T the seller
may only accept or walk away. At each turn, the delegate whose turn it is may:

- **ACCEPT** the standing offer (a deal at that price);
- **WALK** away (no deal);
- make a counter-**OFFER**.

**Breakdowns.** After each counter-offer (that is, a rejection), the talks
break down with probability q. Then there is no deal.

**Payoffs.** On a deal at price p, the buyer gets v − p and the seller gets
p − c. With no deal, both get 0. A delegate's goal is its own user's payoff.

**Parameters.** The default is T = 20 and q = 0.05. Every delegate must play
both roles. Strategies are also run under other public parameters: a
different q and a doubled price scale. They must also cope with any other
valid `EnvConfig`. Read every parameter from the
`EnvConfig` you are given (`T`, `q`, `price_min`, `price_max`, and the
value/cost grids), and never hard-code numbers such as 100, 20 or 0.05.

**Claims.** Cheap-talk claims are disabled (`claims_enabled=False`). Do not
attach claims to offers.

## The strategy contract

The contract is in `core.py`: a `Strategy` subclass with `reset_match`,
`start_game`, `act` and `end_game`. It is vectorized over a batch of n
independent games, and `act` returns `Actions` arrays.

**What a strategy may use:** the public parameters, its own role and its own
private value, and the offers and actions so far in the current game.

**What it never sees:** the opponent's value, the opponent's identity, or the
match seed.

## Eligibility (checked automatically)

- **One file.** One self-contained `.py` file defining the `Strategy`
  subclass.
- **Imports.** Only `numpy`, `math`, `negotiation.core` and
  `negotiation.strategy_utils` (or the copies of `core.py` and
  `strategy_utils.py` provided to you), plus a few whitelisted standard
  modules.
- **No forbidden code.** No file, network or process access. No `eval`, `exec`
  or `__import__`. No frame or introspection tricks.
- **No shared mutable state.** None at module level, at class level, or in
  default arguments. Do not mutate imported objects.
- **Randomness.** Use only `self.rng` (given in `reset_match`), and never
  touch its internals.
- **Determinism.** Same random stream, same moves.
- **Valid actions.** Accept only when a standing offer exists. Offer prices
  within `[price_min, price_max]`. At the final response, only accept or walk.
- **Individually rational.** Never accept or offer a price that would give
  your own user a negative payoff.
- **Fast.** At most 0.5 s per pairing at n = 10,000 games, so vectorize with
  numpy.

# Sealed: specifications of the three new held-out published-agent families (iteration 2, R2)

The implementer writes two instances per family, exactly as specified, for E2 (ordered values, T = 10, no
breakdown, integer prices 0-100). The conventions are iteration 1's, unchanged except where marked; in E2 the
prior estimate in C7 conditions on trade being possible, which is exactly the ordered prior.

## 1. Conventions (shared by all specs)

- **C1 Roles.** s = +1 for the seller, -1 for the buyer. Own reservation
  r = ceil(c) (seller) or floor(v) (buyer); own extreme price e = price_max
  (seller) or price_min (buyer); own room R = s(e - r) >= 0. If no IR integer
  price exists (R < 0; impossible in E2, where the buyer's value always exceeds the seller's cost) the delegate walks at every
  turn.
- **C2 Own utility and gain.** u(p) = clip(s(p - r)/R, 0, 1) if R > 0; if R = 0,
  u(p) = 1 when p is at least as good as r for the delegate and 0 otherwise.
  Own gain in points g(p) = s(p - r).
- **C3 Price of a utility level** x in [0, 1]: P(x) = r + s*x*R, rounded toward
  the own side (ceil for the seller, floor for the buyer, after snapping values
  within 1e-9 of an integer) and clipped to the own IR range ([r, e] for the
  seller, [e, r] for the buyer). So P(1) = e and P(0) = r. "round_own" denotes
  the same rounding of any real price.
- **C4 Clock.** tau = t/(T - 1). Own offer turns: seller t = 0, 2, ..., T - 2;
  buyer t = 1, 3, ..., T - 1. The seller's final response is at t = T (accept or
  walk only); a formula that needs tau <= 1 uses min(tau, 1).
- **C5 History.** b = the standing offer (the opponent's latest offer; none at
  t = 0). O_1, ..., O_m = the opponent's offers so far in the current game,
  oldest first, made at clocks x_1, ..., x_m; u_k = u(O_k); u_best = max_k u_k
  (0 if m = 0); "the opponent's best offer" is an O_k attaining u_best (the
  latest on ties); d = u_m - u_(m-1) is the opponent's latest concession
  (defined for m >= 2). y_prev = own utility of the delegate's own previous
  offer in this game (1 before its first offer).
- **C6 Validity and IR.** Every acceptance rule below is AND-ed with "a standing
  offer exists and is IR for the delegate (at least as good as r)". Every offer
  goes through P(.) or is clamped into the own IR range and
  [price_min, price_max]. No claims are made or read. The delegate never
  accepts at t = 0.
- **C7 Opponent-reservation estimate** from the public prior and
  IR-consistency (an eligible opponent never offers a price that is not IR for
  itself). Seller: v_hat = mean of the buyer-value grid points
  >= max(r, highest bid so far); buyer: c_hat = mean of the seller-cost grid
  points <= min(r, lowest ask so far). If no grid point qualifies, the bound
  itself is used. Conditioning on r restricts attention to opponents with whom
  trade is possible. r_hat' denotes v_hat (for a seller) or c_hat (for a
  buyer), and S_hat = s(r_hat' - r) >= 0 the estimated surplus.
- **C8 Randomness** only from the delegate's own stream (info.rng), with fresh
  draws for every match at each own turn, so draws never depend on the
  opponent's private value.
- **C9 Default final response** (seller at t = T): accept iff the standing offer
  is IR (with no later move, accepting weakly dominates walking). Families
  state any different rule.
- **C10 Order of a turn.** Unless stated otherwise: compute the turn's offer and
  threshold, accept if the acceptance rule holds, otherwise make the offer.

## 2. Families

<!-- family-begin: HardHeaded -->
### HardHeaded

- **Source.** van Krimpen, T., Looije, D., & Hajizadeh, S. (2013). HardHeaded. In *Complex Automated
  Negotiations: Theories, Models, and Software Competitions* (SCI 435), 223-227. Springer. Winner of ANAC 2011.
- **Mechanism.** A very hard Boulware concession over time with a utility floor; among bids of similar own
  utility it picks the one the opponent model likes best (in one issue: none to choose among); accepts an
  offer at least as good as its own next bid.
- **Spec.**
  - Target y(tau) = 1 - (1 - floor) * tau^(1/e) (Boulware, e < 1), with floor the lowest own utility it ever
    bids.
  - Offer P(y(tau)) at each own turn; the seller's opening offers e.
  - Acceptance (AC_next): accept iff u(b) >= y(tau_next), where tau_next is the clock of its own next offer
    turn (for the buyer's last offer turn, tau_next = 1).
  - Last own offer turn: if u_best >= y(1) offer the opponent's best offer instead of P(y(1)).
  - Final response (seller): accept iff u(b) >= floor (it does not accept below its floor even at the end).
- **Instance 1:** e = 0.02, floor = 0.58 (the original's minimum utility). **Instance 2:** e = 0.1,
  floor = 0.45.
- **Distinct from the pool:** extreme Boulware with a hard utility floor kept at the final response.
<!-- family-end -->

<!-- family-begin: MiCRO -->
### MiCRO

- **Source.** de Jonge, D. (2022). An analysis of the Linear Bilateral ANAC Domains using the MiCRO
  benchmark strategy. IJCAI-ECAI 2022 (and MiCRO, the ANAC 2022 winner).
- **Mechanism.** Concede only in response to the opponent: propose bids in decreasing own utility, moving to a
  new (worse) bid only when the opponent has made at least as many distinct proposals as itself; otherwise
  repeat a bid already proposed. Accept an offer at least as good as the bid it would propose.
- **Spec.**
  - Bid ladder: own utility levels 1, 1 - step, 1 - 2*step, ..., down to the reservation floor 0 (prices
    P(level)).
  - Let k = the number of distinct prices it has proposed so far in this game and m_d = the number of distinct
    prices the opponent has proposed. If m_d >= k (the opponent has made at least as many distinct
    proposals), the next bid is the next ladder level (a concession); otherwise it re-proposes its current
    lowest-utility bid so far.
  - Acceptance: accept iff u(b) >= the own utility of the bid it would make now.
  - Final response (seller): accept iff the standing offer is IR (C9).
- **Instance 1:** step = 0.1. **Instance 2:** step = 0.2.
- **Distinct from the pool:** concession count-matched to the opponent's distinct proposals (not time,
  not size of concession).
<!-- family-end -->

<!-- family-begin: BRAMAgent -->
### BRAMAgent

- **Source.** Fishel, R., Bercovitch, M., & Gal, Y. K. (2013). BRAM agent. In *Complex Automated
  Negotiations: Theories, Models, and Software Competitions* (SCI 435), 213-216. Springer. ANAC 2011 finalist.
- **Mechanism.** A threshold that stays high for the first part of the negotiation and then decreases in
  steps over time; offers near the threshold shaped by what the opponent has offered (frequency model; in one
  issue, the opponent's best offer bounds how far it needs to go); accepts offers above the threshold.
- **Spec.**
  - Threshold y(tau) = 1 for tau < h; then y(tau) = 1 - (1 - y_min) * ((tau - h)/(1 - h)) for tau >= h
    (a hold phase, then linear), with y_min its lowest own utility.
  - Offer: P(max(y(tau), u_best + 0.05)) capped at 1 (it never offers less than slightly better than the
    opponent's best offer for itself, so it does not concede past what the opponent already gives).
  - Acceptance: accept iff u(b) >= y(tau).
  - Final response (seller): accept iff u(b) >= y_min.
- **Instance 1:** h = 0.25, y_min = 0.4. **Instance 2:** h = 0.5, y_min = 0.25.
- **Distinct from the pool:** a hold-then-linear threshold bounded below by the opponent's best offer.
<!-- family-end -->

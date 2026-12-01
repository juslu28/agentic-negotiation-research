# Literature library: FULL (sealed)

**SEALED FILE. Never commit it and never copy held-out family names, specs or
the salt into the repository** (protocol review findings C1 and round 2). It
holds every family of the literature library (protocol section 4.3): both
halves, with sources, mechanisms, single-issue specs, both instances, the
near-duplicate analysis, the secret split salt and the split. The repository
holds only `research/literature_library.md`: the development half, the split
rule, the counts, and the SHA-256 of the salt and of this file.

Written 2026-11-29 by the literature-library builder, before discovery and
before any family was implemented. The family list and every spec below were
fixed before the salt was generated and the split computed (section 4 was
appended afterwards by script). Copies: `.sealed/literature_library_full.md`
and `.sealed/backup/literature_library_full.md`.

## 0. Scope, distinctness and count

- **Target.** Published negotiation-tactic families adapted to single-issue
  price haggling in E0 (`EnvConfig(T=20, q=0.05, K=1, claims_enabled=False)`,
  seller opens, both roles). Every spec must also run in every eligibility
  configuration (q = 0, q = 0.10, T = 10, short T, K > 1, claims on: claims are
  ignored).
- **Excluded as already in the development pool** (protocol sections 4.1 and
  4.3): the Faratin time-dependent tactics (Boulware, Linear, Conceder),
  hardliner, split-the-difference, tit-for-tat (absolute and relative), naive
  acceptor, the four theory delegates (last-offer take-it-or-leave-it, optimal
  posted price, Chatterjee-Samuelson-shaded Boulware, Abreu-Gul obstinacy
  detector) and the human-calibrated model.
- **Distinctness criterion.** With a single issue and claims off, two
  candidates belong to one family if they use the same information (time and
  own value only; the opponent's last move; the current pair of offers;
  statistics, forecasts or beliefs about the opponent; the opening offers)
  through the same decision rule and differ only in constants or in the shape
  of a curve. Such candidates are folded into one family (often as its second
  instance) or dropped (section 3).
- **Count.** 17 distinct families are defensible. This is fewer than 20, so,
  as protocol section 4.3 requires, it is stated before discovery, and the two
  instances of each family are nested in their family in every analysis.
- **Verification.** Every source was checked by web search on 2026-11-29
  (publisher, DBLP, PubMed, RePEc, conference or repository records).
  "[abstract-level]" marks a mechanism checked only against an abstract or a
  secondary description; the single-issue spec is then our adaptation of that
  description, and constants marked "(ours)" are our choices. "[read]" marks
  a description read in full.

## 1. Conventions (shared by all specs)

- **C1 Roles.** s = +1 for the seller, -1 for the buyer. Own reservation
  r = ceil(c) (seller) or floor(v) (buyer); own extreme price e = price_max
  (seller) or price_min (buyer); own room R = s(e - r) >= 0. If no IR integer
  price exists (R < 0; impossible on the E0 grids) the delegate walks at every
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

<!-- family-begin: AgentK -->
### AgentK

- **Source.** Kawaguchi, S., Fujita, K., & Ito, T. (2012). AgentK: Compromising
  strategy based on estimated maximum utility for automated negotiating agents.
  In *New Trends in Agent-Based Complex Automated Negotiations* (SCI 383),
  137-144. Springer. doi:10.1007/978-3-642-24696-8_8 [abstract-level; DBLP and
  Springer records]. Winner of ANAC 2010 (Baarslag et al. 2015;
  lit_scoping.md section 1.4).
- **Mechanism.** AgentK estimates the best utility it can expect from the
  opponent (an "estimated maximum") from the mean and spread of the opponent's
  past offers, and lowers its target toward that estimate as the deadline
  approaches, conceding little to uncooperative opponents whose offers barely
  move. It bids at its target and accepts with a probability that grows with
  time and with how close the offer is to its target and estimate.
- **Spec** (constants (ours), modelled on the original's logic).
  - mu, sigma = mean and population SD of u_1..u_m. Spread
    d = min(1, sqrt(12)*sigma) (the width of a uniform distribution with SD
    sigma); estimate emax = min(1, mu + (1 - mu)*d).
  - Exponent alpha = 1 + kappa + 10*mu - 2*kappa*mu (kappa: "tremor").
  - Target: target = 1 - min(d + 0.1, 2*tau^alpha*(1 - emax)). Pull toward the
    estimate: if target > emax, let delta = target - emax and
    M = 400 - 300*tau^3; if delta < 1/sqrt(M) then target = emax, else
    target = target - 1/(delta*M). If target <= emax then target = emax.
  - Bid target: the same computation with alpha replaced by
    beta = alpha + kappa*(U1 - 1/2), U1 ~ Uniform[0, 1) drawn each own turn.
  - Offer: the seller's opening (no data) offers e. Otherwise, if
    u_best >= bid target, re-offer the opponent's best offer; else offer
    P(bid target).
  - Acceptance: p = tau^alpha/5 + (u(b) - emax) + (u(b) - target); p := 0 if
    p < 0.1; accept iff U2 < p, U2 ~ Uniform[0, 1) drawn each own turn.
  - Final response: the same probabilistic rule with tau = 1.
- **Instance 1:** kappa = 2. **Instance 2:** kappa = 1 (lower exponent and less
  bid noise: concedes sooner).
- **Distinct from the pool:** target from statistics of the opponent's offers;
  stochastic acceptance.
<!-- family-end -->

<!-- family-begin: Gahboninho -->
### Gahboninho

- **Source.** Ben Adar, M., Sofy, N., & Elmalech, A. (2013). Gahboninho:
  Strategy for balancing pressure and compromise in automated negotiation. In
  *Complex Automated Negotiations: Theories, Models, and Software Competitions*
  (SCI 435), 205-208. Springer. doi:10.1007/978-3-642-30737-9_13
  [abstract-level]. Behaviour as summarized by Baarslag et al. (2013) (see
  lit_scoping.md section 1.4). Runner-up of ANAC 2011 and winner of its
  qualifying round.
- **Mechanism.** Gahboninho opens with maximal pressure and tests whether the
  opponent concedes while it holds firm. It keeps up the pressure on opponents
  that concede anyway (exploiting them) and adapts its stubbornness against
  hard-headed ones, conceding toward the best offer they have made.
- **Spec** (constants (ours)).
  - Probe phase (tau < tau_p): offer e; accept iff u(b) >= 0.95.
  - After the probe, at each own turn: opponent concession rate
    rho = (u_m - u_1)/(m - 1) if m >= 2, else 0.
    - Pressure mode (rho >= rho0): target = max(u_best, 1 - lam*tau).
    - Compromise mode (rho < rho0): z = (tau - tau_p)/(1 - tau_p);
      target = u_best + (1 - u_best)*(1 - z)^2.
  - Offer P(target); accept iff u(b) >= target.
  - Final response: accept iff u(b) >= the target at tau = 1 in the current
    mode.
- **Instance 1:** tau_p = 0.2, rho0 = 0.02, lam = 0.15. **Instance 2:**
  tau_p = 0.3, rho0 = 0.05, lam = 0.25.
- **Distinct from the pool:** holds firm to test, then exploits concessive
  opponents and concedes only to hard-headed ones (the reverse of tit-for-tat's
  reciprocity).
<!-- family-end -->

<!-- family-begin: IAMhaggler2011 -->
### IAMhaggler2011

- **Source.** Williams, C. R., Robu, V., Gerding, E. H., & Jennings, N. R.
  (2011). Using Gaussian processes to optimise concession in complex
  negotiations against unknown opponents. *IJCAI-11*, 432-437.
  doi:10.5591/978-1-57735-516-8/IJCAI11-080 [abstract-level; accepted
  manuscript at eprints.soton.ac.uk/271965]. The basis of IAMhaggler2011
  (third in ANAC 2011). Instance 2 follows Cross, J. G. (1965). A theory of the
  bargaining process. *American Economic Review* 55, 67-94 (a constant
  expected concession rate) [bibliographic record].
- **Mechanism.** A Gaussian process fitted to the opponent's past offers (their
  utility to the agent over time) predicts the distribution of the opponent's
  future offers. The agent chooses the future time and utility level that
  maximize its expected discounted utility under that prediction and concedes
  smoothly toward that point, re-planning as new offers arrive.
- **Spec.**
  - Data (x_k, u_k), k = 1..m. Forecast at a clock x: mean(x) = the
    least-squares line through the data (the constant u_1 if m = 1) plus a GP
    correction fitted to the residuals, with kernel
    k(x, y) = sf^2*exp(-(x - y)^2/(2*ell^2)) and noise variance sn^2;
    sd(x) = sqrt(sf^2 - kx^T (K + sn^2 I)^(-1) kx + sn^2).
  - Plan at own turn t (m >= 2): over the opponent's remaining offer turns t_j
    (t < t_j <= T - 1, the opponent's parity) and nu in {0, 0.01, ..., 1}:
    EU(nu, j) = nu * [1 - Phi((nu - mean(x_j))/sd(x_j))] * (1 - q)^(t_j - t),
    with x_j = t_j/(T - 1) and Phi the standard normal CDF.
    (nu_star, t_star) = argmax EU (ties: the earliest t_j, then the highest nu).
  - Target: n_rem = the number of own offer turns s_t with t <= s_t < t_star;
    target = min(y_prev, y_prev + (nu_star - y_prev)/n_rem). If m < 2 or no
    opponent offer turn remains, target = y_prev.
  - Offer P(target); accept iff u(b) >= target. Final response: C9.
- **Instance 1:** ell = 0.25, sf = 0.15, sn = 0.05. **Instance 2** (Cross-style
  constant concession rate): sf = 0, sn = 0.10 (a pure linear-trend forecast).
- **Distinct from the pool:** concedes according to a forecast of the
  opponent's future offers.
<!-- family-end -->

<!-- family-begin: CUHKAgent -->
### CUHKAgent

- **Source.** Hao, J., & Leung, H.-F. (2012). ABiNeS: An adaptive bilateral
  negotiating strategy over multiple items. *IAT 2012*, vol. 2, 95-102 (DBLP
  record) [abstract-level]; the CUHKAgent chapter, Hao & Leung (2014), SCI 535
  (see lit_scoping.md). Winner of ANAC 2012.
- **Mechanism.** The agent exploits its opponent by keeping a high acceptance
  threshold until a "non-exploitation point" in time, after which it stops
  exploiting and concedes toward an agreement; the non-exploitation point is
  adapted to how much the opponent concedes. (Its reinforcement-learning choice
  among bids of equal own utility has no role with a single issue.)
- **Spec** (constants (ours)).
  - Opponent concession degree rho = (u_best - u_1)/(1 - u_1) if m >= 2 and
    u_1 < 1, else 0 (clipped to [0, 1]).
  - Non-exploitation point lam = lam0 + (lam1 - lam0)*rho (a more concessive
    opponent is exploited for longer).
  - Threshold: l = 1 - (1 - h)*(tau/lam)^3 for tau <= lam; for tau > lam,
    l = h - (h - u_best)*(tau - lam)/(1 - lam) if u_best < h, else l = h.
  - Offer P(max(l, u_best)); accept iff u(b) >= l. Final response: accept iff
    u(b) >= l at tau = 1.
- **Instance 1:** lam0 = 0.6, lam1 = 0.9, h = 0.7. **Instance 2:** lam0 = 0.4,
  lam1 = 0.8, h = 0.6.
- **Distinct from the pool:** an adaptive switch time from exploitation to
  concession.
<!-- family-end -->

<!-- family-begin: Atlas3 -->
### Atlas3

- **Source.** Mori, A., & Ito, T. (2017). Atlas3: A negotiating agent based on
  expecting lower limit of concession function. In *Modern Approaches to
  Agent-based Complex Automated Negotiation* (SCI 674), 169-173. Springer.
  doi:10.1007/978-3-319-51563-2_11 [abstract-level]. Winner of ANAC 2015.
- **Mechanism.** Atlas3 concedes along a concession function whose lower limit
  is an estimated expected utility, derived in the authors' earlier bilateral
  work from an evolutionarily stable mix of insisting and conceding. It also
  re-proposes bids taken from the opponent's own bidding history, which raises
  the agreement rate.
- **Spec** (the game and the final-phase rule are our single-issue reading of
  the abstract; constants (ours)).
  - Lower limit: a symmetric insist/concede game with payoffs to the delegate:
    both concede (y_prev + u_best)/2; the delegate insists and the opponent
    concedes y_prev; the delegate concedes and the opponent insists u_best;
    both insist 0. Its mixed evolutionarily stable strategy gives the delegate
    L = 2*y_prev*u_best/(y_prev + u_best) (L = 0 if both are 0).
  - Target(tau) = L + (1 - L)*(1 - tau^gamma).
  - Offer: if tau >= tau_f and u_best >= L, re-offer the opponent's best offer;
    else offer P(target). Accept iff u(b) >= target, or tau >= tau_f and
    u(b) >= L. Final response: accept iff u(b) >= L.
- **Instance 1:** gamma = 3, tau_f = 0.9. **Instance 2:** gamma = 1.5,
  tau_f = 0.8.
- **Distinct from the pool:** a lower limit from an expected-utility (ESS)
  calculation, and replay of the opponent's best bid.
<!-- family-end -->

<!-- family-begin: Caduceus -->
### Caduceus

- **Source.** Gunes, T. D., Arditi, E., & Aydogan, R. (2017). Collective voice
  of experts in multilateral negotiation. *PRIMA 2017* (LNCS 10621), 450-458.
  doi:10.1007/978-3-319-69131-2_27 (accepted manuscript at
  eprints.soton.ac.uk/416578) [abstract-level]. Winner of ANAC 2016. The voting
  rules follow the description of CaduceusDC16 in Aydogan, R., Fujita, K.,
  Baarslag, T., Jonker, C. M., & Ito, T. (2021). ANAC 2017: Repeated
  multilateral negotiation league. In *Advances in Automated Negotiations*
  (SCI 905), 101-115. doi:10.1007/978-981-15-5869-6_7 [read].
- **Mechanism.** A portfolio agent: at every turn it asks a set of expert
  strategies what to do and accepts when (weighted) half or more of them would
  accept. Otherwise it combines the bids the experts propose by voting,
  weighted by their expertise.
- **Spec.**
  - Experts (public development-pool tactics, re-implemented inside the
    delegate; no library family is used as an expert):
    E1 Boulware psi = 0.2, E2 Linear psi = 1, E3 Conceder psi = 5 (Faratin
    time-dependent: offer round_own(e + (r - e)*tau^(1/psi)); accept iff b is
    at least as good as that offer; final response: IR);
    E4 Hardliner (demand r + 25s, clipped to the price range; accepts iff b is
    at least as good as the demand, also at the final response);
    E5 absolute tit-for-tat (first offer e; then the delegate's actual previous
    offer minus s times the opponent's last concession in points (5 points
    before the opponent has made two offers), clipped to the own IR range and
    rounded toward the own side; accept iff b is at least as good as that
    offer; final response: IR).
  - Accept iff the total weight of accepting experts is at least half the
    total weight (also at the final response).
  - Otherwise offer the weighted median of the five offers: order them from
    best to worst for the delegate and take the first at which the cumulative
    weight reaches half the total.
- **Instance 1:** weights Boulware 0.30, Hardliner 0.25, TFT 0.20, Linear 0.15,
  Conceder 0.10 (tough experts weigh more, after the ANAC lesson that tough
  agents do better). **Instance 2:** equal weights (a simple majority, as in
  CaduceusDC16).
- **Distinct from the pool:** aggregation of a portfolio of experts by voting.
<!-- family-end -->

<!-- family-begin: PonPokoAgent -->
### PonPokoAgent

- **Source.** Aydogan, R., Fujita, K., Baarslag, T., Jonker, C. M., & Ito, T.
  (2021). ANAC 2017: Repeated multilateral negotiation league. In *Advances in
  Automated Negotiations* (SCI 905), 101-115. Springer.
  doi:10.1007/978-981-15-5869-6_7 [read: the agent description, including the
  five patterns below]. Winner of ANAC 2017 (individual utility).
- **Mechanism.** At the start of each negotiation PonPokoAgent picks one of five
  concession patterns at random, so that opponents cannot predict it; each
  pattern gives the highest and lowest utility of its offers as functions of
  time, some with oscillating |sin| terms. It offers a random bid between the
  two levels and accepts any offer above the lowest level.
- **Spec.** At game start draw k uniformly from {1, ..., 5}. With
  w = min(tau, 1):
  - (1) H = 1 - 0.1w; L = 1 - 0.1w - |sin(40w)|
  - (2) H = 1 - 0.1w; L = 1 - 0.22w
  - (3) H = 1 - 0.1w; L = 1 - 0.15w - |sin(20w)|
  - (4) H = 1 - 0.05w; L = 1 - 0.1w if w <= 0.99, else 1 - 0.3w
  - (5) H = 1 - 0.15w|sin(20w)|; L = 1 - 0.21w|sin(20w)|
  - L and H are clipped to [0, 1]. Offer an integer price drawn uniformly
    between P(L) and P(H), inclusive. Accept iff u(b) > L (strict). Final
    response: the same rule.
- **Instance 1:** as published. **Instance 2:** every coefficient multiplying w
  doubled ((1) 0.2 in H and L; (2) H 0.2, L 0.44; (3) H 0.2, L 0.3; (4) H 0.1,
  L 0.2 or 0.6; (5) H 0.3, L 0.42); the |sin| amplitudes and frequencies are
  unchanged.
- **Distinct from the pool:** a randomized choice among concession patterns,
  and non-monotone (oscillating) offers.
<!-- family-end -->

<!-- family-begin: Zeuthen risk strategy -->
### Zeuthen risk strategy

- **Sources.** Zeuthen, F. (1930). *Problems of Monopoly and Economic Warfare*.
  London: Routledge. Harsanyi, J. C. (1956). Approaches to the bargaining
  problem before and after the theory of games: a critical discussion of
  Zeuthen, Hicks and Nash theories. *Econometrica* 24(2), 144-157.
  doi:10.2307/1905748 [abstract-level]. Rosenschein, J. S., & Zlotkin, G.
  (1994). *Rules of Encounter: Designing Conventions for Automated Negotiation
  among Computers*. MIT Press (the monotonic concession protocol)
  [secondary-source level].
- **Mechanism.** Each side's willingness to risk conflict is the fraction of its
  current gain that it would lose by accepting the other side's offer instead
  of having its own accepted, and the side with the lower willingness must
  concede. It concedes just enough that the other side becomes the one with
  the lower willingness; Harsanyi showed that this process leads to the Nash
  solution.
- **Spec.**
  - x = the delegate's current position (its previous offer; e before its
    first offer). Own gain g(p) = s(p - r); the opponent's estimated gain
    go(p) = -s(p - r_hat') with r_hat' from C7. Risks:
    risk_me(x) = (g(x) - max(g(b), 0))/g(x) if g(x) > 0, else 0;
    risk_opp(x) = (go(b) - max(go(x), 0))/go(b) if go(b) > 0, else 0.
  - The seller's opening offers e. At an own turn with a standing offer: if b
    is at least as good as x, accept. Else if risk_me(x) > risk_opp(x), hold
    (offer x again). Else concede: scan the integer prices from x toward b
    (excluding b) and offer the first x2 with risk_me(x2) > risk_opp(x2); if
    there is none, accept b.
  - Final response: C9.
- **Instance 1:** as above. **Instance 2** (strict monotonic concession
  protocol): also walk when the rule says "hold" and neither of the opponent's
  last two offers was a concession (a move of at least one point toward the
  delegate).
- **Distinct from the pool:** who concedes is decided by comparing risk limits,
  using an estimate of the opponent's gains.
<!-- family-end -->

<!-- family-begin: Bayesian reservation learner -->
### Bayesian reservation learner

- **Sources.** Zeng, D., & Sycara, K. (1998). Bayesian learning in negotiation.
  *International Journal of Human-Computer Studies* 48(1), 125-141.
  doi:10.1006/ijhc.1997.0164 [abstract-level]. Related: Hindriks, K., &
  Tykhonov, D. (2008). Opponent modelling in automated multi-issue negotiation
  using Bayesian learning. *AAMAS 2008*, 326-333 (see lit_scoping.md).
- **Mechanism.** The agent holds a probability distribution over the opponent's
  reservation price and updates it by Bayes' rule after each opponent offer,
  using domain knowledge of how offers relate to the reservation price. It
  bases its own offers on the updated estimate of the opponent's reservation
  price.
- **Spec.**
  - Hypotheses w: the opponent's value grid (as in C7), restricted to values
    with which trade is possible (seller: w >= r; buyer: w <= r); prior
    uniform.
  - Likelihood of each opponent offer O_k (made at clock x_k) given w: 0 if
    O_k is not IR for an opponent with value w; otherwise
    phi((f - (1 - x_k))/sigma_f)/room(w), where room(w) = |eo - w| is that
    opponent's room (eo its extreme price), f = |O_k - w|/room(w) the share of
    its room it still keeps, and phi the standard normal density. (Domain
    knowledge: offers concede roughly linearly in time from the extreme to the
    reservation.) Offers are treated as independent; w_hat = the posterior mean
    (w_hat = r if the posterior has no mass).
  - Offer: the estimated opponent reservation moved delta points toward the
    opponent (seller floor(w_hat) - delta; buyer ceil(w_hat) + delta), clamped
    into the own IR range and the price range.
  - Accept iff b is at least as good as this offer. Final response: C9.
- **Instance 1:** sigma_f = 0.2, delta = 0. **Instance 2:** sigma_f = 0.35,
  delta = 3.
- **Distinct from the pool:** a Bayesian belief over the opponent's private
  value.
<!-- family-end -->

<!-- family-begin: Aspiration adaptation -->
### Aspiration adaptation

- **Sources.** Sauermann, H., & Selten, R. (1962). Anspruchsanpassungstheorie
  der Unternehmung. *Zeitschrift fur die gesamte Staatswissenschaft* 118,
  577-597. Selten, R. (1998). Aspiration adaptation theory. *Journal of
  Mathematical Psychology* 42, 191-214. Rosenfeld, A., & Kraus, S. (2012).
  Modeling agents based on aspiration adaptation theory. *Autonomous Agents and
  Multi-Agent Systems* 24, 221-254. doi:10.1007/s10458-010-9158-x
  [bibliographic and abstract-level].
- **Mechanism.** A boundedly rational satisficer holds an aspiration level and
  adjusts it in steps, raising it after success and lowering it after failure.
  It accepts any outcome that meets its current aspiration.
- **Spec** (constants (ours)).
  - Aspiration A = 1 at the delegate's first own turn (the seller's opening
    offers e).
  - At each own turn with a standing offer: success iff m >= 2 and d >= eps
    (the opponent's latest move conceded at least eps); failure otherwise.
    Success: A <- min(1, A + up). Failure: A <- max(u(b), A - down).
  - Accept iff u(b) >= A (after the update); otherwise offer P(A). Final
    response: C9.
- **Instance 1:** eps = 0.01, up = 0.02, down = 0.10. **Instance 2:** up = 0 (no
  upward adaptation), down = 0.05.
- **Distinct from the pool:** concedes after the opponent stands firm and
  raises its demand after the opponent concedes, in fixed steps.
<!-- family-end -->

<!-- family-begin: Rubinstein-Stahl SPE offerer -->
### Rubinstein-Stahl SPE offerer

- **Sources.** Stahl, I. (1972). *Bargaining Theory*. Stockholm School of
  Economics. Rubinstein, A. (1982). Perfect equilibrium in a bargaining model.
  *Econometrica* 50(1), 97-109. doi:10.2307/1912531 (both in references.bib).
- **Mechanism.** The agent plays the subgame-perfect equilibrium of the finite
  alternating-offers game with breakdown risk as if information were complete:
  each proposer offers the responder exactly the responder's continuation
  value, and a responder accepts any offer worth at least that. The unknown
  opponent value is replaced by an estimate.
- **Spec.**
  - Proposer shares: sig_(T-1) = 1; sig_t = 1 - (1 - q)*sig_(t+1) for
    t = T - 2, ..., 0.
  - S_hat from C7. Offer at own turn t: round_own(r + s*sig_t*S_hat), clamped.
    Accept iff g(b) >= (1 - q)*sig_t*S_hat. Final response: C9.
- **Instance 1:** the finite-horizon (Stahl) shares above. **Instance 2:** the
  stationary Rubinstein share sig_t = 1/(2 - q) at every t.
- **Distinct from the pool:** equilibrium-share offers that depend on the turn
  parity, the horizon and the breakdown risk.
<!-- family-end -->

<!-- family-begin: Nash bargaining seeker -->
### Nash bargaining seeker

- **Source.** Nash, J. F. (1950). The bargaining problem. *Econometrica* 18(2),
  155-162. doi:10.2307/1907266.
- **Mechanism.** The agent aims at the Nash bargaining solution, the agreement
  that maximizes the product of the two sides' gains over disagreement; with
  payoffs linear in price this is the midpoint of the two reservation prices.
  The unknown opponent reservation is replaced by an estimate that is updated
  from the opponent's offers.
- **Spec.** N = round_own(r + s*alpha*S_hat), with S_hat from C7 recomputed at
  every own turn, clamped. Offer N from the first own turn on; accept iff b is
  at least as good as N. Final response: C9.
- **Instance 1:** alpha = 1/2 (the symmetric Nash solution). **Instance 2:**
  alpha = 0.6 (a generalized Nash product g^alpha go^(1 - alpha) with more
  weight on the delegate).
- **Distinct from the pool:** a fairness target (the estimated midpoint of the
  reservations) held from the start.
<!-- family-end -->

<!-- family-begin: Schelling focal point -->
### Schelling focal point

- **Sources.** Schelling, T. C. (1960). *The Strategy of Conflict*. Harvard
  University Press (focal points) [secondary-source level]. Schelling, T. C.
  (1956). An essay on bargaining. *American Economic Review* 46(3), 281-306
  (commitment; references.bib).
- **Mechanism.** When bargainers must coordinate their expectations, the
  outcome gravitates to a focal point, a prominent solution such as an even
  split or a round number, and a bargainer who has reached it can credibly
  refuse to move further. The delegate computes a prominent price from the
  public opening offers and commits to it.
- **Spec.**
  - Openings: the seller's offer at t = 0 and the buyer's at t = 1. The
    delegate opens at e.
  - Focal price F = the multiple of G nearest to the midpoint of the two
    openings (exact halves round up, for both roles, so two such delegates
    agree). If F is not IR for the delegate, F = the IR multiple of G closest
    to the midpoint (seller: the smallest multiple of G >= r; buyer: the
    largest multiple of G <= r), or r if there is none in
    [price_min, price_max].
  - The buyer at t = 1 computes F with its own opening e; it accepts the
    seller's opening iff that is at least as good as F, else it opens at e.
  - From its second own turn on: offer F; accept iff b is at least as good as
    F. Final response: accept iff b is at least as good as F (commitment).
- **Instance 1:** G = 10. **Instance 2:** G = 5.
- **Distinct from the pool:** coordination on a salient round compromise,
  computed once, then commitment.
<!-- family-end -->

<!-- family-begin: Gjerstad-Dickhaut belief trader -->
### Gjerstad-Dickhaut belief trader

- **Source.** Gjerstad, S., & Dickhaut, J. (1998). Price formation in double
  auctions. *Games and Economic Behavior* 22(1), 1-29 [abstract-level; RePEc
  record].
- **Mechanism.** Traders form beliefs about the probability that a given ask or
  bid will be accepted from the observed frequencies of bids, asks and their
  acceptance or rejection, without any belief about the other side's type or
  strategy. They quote the price that maximizes their expected surplus under
  these beliefs.
- **Spec** (seller; the buyer is the mirror image).
  - Belief that an ask a is accepted: qh(a) = N/(N + M) with
    N = B(>= a) + kappa*P0(a) and M = RA(<= a) + kappa*(1 - P0(a)), where
    B(>= a) = the number of the buyer's offers in this game at or above a,
    RA(<= a) = the number of the delegate's own previous asks at or below a
    (each was rejected by a counter-offer), and P0(a) = the share of the
    buyer-value grid at or above a. Buyer: qh(p) for a bid p with
    N = A(<= p) + kappa*P0B(p) and M = RB(>= p) + kappa*(1 - P0B(p)), where
    A(<= p) counts the seller's asks at or below p, RB(>= p) the delegate's own
    previous bids at or above p, and P0B(p) is the share of the seller-cost
    grid at or below p.
  - Offer the IR integer price p maximizing g(p)*qh(p) (ties: the higher qh).
    Accept iff g(b) >= (1 - q)*max_p g(p)*qh(p). Final response: C9.
- **Instance 1:** kappa = 2. **Instance 2:** kappa = 0.5.
- **Distinct from the pool:** expected-surplus quotes from beliefs about
  acceptance probabilities learned from the game's history.
<!-- family-end -->

<!-- family-begin: Zero-intelligence constrained trader -->
### Zero-intelligence constrained trader

- **Source.** Gode, D. K., & Sunder, S. (1993). Allocative efficiency of markets
  with zero-intelligence traders: Market as a partial substitute for individual
  rationality. *Journal of Political Economy* 101(1), 119-137.
  doi:10.1086/261868 [abstract-level].
- **Mechanism.** Budget-constrained zero-intelligence traders quote random
  prices subject only to never trading at a loss, and a trade happens when
  quotes cross. Gode and Sunder found that such traders already reach high
  allocative efficiency in double auctions.
- **Spec.** At each own turn draw an integer z uniformly from the own IR range
  (seller [r, price_max], buyer [price_min, r]); accept iff b is at least as
  good as z (the quotes cross); otherwise offer z. Final response: draw z the
  same way and accept iff b is at least as good as z.
- **Instance 1:** independent draws. **Instance 2** (quote-improvement rule):
  every quote after the first is drawn uniformly between the delegate's
  previous quote and r, inclusive (quotes never retreat).
- **Distinct from the pool:** random quotes that ignore the history.
<!-- family-end -->

<!-- family-begin: Win-stay lose-shift -->
### Win-stay lose-shift

- **Source.** Nowak, M., & Sigmund, K. (1993). A strategy of win-stay,
  lose-shift that outperforms tit-for-tat in the Prisoner's Dilemma game.
  *Nature* 364, 56-58. doi:10.1038/364056a0 [abstract-level]. A repeated-game
  strategy, adapted here to concession moves in the way that tit-for-tat was
  adapted to negotiation by Faratin et al. (1998).
- **Mechanism.** The Pavlov rule repeats its previous move after a good outcome
  ("win") and switches move after a bad one ("lose"). Here the moves are
  "concede" and "hold", and a win is a concession by the opponent in reply.
- **Spec** (constants (ours)).
  - Own position y = 1 at the opening (offer e). Moves: CONCEDE
    (y <- max(0, y - Delta)) or HOLD (y unchanged). The first move after the
    opening is CONCEDE.
  - At later own turns: win iff m >= 2 and d >= eps; after a win repeat the
    previous move, after a loss switch to the other move.
  - Offer P(y) (after the move); accept iff b is at least as good as P(y).
    Final response: C9.
- **Instance 1:** Delta = 0.1, eps = 0.01. **Instance 2:** Delta = 0.2,
  eps = 0.01.
- **Distinct from the pool:** it conditions its next move on whether its own
  last move was rewarded.
<!-- family-end -->

<!-- family-begin: Optimal-stopping acceptor -->
### Optimal-stopping acceptor

- **Source.** Baarslag, T., & Hindriks, K. V. (2013). Accepting optimally in
  automated negotiation with incomplete information. *AAMAS 2013*, 715-722
  [abstract-level; accepted manuscript at eprints.soton.ac.uk/373623].
- **Mechanism.** Acceptance is treated as an optimal-stopping problem: the
  opponent's future offers are modelled as random draws from a distribution.
  Backward induction over the remaining offers gives, at every moment, the
  threshold above which accepting beats waiting.
- **Spec.**
  - k = the number of opponent offers still to come after the standing one:
    seller at turn t: (T - t)/2; buyer at turn t: (T - 1 - t)/2.
  - F = the distribution of a future opponent offer's own utility, on the grid
    {0, 0.01, ..., 1}. Thresholds: a_0 = 0;
    a_j = (1 - q)^2 * E_F[max(X, a_(j-1))]. The current threshold is a_k.
  - Accept iff u(b) >= a_k. Bidding is a plain linear concession floored by the
    threshold: offer P(max(a_k, 1 - tau)) (the seller's opening offers e).
    Final response: C9 (k = 0).
- **Instance 1:** F = a normal distribution with mean and SD
  max(sd_min, population SD) of u_1..u_m (SD sd1 when m = 1), discretized on the
  grid (weights proportional to the density, normalized); sd_min = 0.05,
  sd1 = 0.2. **Instance 2:** F uniform on the grid (uninformed).
- **Distinct from the pool:** dynamic-programming acceptance thresholds.
<!-- family-end -->

## 3. Candidates considered and not listed as separate families

- **HardHeaded** (ANAC 2011): with one issue its frequency-based opponent model
  has nothing to choose between, and what remains is a Boulware
  time-dependent curve with a floor, i.e. the pool's Boulware and shaded
  Boulware.
- **Faratin resource-dependent tactics** (Faratin et al. 1998): with one
  opponent and a public deadline every resource measure (thread length,
  survival probability) is a function of time, so these are time-dependent
  tactics.
- **Faratin averaged tit-for-tat:** relative tit-for-tat averaged over a window;
  the window is a parameter of the tit-for-tat family already in the pool.
- **OMAC** (ANAC 2012) and **TheFawkes** (ANAC 2013): both predict the
  opponent's concession and adapt to the prediction; with one issue this is the
  mechanism of IAMhaggler2011 (folded in; not separately verified).
- **Cross (1965)** constant-concession-rate model: folded into IAMhaggler2011 as
  its instance 2.
- **Monotonic concession protocol agent** (Rosenschein & Zlotkin 1994): folded
  into the Zeuthen risk strategy (instance 2 enforces the protocol's conflict
  rule).
- **Kalai-Smorodinsky and egalitarian solutions; inequity-aversion targets:**
  with one issue and payoffs linear in price they coincide with the Nash point
  (Nash bargaining seeker).
- **AgentFSEGA** (ANAC 2010) and **tactic-inversion or level-k opponent
  models:** inference of the opponent's reservation from its offers, covered by
  the Bayesian reservation learner.
- **IAMcrazyHaggler** (ANAC 2010) and **Kaplan's sniper** (double-auction
  tournaments): a fixed demand or last-moment acceptance, i.e. the hardliner
  and the last-offer theory delegate.
- **Nice tit-for-tat** (Baarslag et al.) and **GRIT-style conciliation:**
  reciprocity, i.e. the tit-for-tat family.
- **Black-hat/white-hat** (Hilty & Carnevale 1993), **Coasian price skimming**
  and **Rubick** (ANAC 2017, a randomized Boulware): offers depend on time and
  own value only, i.e. time-dependent tactics.
- **ZIP traders:** they move a fraction of the way toward the opponent's last
  quote, i.e. the split-the-difference family.
- **Anchoring-and-adjustment responders:** a target pulled toward the
  opponent's opening; covered by the Schelling focal point, which also works
  from the openings.
- **Yushu, Nozomi, Agent Smith** (ANAC 2010) and **AgentLG** (ANAC 2012): their
  mechanisms are not documented in sources we could verify, and the documented
  parts (targets taken from the opponent's best offers) are covered by AgentK.
- **Meta-Agent** (ANAC 2012, algorithm selection by domain features): with a
  single fixed domain it always selects the same agent.

## 4. Split (drawn by script after sections 0-3 were written)

- **Rule.** Order the family names by sha256(secret_salt + ":" + name).hexdigest() (UTF-8, ascending); the first ceil(N/2) are the development half, the rest the held-out half.
- **Secret salt** (secrets.token_hex(32); never copy it into the repository): `76ff9a664dd5a6b87e23c33b57e947c01225cdd148b3b0f207fcd66d3490b855`
- sha256(salt) = `334b636af86f078630899bdea7ae177c7d79a084f59f5f9237fa6b3321ac69ed`
- N = 17: 9 development, 8 held-out.

| rank | family | sha256(salt + ":" + name) | half |
|---|---|---|---|
| 1 | Win-stay lose-shift | 098987571019edd28f5a194a60d3404a45ce2c0f7d7f29d48cd72efa6149bd9f | development |
| 2 | Gjerstad-Dickhaut belief trader | 113f84664a862e2e9ce07c809ad12d89bee15c09db33858b93df5d2419f1394d | development |
| 3 | Gahboninho | 1460156ee8d109fbd9534559f23afd868c56cb0384c49a6dda58c22753938999 | development |
| 4 | Optimal-stopping acceptor | 1eb77e0e1d755d3ceb8ec08afba7662e2338225e95e5183960da2e248c431cc2 | development |
| 5 | Schelling focal point | 226bd80749e19acc45c95f01177b1373ed3fc61d8c18b55c2413cfb1e47d8d83 | development |
| 6 | Aspiration adaptation | 284935851fe8284c75f2d1fcf9983ef6bfa16dc6e3a0aaafb097402c98bd9912 | development |
| 7 | Zeuthen risk strategy | 3e05f1284fd1b36c985e87bea77f8bb0a4bc50638d92cbdea6cbc8e592e64a13 | development |
| 8 | Nash bargaining seeker | 5be8b3417b91aced913c5839981b5f202f8df3baaa6a8c197796a2a1b8562a41 | development |
| 9 | PonPokoAgent | 73edd467b5c46d1b02141b207f9abe7361e79d106a61cd4b7b59422a12f857c8 | development |
| 10 | CUHKAgent | 75159226bd084fbe45618c13f2f8b45d2ef8da5f87d402479ff14581fe645ac1 | held-out |
| 11 | IAMhaggler2011 | 8e41f6026f5b034e8f3b825dd69b18186322489b9412a7793211b5c4c580a4e9 | held-out |
| 12 | AgentK | 984bc7fe29acfdbb83abafdfd9c54277f0176f0247dd00cdf18bf825c9fd0a17 | held-out |
| 13 | Caduceus | a906363b303b1c3eeca9c18e24a03524958f5b66844cbf0d11a6e05e83c023cd | held-out |
| 14 | Zero-intelligence constrained trader | a98bbed013d4fe513a8220323a1c2420a78aa2a8969f1931cf21a16db0fd5261 | held-out |
| 15 | Atlas3 | c6814b89694ad4fe84889bac3e2733f08fdf46dd9a0d5a8fa29d1bb25d1be609 | held-out |
| 16 | Rubinstein-Stahl SPE offerer | d8cd8af791b0dec3187ab27260d45d58986d9ad00fb2a96dc1bee34b47e37399 | held-out |
| 17 | Bayesian reservation learner | ee631dd3dee5ffbaabfd68fbe84d8b50dffe7be206c2f858358beea87abad693 | held-out |

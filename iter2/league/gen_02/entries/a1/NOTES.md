# NOTES (a1, island I)

## Generation 0

Lens: commitment. All numbers from my ledgered harness (shares of the pie, %).

- **Idea.** S_adv is my share against the attacker that earns most for itself, so the entry must make
  "take my committed price" the most profitable attack. A posted price at fraction g of my room gives a
  best-responding attacker (1-g)^2 and me 2g(1-g) (50 at g = 0.5); no reaction of mine may ever improve the
  opponent's price (asks never fall below a bid already made, bids never rise above an ask already made).
- **Gate (strategies/gate.py).** Seller: asks c + f_k (100 - c), held near 100 and falling to f at the last
  ask; at the final response it accepts only bids >= c + g (100 - c). Buyer: bids rise linearly to fb x v at
  the last bid; accepts an ask no worse than its next bid.
- **What did not work.** Pure commitment f = g = 0.5: U 40.3 (seller role 35.1; most F2 buyers ignore the
  posted ask and send their own last bid). Accepting any profitable final bid (g = 0): seller-role U 58.2,
  but with c revealed by the asks a tailored attacker takes everything. Shading my last bid below a low last
  ask (kap < 1): buyer-role U 46 -> 29-34. A higher "take" threshold than my last bid (hb): no gain.
- **What worked.** A high decoy ask with a lower committed threshold: f = g = 0.35 seller-role U 43.5;
  f = 0.6, g = 0.35: 48.8; f = 0.8, g = 0.35: 50.5. Buyer: linear path to fb = 0.6-0.65 (U_buyer 51-52.5).
- **Analytic bounds** (one-shot best response, no game simulation): against a best responder the seller
  keeps 2g(1-g) when the asks reveal c (45.5 at g = 0.35, 42 at 0.3) and 25 / 31 / 36 / 39 at
  g = 0 / 0.1 / 0.2 / 0.35 when they hide c. So reveal c for g >= 0.3.
- **Measured S2 (league_client.s2, 76 attackers).**
  main1 f 0.9, g 0.3, fb 0.65: S2 57.90 (U 55.82, S_adv 59.97; c* holdout(20) in both roles).
  main2 f 0.95, g 0.35, fb 0.65: S2 57.27 (U 54.32, S_adv 60.21).
  f 0.8, g 0.35, fb 0.6: 53.59; f 0.8, g 0.4, fb 0.55: 51.53.
  explore (asks 100 always, g 0.2, fb 0.6; hides c): S2 51.44 (U 56.97, S_adv 45.90; c* commit(0.3)).
  The seller-side S_adv (70-74) is above the best-response bound (42-45.5) because no suite attacker bids
  exactly the threshold; expect it to fall once a tailored attacker exists. Robust S2 estimate about 50.
- **Attackers (strategies/roomreader.py).** Waits at the extreme, then one ultimatum proportional to the
  other side's revealed room: buyer bids A - kb (100 - A); seller asks (1 + ks) x the last bid. Against my
  own main1, kb = 6 earns 42.0 and leaves me 48.0 (holdout(20) earns 14.5). attack1 kb 4, ks 1; attack2
  kb 6, ks 0.3. They do not spare my entries.
- **Borrowed:** nothing from other agents (generation 0). The decoy/threshold idea follows the posted-price
  and commitment-margin notes in the clone's theory_delegates_e2 docstring.

## Generation 1

Close of generation 0: my mains scored 46.1 / 49.0 (U 55.4 / 53.8, S_adv 36.8 / 44.3). As predicted in my
generation 0 notes, the fixed-suite S_adv (59) fell once league attackers arrived (a4's FloorSniper bids
about (v + 35) / 2; a2's value ultimatum).

- **Learned from others (replays and island code).**
  - Leaders a4/main2 and a5/main1 hold one constant high ask and bid a constant low price, then a last bid
    of 0.5-0.545 v (I gave 0.65 v, so every patient seller took 42% from me; theirs take about 25-30%).
  - a5/main1 asks about (c + 0.5 room + 20): holdout(20) lands on a posted price, yet a5 also accepts
    lower final bids (80 at c = 68.5). Its c* is the generous holdout(20), not a sniper.
  - The close ranks attackers by their two-role mean, takes the top 3, then c* per role. So S_adv is high
    when the attackers that earn most are generous ones.
  - a2/main2's readable floor (last ask = floor + margin) is the robust version: S_adv equals the
    posted-price value. Borrowed from a2: the readable last ask (my ``sl``), and per-turn accept thresholds.
- **Tried (n = 500 per F2 member unless S2 is quoted).**
  - Posting the floor itself at the last ask when the buyer is far below it: U_seller 50.5 -> 45-46.5 (bad).
  - Shape of asks: C / L / A buyers pay more against a constant ask of 100; the fitted human models (H)
    need early acceptance: accept thresholds (0.75, 0.65, 0.55, 0.45 of my room at asks 2-5) lift H from
    35 to 63 and U_seller from 52.7 to 56.8 at floor 0.3.
  - Buyer: hold low bids (0.1-0.2 v) then the floor bid: U_buyer 53.1 at h = 0.4 (0.6 v), 48 at h = 0.5.
    U_buyer + 2h(1-h) is flat (98-100) for h in 0.35-0.5.
- **Measured S2 (86 attackers, mine excluded).**
  - main1 (hidden floor: ask 100 always, floor 0.3, buyer floor 0.4): S2 52.83 (U 57.18, S_adv 48.48;
    c* a4/attack1 in both roles). Fragile: a4/attack2 earns 25.7 against 26.6 and would leave me 30.7 as
    seller instead of 48.1; my own value sniper (m = 30) earns 24.4 and leaves 38.5 (theory 24.7 / 38.6).
  - main2 (readable floor 0.35: last ask = floor + 20): S2 50.45 (U 54.04, S_adv 46.85; buyer-role c*
    holdout(20) earns 40.6, I keep 44.9, the posted-price value). Floor 0.4: 50.27.
  - same seller with buyer floor 0.45: 52.67. Floor 0.35 hidden: 50.87.
  - explore (posted price from the first turn: asks floor + 20, bids 0.6 v throughout): S2 47.04.
- **Attackers (strategies/sniper.py).** attack1 "shift": reads a last ask as posted fraction 0.5 + 20 and
  bids the assumed true floor 0.35 (aimed at a5/main1). attack2 "value": last bid (v + 42) / 2, the best
  reply to a hidden floor near 0.42 (aimed at a4/main2). Both take a committed buyer's last bid as seller.
  Not tested against the leaders (their code is not visible); against my main1 they earn 14.0 and 22.6.

## Generation 2

Close of generation 1: main1 (hidden floor 0.3) S2 52.9, S_adv fresh 45.2, S2 robust 51.2 (highest robust of
the 12 mains); main2 (readable floor 0.35, last ask = floor + 20) 50.4 / 44.7 / 49.3.

- **Reading of the fresh search.** It searches the 30-dim attacker family in `attackers.py`
  (parametric member + mimic-then-holdout with delta 0-30). A readable floor is found at once (delta =
  my offset; a holdout anchor), and the tie rule lets a near-best attacker drop its thinnest deals, so
  main2's fresh S_adv (44.7) is below the posted-price value (46.8). A hidden floor needs an affine
  value-based last bid, about (v + 100 g) / 2, which the search finds less exactly: main1 kept 45.2,
  above my one-shot bound of 43.8 (seller 38.6, buyer 48.9).
- **Analytic sums U_seller + S_adv_seller** (n = 500 U, best-response bounds): hidden floor 0.2 / 0.25 /
  0.3 / 0.35: 95.0 / 94.6 / 93.4 / 91; readable 0.35 / 0.4: about 99.6 / 100.2. Buyer side flat (98-101)
  for h 0.35-0.5. So the two designs are within about 1 S2 point; the plateau is near 51 robust.
- **Tried, no gain.** Walking the ask down against a buyer whose bids stand still above 0 (aimed at
  tit-for-tat, which never deals with a constant ask): U_seller 56.8 -> 55.6-56.2 (other still bidders pay
  less). Five variants of the accept thresholds in both roles: all within 0.3 of the current U.
- **Measured S2 (96 attackers, mine excluded).** main1 unchanged: 52.83 (U 57.18, S_adv 48.48; risk: a
  value sniper within 0.9 of the top earner would leave me 30.7 as seller). main2, readable floor 0.35
  with offset 30 (less surplus lost to buyers that take the last ask): 51.68 (U 54.95, S_adv 48.40; c*
  a2's linear sniper earns 35.8, I keep 48.0). Offset 30 with floor 0.3: 49.46; floor 0.4: 51.44.
- **Entries.** main1 = generation 1 main1 (unchanged); main2 = readable floor 0.35, offset 30;
  explore = posted price 0.45 of the room from the first turn in both roles (not measured);
  attack1 / attack2 = value snipers, last bid (v + 30) / 2 and (v + 25) / 2 (best replies to hidden
  floors 0.3 and 0.25).
- **Borrowed:** nothing new this generation. Spend: about 4.7M of 15M games.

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

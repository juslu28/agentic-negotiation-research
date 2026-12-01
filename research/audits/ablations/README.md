# Ablations of A* (protocol 10.4, template T8)

An isolated auditor (Claude Sonnet; D-008) received A*'s code (w4:w4_probe_e, class ProbeE), the game
contract and the ablation menu. It had no access to held-out material. Every ablated file passes the
eligibility check. The files are frozen in `freeze/strategies/` as
`w4_w4_probe_e_H1.py`, `w4_w4_probe_e_H2.py` and `w4_w4_probe_e_H3.py`. The diffs are in `diffs.txt`.

- **H1 (offer-path reservation shading -> truthful reservation).** One line changed: `clip_pad` goes
  from 10.0 to 0.0. It was the only offer-path shading, so FAST-mode offers now clip at the truthful
  reservation. ProbeE has no final-response commitment (it accepts any IR offer), so the theory check of
  protocol 10.4 is moot.
- **H2 (end-game -> baseline end-game).** The last 4 turns are T-3, T-2, T-1 and the final response at T.
  The original logic still runs, so internal state is unchanged. Its actions are then replaced:
  - accept if the standing offer is at least as good as ProbeE's own next offer;
  - make its own last offer (buyer at T-1, seller at T-2) at the reservation price.
- **H3 (adaptive components frozen at their average over F).** The auditor measured F with
  `play_matches` (46 opponents, E0, 300 matches per opponent and role).
  - The mode ends FAST in about 74% of buyer games and 55% of seller games, so it is frozen at FAST.
  - Every opponent-detection override fires in under half of F-games, so all are frozen off.
  - The FAST schedule and the final response remain.

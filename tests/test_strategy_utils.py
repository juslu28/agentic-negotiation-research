import ast
import pathlib

import numpy as np

from negotiation import strategy_utils as su
from negotiation.core import ACCEPT, BUYER, CLAIM_FINAL, CLAIM_LIMIT, CLAIM_OUTSIDE, NO_PRICE, OFFER, SELLER, WALK

# Two matches, T = 6; offers made at turns 0..3 (seller 0, 2; buyer 1, 3).
OFFERS = np.array([[90, 10, 80, 20, NO_PRICE, NO_PRICE],
                   [70, 40, 70, 35, NO_PRICE, NO_PRICE]])
CLAIMS = np.array([[0, CLAIM_LIMIT, CLAIM_FINAL, CLAIM_OUTSIDE, 0, 0],
                   [0, 0, 0, CLAIM_FINAL, 0, 0]], np.int8)
CVALS = np.array([[0, 30, 0, 25, 0, 0], [0, 0, 0, 0, 0, 0]])


def test_history_helpers():
    assert su.last_offer_by(SELLER, OFFERS, 4).tolist() == [80, 70]
    assert su.last_offer_by(BUYER, OFFERS, 4).tolist() == [20, 35]
    assert su.last_offer_by(BUYER, OFFERS, 1).tolist() == [NO_PRICE, NO_PRICE]
    assert su.offers_by(SELLER, OFFERS, 4).tolist() == [[90, 80], [70, 70]]
    # Seller sees buyer concessions (+10, -5); buyer sees seller concessions (+10, 0).
    assert su.opponent_concessions(SELLER, OFFERS, 4).tolist() == [[10], [-5]]
    assert su.opponent_concessions(BUYER, OFFERS, 4).tolist() == [[10], [0]]
    assert su.last_opponent_concession(BUYER, OFFERS, 2).tolist() == [0, 0]
    assert su.total_opponent_concession(SELLER, OFFERS, 4).tolist() == [10, -5]
    assert su.best_opponent_offer(SELLER, OFFERS, 4).tolist() == [20, 40]
    assert su.best_opponent_offer(BUYER, OFFERS, 4).tolist() == [80, 70]
    assert su.best_opponent_offer(SELLER, OFFERS, 1).tolist() == [NO_PRICE, NO_PRICE]
    code, val = su.latest_claim(BUYER, CLAIMS, CVALS, 4)
    assert code.tolist() == [CLAIM_OUTSIDE, CLAIM_FINAL] and val.tolist() == [25, 0]
    assert su.latest_valued_claim(BUYER, CLAIMS, CVALS, 4).tolist() == [25, NO_PRICE]
    assert su.latest_valued_claim(BUYER, CLAIMS, CVALS, 4, codes=(CLAIM_LIMIT,)).tolist() == [30, NO_PRICE]


def test_value_helpers():
    assert su.reservation_price(SELLER, [10.5, 10.0]).tolist() == [11, 10]
    assert su.reservation_price(BUYER, [10.5, 10.0]).tolist() == [10, 10]
    assert su.is_ir(SELLER, [10, 11], 10.5).tolist() == [False, True]
    assert su.is_ir(BUYER, [10, 11], 10.5).tolist() == [True, False]
    assert su.round_toward_self(SELLER, [1.2]).tolist() == [2]
    assert su.round_toward_self(BUYER, [1.8]).tolist() == [1]
    assert su.time_fraction(19, 20) == 1.0


def test_make_actions_and_scalar_moves():
    a = su.make_actions([5, 6, 7], accept=[True, False, False], walk=[False, False, True],
                        claim=[CLAIM_LIMIT] * 3, claim_value=[9] * 3)
    assert a.kind.tolist() == [ACCEPT, OFFER, WALK]
    assert a.claim.tolist() == [0, CLAIM_LIMIT, 0] and a.claim_value.tolist() == [0, 9, 0]
    assert su.offer(5, CLAIM_FINAL)[:3] == (OFFER, 5, CLAIM_FINAL)
    assert su.accept()[0] == ACCEPT and su.walk()[0] == WALK


def test_strategy_utils_imports_only_allowed_modules():
    src = pathlib.Path(su.__file__).read_text()
    mods = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            mods |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add(("." * node.level) + (node.module or ""))
    assert mods <= {"numpy", "math", ".core", "__future__"}, mods

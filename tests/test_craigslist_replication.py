"""Import check: the loader reproduces the published and scoping descriptives of
CraigslistBargain (He et al. 2018; research/data_scoping.md 3.1) on the full
corpus. Aggregates only. Skipped when the raw data is absent."""
import pytest

from negotiation.data import craigslist as cl
from negotiation.data import raw

pytestmark = pytest.mark.skipif(not raw.raw_available(), reason="raw CraigslistBargain data absent")


@pytest.fixture(scope="module")
def agg():
    return cl.import_check_descriptives()


def test_sizes(agg):
    assert agg["dialogues"] == 6682
    assert agg["by_orig_split"] == {"train": 5247, "dev": 597, "test": 838}
    assert agg["scenarios"] == 4072
    assert agg["posts"] == 1402


def test_outcomes(agg):
    assert round(agg["deal_share"], 3) == 0.749
    assert agg["end_counts"] == {"deal": 5005, "rejected": 463, "quit": 579, "none": 635}


def test_first_offers(agg):
    assert agg["buyer_first_offer_n"] == 2602          # buyer named the first price
    assert round(agg["buyer_first_offer_median"], 2) == 0.70
    assert round(agg["seller_counter_median"], 2) == 0.89


def test_final_price_and_length(agg):
    assert agg["final_price_n"] == 5005
    assert round(agg["final_price_median"], 2) == 0.84
    assert agg["messages_median"] == 7

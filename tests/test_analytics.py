from datetime import date

from domain.analytics.analytics import BasketAnalytics
from domain.models import Basket


def test_overview_and_rankings(repo):
    db = repo._db
    analytics = BasketAnalytics(db)
    overview = analytics.overview()

    assert (
        overview["baskets"],
        overview["unique_members"],
        overview["unique_items"],
        overview["total_records"],
    ) == (
        2,
        2,
        2,
        4,
    )
    assert analytics.top_items(1).iloc[0]["item"] == "milk"
    assert analytics.least_items(1).iloc[0]["item"] == "bread"
    assert analytics.most_active_members(1).iloc[0].member_number == 1


def test_member_transactions(repo):
    db = repo._db
    analytics = BasketAnalytics(db)

    transactions = analytics.member_transactions(1)

    assert len(transactions) == 2
    assert set(transactions["item"]) == {"bread", "milk"}
    assert int(transactions["quantity"].sum()) == 3

    no_transactions = analytics.member_transactions(999)
    assert no_transactions.empty


def test_repeat_purchase_rate_respects_date_filter(repo):
    db = repo._db
    repo.add(Basket(1, date(2015, 2, 3), {"milk": 1}))
    analytics = BasketAnalytics(db)

    assert analytics.repeat_purchase_rate() == 0.5
    assert analytics.filter_date("2015-02-01", "2015-02-01").repeat_purchase_rate() == 0


def test_repeat_items_respects_date_filter(repo):
    db = repo._db
    repo.add(Basket(1, date(2015, 2, 3), {"milk": 1}))
    analytics = BasketAnalytics(db)

    all_dates = analytics.repeat_items(min_buyers=1)
    one_day = analytics.filter_date("2015-02-01", "2015-02-01").repeat_items(
        min_buyers=1
    )

    all_milk_share = float(
        all_dates.loc[all_dates["item"] == "milk", "repeat_share"].iloc[0]
    )
    one_day_milk_share = float(
        one_day.loc[one_day["item"] == "milk", "repeat_share"].iloc[0]
    )

    assert all_milk_share == 0.5
    assert one_day_milk_share == 0.0


def test_member_profile_hides_favourite_when_no_item_repeats(repo):
    db = repo._db
    analytics = BasketAnalytics(db)

    profile = analytics.member_profile(2)

    assert profile is not None
    assert profile["favourite_item"] is None

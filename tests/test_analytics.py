from domain.analytics.analytics import BasketAnalytics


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

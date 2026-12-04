from datetime import date

import pandas as pd
import pytest

from domain.models import (
    Basket,
    BasketNotFoundError,
    DuplicateBasketError,
    SearchCriteria,
)


def test_import_is_idempotent(repo, clean):
    before = repo.stats()
    repo.import_frame(clean()[0])

    assert before.baskets == 2
    assert before.line_items == 3
    assert before.items == 2
    assert repo.stats() == before


def test_crud_round_trip(repo):
    basket = Basket(9, date(2015, 3, 1), {"Eggs ": 2})
    repo.add(basket)
    assert repo.get("9_20150301").items == {"eggs": 2}

    with pytest.raises(DuplicateBasketError):
        repo.add(basket)
    repo.update("9_20150301", {"tea": 1})
    assert repo.get("9_20150301").items == {"tea": 1}
    assert repo.delete("9_20150301")
    assert repo.get("9_20150301") is None
    assert not repo.delete("9_20150301")


def test_update_missing_basket(repo):
    with pytest.raises(BasketNotFoundError):
        repo.update("nope", {"tea": 1})


def test_search_returns_whole_basket(repo):
    found = repo.search(SearchCriteria(item="BREAD"))
    assert [basket.basket_id for basket in found] == ["1_20150201"]
    assert set(found[0].items) == {"milk", "bread"}
    assert len(repo.search(SearchCriteria(start=date(2015, 2, 2)))) == 1
    assert len(repo.search(SearchCriteria(member_number=1), limit=1)) == 1


def test_rejects_invalid_baskets():
    with pytest.raises(ValueError):
        Basket(1, date(2015, 1, 1), {})
    with pytest.raises(ValueError):
        Basket(1, date(2015, 1, 1), {"milk": 0})


def test_search_items_with_slash(repo):
    repo.add(Basket(9, date(2015, 3, 5), {"rolls/buns": 1}))
    found = repo.search(SearchCriteria(item="rolls/buns"))
    assert len(found) == 1


def test_clear_removes_all_rows(repo):
    repo.clear()
    stats = repo.stats()
    assert stats.members == 0
    assert stats.items == 0
    assert stats.baskets == 0
    assert stats.line_items == 0


def test_to_frame_has_expected_shape_and_date_type(repo):
    frame = repo.to_frame()
    assert frame.columns.tolist() == [
        "basket_id",
        "Member_number",
        "Date",
        "itemDescription",
        "quantity",
    ]
    assert pd.api.types.is_datetime64_any_dtype(frame["Date"])
    assert len(frame) == 3


def test_search_can_combine_filters(repo):
    repo.add(Basket(9, date(2015, 2, 1), {"bread": 1}))
    repo.add(Basket(9, date(2015, 2, 3), {"bread": 1}))

    found = repo.search(
        SearchCriteria(member_number=9, item="bread", start=date(2015, 2, 2))
    )
    assert [basket.basket_id for basket in found] == ["9_20150203"]

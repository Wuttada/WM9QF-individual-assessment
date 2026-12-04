from datetime import date

import pytest

from domain.models import SearchCriteria


def test_search_criteria_normalises_item_filter():
    criteria = SearchCriteria(item="  MILK  ")
    assert criteria.item == "milk"


def test_search_criteria_rejects_non_positive_member_number():
    with pytest.raises(ValueError, match="positive integer"):
        SearchCriteria(member_number=0)


def test_search_criteria_rejects_empty_item_filter():
    with pytest.raises(ValueError, match="must not be empty"):
        SearchCriteria(item="   ")


def test_search_criteria_rejects_inverted_date_range():
    with pytest.raises(ValueError, match="on or before"):
        SearchCriteria(start=date(2015, 2, 2), end=date(2015, 2, 1))

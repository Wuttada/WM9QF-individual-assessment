import pytest

from domain.cleaning.cleaner import default_steps


def test_issues_are_dropped_and_reported(clean):
    df, report = clean()

    assert report.rows_in == 7
    assert report.rows_out == 3
    assert report.issues["rows dropped: missing/blank value"] == 1
    assert report.issues["rows dropped: invalid member number"] == 1
    assert report.issues["rows dropped: unparseable date"] == 1
    assert report.issues["duplicate member-date-item rows merged into quantity"] == 1
    assert len(df) == 3


def test_duplicates_merge_into_quantity(clean):
    df, _ = clean("quantity")
    row = df[(df.Member_number == 1) & (df.itemDescription == "milk")].iloc[0]
    assert row.basket_id == "1_20150201"
    assert row.quantity == 2


def test_duplicates_can_be_dropped(clean):
    df, _ = clean("drop")
    assert (df.quantity == 1).all()


def test_unknown_policy():
    with pytest.raises(ValueError):
        default_steps("nope")

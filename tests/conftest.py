import pandas as pd
import pytest

from domain.cleaning.cleaner import BasketDataCleaner, default_steps
from infrastructure.persistence.database import DatabaseManager
from infrastructure.persistence.repository import SqliteBasketRepository


@pytest.fixture
def raw_df():
    return pd.DataFrame(
        {
            "Member_number": ["1", "1", "1", "2", "x", "3", "4"],
            "Date": [
                "01-02-2015",
                "01-02-2015",
                "01-02-2015",
                "02-02-2015",
                "01-02-2015",
                "not a date",
                "03-02-2015",
            ],
            "itemDescription": [
                "Milk ",
                "milk",
                "bread",
                "milk",
                "bread",
                "bread",
                None,
            ],
        }
    )


@pytest.fixture
def clean(raw_df):
    def _clean(policy="quantity"):
        return BasketDataCleaner(default_steps(policy)).clean(raw_df.copy())

    return _clean


@pytest.fixture
def db():
    database = DatabaseManager()
    yield database
    database.close()


@pytest.fixture
def repo(db, clean):
    repository = SqliteBasketRepository(db)
    repository.import_frame(clean()[0])
    return repository

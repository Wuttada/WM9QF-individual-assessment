"""Small abstractions the high-level code depends on (Dependency Inversion).

Each protocol is deliberately narrow (Interface Segregation): the report code
only needs a BasketReader, the ingestion code only needs a BasketWriter, etc.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

import pandas as pd

from .models import Basket, CleaningReport, DatabaseStats, SearchCriteria


class DataLoader(Protocol):
    def load(self) -> pd.DataFrame: ...


class DataCleaner(Protocol):
    def clean(self, df: pd.DataFrame) -> tuple[pd.DataFrame, CleaningReport]: ...


class CleaningStep(Protocol):
    name: str

    def apply(self, df: pd.DataFrame, report: CleaningReport) -> pd.DataFrame: ...


class BasketReader(Protocol):
    def get(self, basket_id: str) -> Basket | None: ...
    def search(
        self, criteria: SearchCriteria, limit: int | None = None
    ) -> list[Basket]: ...
    def to_frame(self) -> pd.DataFrame: ...
    def stats(self) -> DatabaseStats: ...


class BasketWriter(Protocol):
    def add(self, basket: Basket) -> None: ...
    def update(self, basket_id: str, items: Mapping[str, int]) -> Basket: ...
    def delete(self, basket_id: str) -> bool: ...
    def import_frame(self, df: pd.DataFrame) -> None: ...
    def clear(self) -> None: ...


class QueryRunner(Protocol):
    def query_df(self, sql: str, params: tuple = ()) -> pd.DataFrame: ...

"""Application services: each coordinates collaborators for one use case.

They hold no SQL, no file formats and no printing; they only depend on the
abstractions in interfaces.py or on other focused components.

Internally they dispatch explicit command objects (GoF Command) so each
use-case action stays isolated and easy to extend/test.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol, TypeVar

import pandas as pd

from domain.analytics.algorithms import AlgorithmService
from domain.analytics.analytics import BasketAnalytics
from domain.analytics.features import FeatureBuilder
from domain.interfaces import BasketReader, BasketWriter, DataCleaner, DataLoader
from domain.models import (
    DATE,
    Basket,
    BasketNotFoundError,
    CleaningReport,
    DatabaseStats,
    SearchCriteria,
)
from infrastructure.observability.activity_log import ActivityLogger
from infrastructure.reporting.exporter import ReportExporter
from infrastructure.reporting.visualisation import VisualisationService


@dataclass(frozen=True)
class IngestionResult:
    cleaning: CleaningReport
    database: DatabaseStats


ResultT = TypeVar("ResultT")


class ApplicationCommand(Protocol[ResultT]):
    def execute(self) -> ResultT: ...


class CommandDispatcher:
    """GoF Command invoker for application-level use cases."""

    def run(self, command: ApplicationCommand[ResultT]) -> ResultT:
        return command.execute()


@dataclass(frozen=True)
class _RunIngestionCommand:
    loader: DataLoader
    cleaner: DataCleaner
    writer: BasketWriter
    reader: BasketReader
    logger: ActivityLogger
    reset: bool = False

    def execute(self) -> IngestionResult:
        raw = self.loader.load()
        clean, report = self.cleaner.clean(raw)
        if self.reset:
            self.writer.clear()
        self.writer.import_frame(clean)
        stats = self.reader.stats()
        self.logger.info(
            "ingest",
            rows_in=report.rows_in,
            rows_kept=report.rows_out,
            reset=self.reset,
            baskets=stats.baskets,
        )
        return IngestionResult(report, stats)


@dataclass(frozen=True)
class _AddBasketCommand:
    writer: BasketWriter
    logger: ActivityLogger
    member_number: int
    purchase_date: date
    items: Mapping[str, int]

    def execute(self) -> Basket:
        basket = Basket(self.member_number, self.purchase_date, self.items)
        self.writer.add(basket)
        self.logger.info(
            "add_basket", basket_id=basket.basket_id, items=dict(basket.items)
        )
        return basket


@dataclass(frozen=True)
class _GetBasketCommand:
    reader: BasketReader
    basket_id: str

    def execute(self) -> Basket:
        basket = self.reader.get(self.basket_id)
        if basket is None:
            raise BasketNotFoundError(f"basket {self.basket_id} not found")
        return basket


@dataclass(frozen=True)
class _SearchBasketsCommand:
    reader: BasketReader
    logger: ActivityLogger
    criteria: SearchCriteria
    limit: int | None = 50

    def execute(self) -> list[Basket]:
        results = self.reader.search(self.criteria, self.limit)
        self.logger.info("search", criteria=self.criteria, results=len(results))
        return results


@dataclass(frozen=True)
class _UpdateBasketCommand:
    writer: BasketWriter
    logger: ActivityLogger
    basket_id: str
    items: Mapping[str, int]

    def execute(self) -> Basket:
        basket = self.writer.update(self.basket_id, self.items)
        self.logger.info(
            "update_basket", basket_id=self.basket_id, items=dict(basket.items)
        )
        return basket


@dataclass(frozen=True)
class _DeleteBasketCommand:
    writer: BasketWriter
    logger: ActivityLogger
    basket_id: str

    def execute(self) -> None:
        if not self.writer.delete(self.basket_id):
            raise BasketNotFoundError(f"basket {self.basket_id} not found")
        self.logger.info("delete_basket", basket_id=self.basket_id)


@dataclass(frozen=True)
class _ClearDatabaseCommand:
    writer: BasketWriter
    logger: ActivityLogger

    def execute(self) -> None:
        self.writer.clear()
        self.logger.info("clear_database")


@dataclass(frozen=True)
class _GenerateReportCommand:
    analytics: BasketAnalytics
    algorithms: AlgorithmService
    features: FeatureBuilder
    reader: BasketReader
    visualiser: VisualisationService
    exporter: ReportExporter
    logger: ActivityLogger
    top_n: int
    tables: dict
    start: date | str | None = None
    end: date | str | None = None

    def execute(self) -> list[Path]:
        a = self.analytics
        if self.start is not None and self.end is not None:
            a = a.filter_date(self.start, self.end)

        overview = {
            **a.overview(),
            "repeat_purchase_rate": f"{a.repeat_purchase_rate():.1%}",
        }
        if not overview["baskets"]:
            raise ValueError("database is empty, run the 'load' command first")

        rules = self.algorithms.association_rules(start=self.start, end=self.end)
        frame = self.reader.to_frame()
        if self.start is not None:
            frame = frame[frame[DATE] >= pd.to_datetime(self.start)]
        if self.end is not None:
            frame = frame[frame[DATE] <= pd.to_datetime(self.end)]

        charts = [
            self.visualiser.top_items(a.top_items(self.top_n)),
            self.visualiser.monthly_trend(a.baskets_per_month()),
            self.visualiser.weekday_pattern(a.baskets_per_weekday()),
            self.visualiser.basket_size(a.basket_size_distribution()),
            self.visualiser.member_activity(a.purchases_per_member()),
            self.visualiser.top_rules(rules, self.top_n),
        ]

        tables = dict(self.tables)
        tables["Strongest item pairs (lift)"] = (
            rules[rules.antecedent < rules.consequent]
            .head(self.top_n)
            .assign(
                antecedent=lambda d: d.antecedent.str[0],
                consequent=lambda d: d.consequent.str[0],
            )
            .round(4)
        )

        title = "Supermarket basket report"
        files = [
            *charts,
            self.exporter.dashboard(title, overview, tables, charts),
            self.exporter.markdown(title, overview, tables),
            self.exporter.json(overview, "overview"),
            self.exporter.csv(a.purchases_per_member(), "purchases_per_member"),
            self.exporter.csv(
                self.features.member_profiles(frame), "ai_member_features"
            ),
            self.exporter.csv(
                self.features.basket_item_matrix(frame),
                "ai_basket_item_matrix",
                index=True,
            ),
        ]
        self.logger.info("report", files=len(files))
        return files


class IngestionPipeline:
    """Load -> clean -> store."""

    def __init__(
        self,
        loader: DataLoader,
        cleaner: DataCleaner,
        writer: BasketWriter,
        reader: BasketReader,
        logger: ActivityLogger,
    ) -> None:
        self._loader, self._cleaner = loader, cleaner
        self._writer, self._reader, self._log = writer, reader, logger
        self._dispatch = CommandDispatcher()

    def run(self, reset: bool = False) -> IngestionResult:
        return self._dispatch.run(
            _RunIngestionCommand(
                loader=self._loader,
                cleaner=self._cleaner,
                writer=self._writer,
                reader=self._reader,
                logger=self._log,
                reset=reset,
            )
        )


class BasketService:
    """Create, read, update, delete and search baskets, with an audit trail."""

    def __init__(
        self, reader: BasketReader, writer: BasketWriter, logger: ActivityLogger
    ) -> None:
        self._reader, self._writer, self._log = reader, writer, logger
        self._dispatch = CommandDispatcher()

    def add(
        self, member_number: int, purchase_date: date, items: Mapping[str, int]
    ) -> Basket:
        return self._dispatch.run(
            _AddBasketCommand(
                writer=self._writer,
                logger=self._log,
                member_number=member_number,
                purchase_date=purchase_date,
                items=items,
            )
        )

    def get(self, basket_id: str) -> Basket:
        return self._dispatch.run(_GetBasketCommand(self._reader, basket_id))

    def search(self, criteria: SearchCriteria, limit: int | None = 50) -> list[Basket]:
        return self._dispatch.run(
            _SearchBasketsCommand(self._reader, self._log, criteria, limit)
        )

    def update(self, basket_id: str, items: Mapping[str, int]) -> Basket:
        return self._dispatch.run(
            _UpdateBasketCommand(self._writer, self._log, basket_id, items)
        )

    def delete(self, basket_id: str) -> None:
        self._dispatch.run(_DeleteBasketCommand(self._writer, self._log, basket_id))

    def clear_all(self) -> None:
        """Remove every basket, member and item (the schema stays)."""
        self._dispatch.run(_ClearDatabaseCommand(self._writer, self._log))


class ReportService:
    """Runs the analytics and writes the tables, charts and dashboard."""

    def __init__(
        self,
        analytics: BasketAnalytics,
        algorithms: AlgorithmService,
        features: FeatureBuilder,
        reader: BasketReader,
        visualiser: VisualisationService,
        exporter: ReportExporter,
        logger: ActivityLogger,
    ) -> None:
        self._analytics, self._algorithms, self._features = (
            analytics,
            algorithms,
            features,
        )
        self._reader, self._visualiser, self._exporter, self._log = (
            reader,
            visualiser,
            exporter,
            logger,
        )
        self._dispatch = CommandDispatcher()

    def tables(
        self,
        top_n: int = 10,
        start: date | str | None = None,
        end: date | str | None = None,
    ) -> dict:
        a = self._analytics
        if start is not None and end is not None:
            a = a.filter_date(start, end)
        return {
            f"Top {top_n} items": a.top_items(top_n),
            f"Least purchased {top_n} items": a.least_items(top_n),
            f"Top {top_n} most active members": a.most_active_members(top_n),
            "Items members buy again and again": a.repeat_items(top_n),
        }

    def generate(
        self,
        top_n: int = 10,
        start: date | str | None = None,
        end: date | str | None = None,
    ) -> list[Path]:
        """Write every output file and return their paths."""
        return self._dispatch.run(
            _GenerateReportCommand(
                analytics=self._analytics,
                algorithms=self._algorithms,
                features=self._features,
                reader=self._reader,
                visualiser=self._visualiser,
                exporter=self._exporter,
                logger=self._log,
                top_n=top_n,
                tables=self.tables(top_n, start, end),
                start=start,
                end=end,
            )
        )

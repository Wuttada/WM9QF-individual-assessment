"""Composition root: the only place that knows which concrete classes are used."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from domain.analytics.algorithms import AlgorithmService
from domain.analytics.analytics import BasketAnalytics
from domain.analytics.features import FeatureBuilder
from domain.cleaning.cleaner import BasketDataCleaner, default_steps
from domain.cleaning.loader import CsvDataLoader
from front.cli.commands import (
    AddCommand,
    DeleteCommand,
    LoadCommand,
    RecommendCommand,
    ReportCommand,
    SearchCommand,
    ShowCommand,
    SummaryCommand,
    TogetherCommand,
    UpdateCommand,
)
from front.cli.ui import UserInterface
from infrastructure.config.settings import Settings
from infrastructure.observability.activity_log import ActivityLogger
from infrastructure.persistence.database import DatabaseManager
from infrastructure.persistence.repository import SqliteBasketRepository
from infrastructure.reporting.exporter import ReportExporter
from infrastructure.reporting.visualisation import VisualisationService

from .services import BasketService, IngestionPipeline, ReportService


@dataclass(frozen=True)
class Services:
    """The wired application. Front ends (CLI, Streamlit) take what they need from here."""

    settings: Settings
    db: DatabaseManager
    analytics: BasketAnalytics
    algorithms: AlgorithmService
    baskets: BasketService
    reports: ReportService
    logger: ActivityLogger
    pipeline: Callable[[Path | IO[bytes] | None, str | None], IngestionPipeline]


def build_services(settings: Settings | None = None) -> Services:
    settings = settings or Settings()
    logger = ActivityLogger(
        settings.log_path,
        max_bytes=settings.log_max_bytes,
        backup_count=settings.log_backup_count,
    )
    db = DatabaseManager(settings.db_path)
    repo = SqliteBasketRepository(db)

    def pipeline(
        source: Path | IO[bytes] | None = None, duplicates: str | None = None
    ) -> IngestionPipeline:
        policy = duplicates or settings.duplicate_policy
        cleaner = BasketDataCleaner(default_steps(policy))
        return IngestionPipeline(
            CsvDataLoader(source or settings.csv_path), cleaner, repo, repo, logger
        )

    analytics = BasketAnalytics(db)
    algorithms = AlgorithmService(repo, settings.min_support)
    reports = ReportService(
        analytics,
        algorithms,
        FeatureBuilder(),
        repo,
        VisualisationService(settings.output_dir),
        ReportExporter(settings.output_dir),
        logger,
    )
    return Services(
        settings,
        db,
        analytics,
        algorithms,
        BasketService(repo, repo, logger),
        reports,
        logger,
        pipeline,
    )


def build_ui(settings: Settings | None = None) -> UserInterface:
    s = build_services(settings)
    commands = [
        LoadCommand(s.pipeline),
        SummaryCommand(s.analytics, s.reports),
        ReportCommand(s.reports),
        SearchCommand(s.baskets),
        ShowCommand(s.baskets),
        AddCommand(s.baskets),
        UpdateCommand(s.baskets),
        DeleteCommand(s.baskets),
        TogetherCommand(s.algorithms),
        RecommendCommand(s.algorithms),
    ]
    return UserInterface(commands, s.logger)

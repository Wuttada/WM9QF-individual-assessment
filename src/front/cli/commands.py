"""One class per CLI command (Command pattern).

The UI only knows the Command protocol, so adding a feature means adding a class
and listing it in bootstrap.py; no existing command or the UI itself is edited.
"""

import argparse
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Protocol

import pandas as pd

from application.services import BasketService, IngestionPipeline, ReportService
from domain.analytics.algorithms import AlgorithmService
from domain.analytics.analytics import BasketAnalytics
from domain.models import Basket, SearchCriteria

Output = Callable[[str], None]


class Command(Protocol):
    name: str
    help: str

    def configure(self, parser: argparse.ArgumentParser) -> None: ...
    def run(self, args: argparse.Namespace, out: Output) -> None: ...


def _date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{text}' is not a date, use YYYY-MM-DD")


def _item(text: str) -> tuple[str, int]:
    """'milk' -> ('milk', 1); 'milk=3' -> ('milk', 3)."""
    name, _, qty = text.partition("=")
    try:
        return name, int(qty) if qty else 1
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{text}': quantity must be a whole number")


def _table(df: pd.DataFrame) -> str:
    return df.to_string(index=False) if not df.empty else "(no results)"


def _basket_text(b: Basket) -> str:
    items = ", ".join(f"{n} x{q}" if q > 1 else n for n, q in sorted(b.items.items()))
    return f"{b.basket_id}  member {b.member_number}  {b.purchase_date}  [{items}]"


class LoadCommand:
    name, help = "load", "load, clean and store the CSV in the database"

    def __init__(
        self, pipeline_factory: Callable[[Path | None, str | None], IngestionPipeline]
    ) -> None:
        self._factory = pipeline_factory

    def configure(self, p: argparse.ArgumentParser) -> None:
        p.add_argument("--csv", type=Path, help="dataset path (default from settings)")
        p.add_argument(
            "--duplicates",
            choices=["quantity", "drop"],
            help="repeated member-date-item rows: merge into quantity (default) or drop",
        )
        p.add_argument("--reset", action="store_true", help="empty the database first")

    def run(self, args: argparse.Namespace, out: Output) -> None:
        result = self._factory(args.csv, args.duplicates).run(reset=args.reset)
        out("Cleaning report")
        out("\n".join(f"  {line}" for line in result.cleaning.lines()))
        s = result.database
        out(
            f"Database now holds {s.baskets} baskets, {s.line_items} line items, "
            f"{s.members} members, {s.items} items"
        )


class SummaryCommand:
    name, help = "summary", "headline statistics, top/least items, most active members"

    def __init__(self, analytics: BasketAnalytics, reports: ReportService) -> None:
        self._analytics, self._reports = analytics, reports

    def configure(self, p: argparse.ArgumentParser) -> None:
        p.add_argument("-n", type=int, default=10, help="rows per table")

    def run(self, args: argparse.Namespace, out: Output) -> None:
        overview = self._analytics.overview()
        if not overview["baskets"]:
            out("Database is empty, run 'load' first.")
            return
        out("\n".join(f"{k.replace('_', ' '):>24}: {v}" for k, v in overview.items()))
        out(
            f"{'repeat purchase rate':>24}: {self._analytics.repeat_purchase_rate():.1%}"
        )
        for heading, table in self._reports.tables(args.n).items():
            out(f"\n{heading}\n{_table(table)}")


class ReportCommand:
    name, help = (
        "report",
        "write charts, CSV/JSON/Markdown reports, HTML dashboard and AI feature tables",
    )

    def __init__(self, reports: ReportService) -> None:
        self._reports = reports

    def configure(self, p: argparse.ArgumentParser) -> None:
        p.add_argument("-n", type=int, default=10, help="rows per table / chart")

    def run(self, args: argparse.Namespace, out: Output) -> None:
        for path in self._reports.generate(args.n):
            out(f"wrote {path}")


class SearchCommand:
    name, help = "search", "find baskets by member, item and/or date range"

    def __init__(self, baskets: BasketService) -> None:
        self._baskets = baskets

    def configure(self, p: argparse.ArgumentParser) -> None:
        p.add_argument("--member", type=int)
        p.add_argument("--item", help="part of an item name")
        p.add_argument("--from", dest="start", type=_date, metavar="YYYY-MM-DD")
        p.add_argument("--to", dest="end", type=_date, metavar="YYYY-MM-DD")
        p.add_argument("--limit", type=int, default=20)

    def run(self, args: argparse.Namespace, out: Output) -> None:
        found = self._baskets.search(
            SearchCriteria(args.member, args.item, args.start, args.end), args.limit
        )
        out("\n".join(_basket_text(b) for b in found) or "(no baskets found)")


class ShowCommand:
    name, help = "show", "show one basket by id (e.g. 1808_20150721)"

    def __init__(self, baskets: BasketService) -> None:
        self._baskets = baskets

    def configure(self, p: argparse.ArgumentParser) -> None:
        p.add_argument("basket_id")

    def run(self, args: argparse.Namespace, out: Output) -> None:
        out(_basket_text(self._baskets.get(args.basket_id)))


class AddCommand:
    name, help = "add", "create a basket"

    def __init__(self, baskets: BasketService) -> None:
        self._baskets = baskets

    def configure(self, p: argparse.ArgumentParser) -> None:
        p.add_argument("--member", type=int, required=True)
        p.add_argument("--date", type=_date, required=True, metavar="YYYY-MM-DD")
        p.add_argument(
            "--item", type=_item, action="append", required=True, metavar="NAME[=QTY]"
        )

    def run(self, args: argparse.Namespace, out: Output) -> None:
        out(
            "created "
            + _basket_text(self._baskets.add(args.member, args.date, dict(args.item)))
        )


class UpdateCommand:
    name, help = "update", "replace the items of a basket"

    def __init__(self, baskets: BasketService) -> None:
        self._baskets = baskets

    def configure(self, p: argparse.ArgumentParser) -> None:
        p.add_argument("basket_id")
        p.add_argument(
            "--item", type=_item, action="append", required=True, metavar="NAME[=QTY]"
        )

    def run(self, args: argparse.Namespace, out: Output) -> None:
        self._baskets.update(args.basket_id, dict(args.item))
        out("updated " + _basket_text(self._baskets.get(args.basket_id)))


class DeleteCommand:
    name, help = "delete", "delete a basket"

    def __init__(self, baskets: BasketService) -> None:
        self._baskets = baskets

    def configure(self, p: argparse.ArgumentParser) -> None:
        p.add_argument("basket_id")

    def run(self, args: argparse.Namespace, out: Output) -> None:
        self._baskets.delete(args.basket_id)
        out(f"deleted {args.basket_id}")


class TogetherCommand:
    name, help = "together", "items most often bought in the same basket as ITEM"

    def __init__(self, algorithms: AlgorithmService) -> None:
        self._algorithms = algorithms

    def configure(self, p: argparse.ArgumentParser) -> None:
        p.add_argument("item")
        p.add_argument("-n", type=int, default=10)

    def run(self, args: argparse.Namespace, out: Output) -> None:
        rows = self._algorithms.bought_together(args.item, args.n)
        out(
            "\n".join(f"{name:<30} {count} baskets" for name, count in rows)
            or "(item not found)"
        )


class RecommendCommand:
    name, help = "recommend", "suggest items to add to a partial basket"

    def __init__(self, algorithms: AlgorithmService) -> None:
        self._algorithms = algorithms

    def configure(self, p: argparse.ArgumentParser) -> None:
        p.add_argument(
            "--item",
            action="append",
            required=True,
            help="item already in the basket (repeatable)",
        )
        p.add_argument("-n", type=int, default=5)

    def run(self, args: argparse.Namespace, out: Output) -> None:
        out(_table(self._algorithms.recommend(args.item, args.n).round(3)))

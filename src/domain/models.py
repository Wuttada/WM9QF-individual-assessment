"""Domain objects, column names and value rules shared by every layer.

A basket (transaction) is one member's purchases on one date; its identifier is
built from those two values, e.g. member 1808 on 2015-07-21 -> "1808_20150721".
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

# Column names of the cleaned, flat line-item table
MEMBER = "Member_number"
DATE = "Date"
ITEM = "itemDescription"
QTY = "quantity"
BASKET = "basket_id"


class BasketError(Exception):
    """Base class for all errors raised by the basket system."""


class DataValidationError(BasketError):
    """Input data does not have the expected shape."""


class BasketNotFoundError(BasketError):
    pass


class DuplicateBasketError(BasketError):
    pass


_WHITESPACE = re.compile(r"\s+")


def normalise_item_name(name: str) -> str:
    """Single rule for item names: trimmed, single-spaced, lower case."""
    return _WHITESPACE.sub(" ", str(name)).strip().lower()


def make_basket_id(member_number: int, purchase_date: date) -> str:
    return f"{member_number}_{purchase_date:%Y%m%d}"


@dataclass(frozen=True)
class Basket:
    """One member's purchases on one date. `items` maps item name -> quantity."""

    member_number: int
    purchase_date: date
    items: Mapping[str, int]

    def __post_init__(self) -> None:
        if not isinstance(self.member_number, int) or self.member_number <= 0:
            raise ValueError("member_number must be a positive integer")
        merged: dict[str, int] = {}
        for name, qty in self.items.items():
            clean = normalise_item_name(name)
            if not clean:
                raise ValueError("item name must not be empty")
            if not isinstance(qty, int) or qty < 1:
                raise ValueError(f"quantity for '{clean}' must be a positive integer")
            merged[clean] = merged.get(clean, 0) + qty
        if not merged:
            raise ValueError("a basket needs at least one item")
        object.__setattr__(self, "items", merged)

    @property
    def basket_id(self) -> str:
        return make_basket_id(self.member_number, self.purchase_date)

    @property
    def total_units(self) -> int:
        return sum(self.items.values())


@dataclass(frozen=True)
class SearchCriteria:
    """Every field is optional; supplied fields are combined with AND."""

    member_number: int | None = None
    item: str | None = None  # substring match on item name
    start: date | None = None
    end: date | None = None

    def __post_init__(self) -> None:
        if self.member_number is not None and (
            not isinstance(self.member_number, int) or self.member_number <= 0
        ):
            raise ValueError("member_number must be a positive integer when provided")

        if self.item is not None:
            clean_item = normalise_item_name(self.item)
            if not clean_item:
                raise ValueError("item filter must not be empty when provided")
            object.__setattr__(self, "item", clean_item)

        if self.start is not None and self.end is not None and self.start > self.end:
            raise ValueError("start date must be on or before end date")


@dataclass
class CleaningReport:
    """What the cleaning pipeline changed, so no row disappears silently."""

    rows_in: int = 0
    rows_out: int = 0
    issues: dict[str, int] = field(default_factory=dict)

    def record(self, issue: str, count: int) -> None:
        if count:
            self.issues[issue] = self.issues.get(issue, 0) + int(count)

    def lines(self) -> list[str]:
        out = [
            f"rows read: {self.rows_in}",
            f"rows kept (unique member-date-item): {self.rows_out}",
        ]
        out += [f"{issue}: {n}" for issue, n in self.issues.items()]
        return out


@dataclass(frozen=True)
class DatabaseStats:
    members: int
    items: int
    baskets: int
    line_items: int

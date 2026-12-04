"""Data cleaning as a pipeline of small, independent steps.

Each step does one job and records what it changed in the CleaningReport.
New rules are added by writing another step, not by editing existing ones.

Duplicate rows
--------------
The file has no quantity column, so a repeated (member, date, item) row can mean
either "the same line was entered twice" or "the member bought two units".
They cannot be told apart, so the policy is an explicit, swappable choice:

* MergeDuplicatesAsQuantity (default): keep the information, quantity = number
  of rows. Totals still match the source file and nothing is thrown away.
* DropDuplicates: treat repeats as data-entry errors, quantity is always 1.

Either way a basket holds each item once; item-pair analysis (support / lift)
counts baskets, so it is unaffected by the choice.
"""

import pandas as pd

from domain.interfaces import CleaningStep
from domain.models import (
    BASKET,
    DATE,
    ITEM,
    MEMBER,
    QTY,
    CleaningReport,
    normalise_item_name,
)


class DropMissingValues:
    name = "missing values"

    def __init__(self, columns: tuple[str, ...]) -> None:
        self._columns = list(columns)

    def apply(self, df: pd.DataFrame, report: CleaningReport) -> pd.DataFrame:
        text = df[self._columns].astype("string").apply(lambda c: c.str.strip())
        bad = (text.isna() | (text == "")).any(axis=1)
        report.record("rows dropped: missing/blank value", bad.sum())
        return df[~bad]


class ValidateMemberNumbers:
    name = "member numbers"

    def apply(self, df: pd.DataFrame, report: CleaningReport) -> pd.DataFrame:
        numbers = pd.to_numeric(df[MEMBER], errors="coerce")
        bad = numbers.isna() | (numbers <= 0) | (numbers % 1 != 0)
        report.record("rows dropped: invalid member number", bad.sum())
        out = df[~bad].copy()
        out[MEMBER] = numbers[~bad].astype("int64")
        return out


class ParseDates:
    name = "dates"
    _FORMAT = "%d-%m-%Y"  # the dataset is day-first

    def apply(self, df: pd.DataFrame, report: CleaningReport) -> pd.DataFrame:
        raw = df[DATE].astype("string").str.strip()
        parsed = pd.to_datetime(raw, format=self._FORMAT, errors="coerce")
        # Second chance for other day-first spellings (e.g. 5/1/2015) before giving up
        retry = parsed.isna()
        if retry.any():
            parsed[retry] = pd.to_datetime(
                raw[retry], format="mixed", dayfirst=True, errors="coerce"
            )
        bad = parsed.isna()
        report.record("rows dropped: unparseable date", bad.sum())
        out = df[~bad].copy()
        out[DATE] = parsed[~bad].dt.normalize()
        return out


class NormaliseItemNames:
    name = "item names"

    def apply(self, df: pd.DataFrame, report: CleaningReport) -> pd.DataFrame:
        original = df[ITEM].astype(str)
        cleaned = original.map(normalise_item_name)
        report.record(
            "item names normalised (case/whitespace)", (original != cleaned).sum()
        )
        out = df.copy()
        out[ITEM] = cleaned
        return out


class MergeDuplicatesAsQuantity:
    name = "duplicates (merge into quantity)"

    def apply(self, df: pd.DataFrame, report: CleaningReport) -> pd.DataFrame:
        out = (
            df.groupby([MEMBER, DATE, ITEM], as_index=False)
            .size()
            .rename(columns={"size": QTY})
        )
        report.record(
            "duplicate member-date-item rows merged into quantity", len(df) - len(out)
        )
        return out


class DropDuplicates:
    name = "duplicates (drop)"

    def apply(self, df: pd.DataFrame, report: CleaningReport) -> pd.DataFrame:
        out = df.drop_duplicates([MEMBER, DATE, ITEM]).copy()
        report.record("duplicate member-date-item rows dropped", len(df) - len(out))
        out[QTY] = 1
        return out


class AssignBasketIds:
    name = "basket ids"

    def apply(self, df: pd.DataFrame, report: CleaningReport) -> pd.DataFrame:
        out = df.copy()
        out[BASKET] = out[MEMBER].astype(str) + "_" + out[DATE].dt.strftime("%Y%m%d")
        return out


DUPLICATE_POLICIES: dict[str, type] = {
    "quantity": MergeDuplicatesAsQuantity,
    "drop": DropDuplicates,
}


def default_steps(duplicate_policy: str = "quantity") -> list[CleaningStep]:
    if duplicate_policy not in DUPLICATE_POLICIES:
        raise ValueError(
            f"unknown duplicate policy '{duplicate_policy}', use one of {sorted(DUPLICATE_POLICIES)}"
        )
    return [
        DropMissingValues((MEMBER, DATE, ITEM)),
        ValidateMemberNumbers(),
        ParseDates(),
        NormaliseItemNames(),
        DUPLICATE_POLICIES[duplicate_policy](),
        AssignBasketIds(),
    ]


class BasketDataCleaner:
    def __init__(self, steps: list[CleaningStep]) -> None:
        self._steps = steps

    def clean(self, df: pd.DataFrame) -> tuple[pd.DataFrame, CleaningReport]:
        report = CleaningReport(rows_in=len(df))
        for step in self._steps:
            df = step.apply(df, report)
        report.rows_out = len(df)
        return df.reset_index(drop=True), report

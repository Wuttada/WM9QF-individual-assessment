"""CsvDataLoader: reads the raw file and checks its shape. No cleaning here."""

from pathlib import Path
from typing import IO

import pandas as pd

from domain.models import DATE, ITEM, MEMBER, DataValidationError

REQUIRED_COLUMNS = (MEMBER, DATE, ITEM)


class CsvDataLoader:
    def __init__(self, source: Path | str | IO[bytes]) -> None:
        """`source` is a file path or an open binary file (e.g. a Streamlit upload)."""
        self._source = Path(source) if isinstance(source, (str, Path)) else source

    def load(self) -> pd.DataFrame:
        if isinstance(self._source, Path):
            if not self._source.is_file():
                raise FileNotFoundError(f"dataset not found: {self._source}")
        else:
            self._source.seek(0)
        # Everything is read as text so the cleaner, not read_csv, decides what is invalid
        try:
            df = pd.read_csv(self._source, dtype=str)
        except (
            pd.errors.ParserError,
            pd.errors.EmptyDataError,
            UnicodeDecodeError,
        ) as exc:
            raise DataValidationError(f"not a readable CSV file: {exc}") from exc
        missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            raise DataValidationError(
                f"missing required column(s): {', '.join(missing)}"
            )
        return df[list(REQUIRED_COLUMNS)]

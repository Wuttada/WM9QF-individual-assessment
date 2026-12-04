import io

import pytest

from domain.cleaning.loader import CsvDataLoader
from domain.models import DataValidationError


def test_reads_uploaded_file_object_more_than_once():
    upload = io.BytesIO(
        b"Member_number,Date,itemDescription,extra\n1,01-02-2015,milk,x\n"
    )
    loader = CsvDataLoader(upload)
    assert loader.load().shape == (1, 3)
    assert loader.load().shape == (1, 3)


def test_missing_columns_and_unreadable_files_are_validation_errors():
    with pytest.raises(DataValidationError):
        CsvDataLoader(io.BytesIO(b"a,b\n1,2\n")).load()
    with pytest.raises(DataValidationError):
        CsvDataLoader(io.BytesIO(b"")).load()


def test_missing_path():
    with pytest.raises(FileNotFoundError):
        CsvDataLoader("does-not-exist.csv").load()


def test_extra_columns_are_ignored():
    upload = io.BytesIO(
        b"Member_number,Date,itemDescription,extra\n1,01-02-2015,milk,x\n"
    )
    loader = CsvDataLoader(upload)
    df = loader.load()
    assert "extra" not in df.columns

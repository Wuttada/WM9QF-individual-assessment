import io
import unittest
from datetime import date

import pandas as pd

from domain.analytics.algorithms import AlgorithmService, InvertedIndex, top_k
from domain.analytics.analytics import BasketAnalytics
from domain.cleaning.cleaner import BasketDataCleaner, default_steps
from infrastructure.persistence.database import DatabaseManager
from domain.analytics.lift import lift_analysis
from domain.cleaning.loader import CsvDataLoader
from domain.models import (
    BASKET, Basket, BasketNotFoundError, DataValidationError, DuplicateBasketError, SearchCriteria)
from infrastructure.persistence.repository import SqliteBasketRepository

RAW = pd.DataFrame({
    "Member_number": ["1", "1", "1", "2", "x", "3", "4"],
    "Date": ["01-02-2015", "01-02-2015", "01-02-2015", "02-02-2015", "01-02-2015", "not a date", "03-02-2015"],
    "itemDescription": ["Milk ", "milk", "bread", "milk", "bread", "bread", None],
})


def clean(policy="quantity"):
    return BasketDataCleaner(default_steps(policy)).clean(RAW)


class LoaderTests(unittest.TestCase):
    def test_reads_uploaded_file_object_more_than_once(self):
        upload = io.BytesIO(b"Member_number,Date,itemDescription,extra\n1,01-02-2015,milk,x\n")
        loader = CsvDataLoader(upload)
        self.assertEqual(loader.load().shape, (1, 3))
        self.assertEqual(loader.load().shape, (1, 3))  # re-read after a Streamlit rerun

    def test_missing_columns_and_unreadable_files_are_validation_errors(self):
        with self.assertRaises(DataValidationError):
            CsvDataLoader(io.BytesIO(b"a,b\n1,2\n")).load()
        with self.assertRaises(DataValidationError):
            CsvDataLoader(io.BytesIO(b"")).load()

    def test_missing_path(self):
        with self.assertRaises(FileNotFoundError):
            CsvDataLoader("does-not-exist.csv").load()


class CleanerTests(unittest.TestCase):
    def test_issues_are_dropped_and_reported(self):
        df, report = clean()
        self.assertEqual(report.rows_in, 7)
        self.assertEqual(report.issues["rows dropped: missing/blank value"], 1)
        self.assertEqual(report.issues["rows dropped: invalid member number"], 1)
        self.assertEqual(report.issues["rows dropped: unparseable date"], 1)
        self.assertEqual(len(df), 3)

    def test_duplicates_merge_into_quantity(self):
        df, _ = clean("quantity")
        row = df[(df.Member_number == 1) & (df.itemDescription == "milk")].iloc[0]
        self.assertEqual(row.quantity, 2)
        self.assertEqual(row.basket_id, "1_20150201")

    def test_duplicates_can_be_dropped(self):
        df, _ = clean("drop")
        self.assertTrue((df.quantity == 1).all())

    def test_unknown_policy(self):
        with self.assertRaises(ValueError):
            default_steps("nope")


class RepoTestCase(unittest.TestCase):
    def setUp(self):
        self.db = DatabaseManager()
        self.repo = SqliteBasketRepository(self.db)
        self.repo.import_frame(clean()[0])

    def tearDown(self):
        self.db.close()


class RepositoryTests(RepoTestCase):
    def test_import_is_idempotent(self):
        before = self.repo.stats()
        self.repo.import_frame(clean()[0])
        self.assertEqual(self.repo.stats(), before)
        self.assertEqual((before.baskets, before.line_items, before.items), (2, 3, 2))

    def test_crud_round_trip(self):
        basket = Basket(9, date(2015, 3, 1), {"Eggs ": 2})
        self.repo.add(basket)
        self.assertEqual(self.repo.get("9_20150301").items, {"eggs": 2})
        with self.assertRaises(DuplicateBasketError):
            self.repo.add(basket)
        self.repo.update("9_20150301", {"tea": 1})
        self.assertEqual(self.repo.get("9_20150301").items, {"tea": 1})
        self.assertTrue(self.repo.delete("9_20150301"))
        self.assertIsNone(self.repo.get("9_20150301"))
        self.assertFalse(self.repo.delete("9_20150301"))

    def test_update_missing_basket(self):
        with self.assertRaises(BasketNotFoundError):
            self.repo.update("nope", {"tea": 1})

    def test_search_returns_whole_basket(self):
        found = self.repo.search(SearchCriteria(item="BREAD"))
        self.assertEqual([b.basket_id for b in found], ["1_20150201"])
        self.assertEqual(set(found[0].items), {"milk", "bread"})
        self.assertEqual(len(self.repo.search(SearchCriteria(start=date(2015, 2, 2)))), 1)
        self.assertEqual(len(self.repo.search(SearchCriteria(member_number=1), limit=1)), 1)

    def test_rejects_invalid_baskets(self):
        with self.assertRaises(ValueError):
            Basket(1, date(2015, 1, 1), {})
        with self.assertRaises(ValueError):
            Basket(1, date(2015, 1, 1), {"milk": 0})

    def test_search_items_with_slash(self):
        # TO FIX!
        found = self.repo.search(SearchCriteria(item="rolls/buns"))
        self.assertEqual(len(found), 1)


class AnalyticsTests(RepoTestCase):
    def test_overview_and_rankings(self):
        a = BasketAnalytics(self.db)
        o = a.overview()
        self.assertEqual((o["baskets"], o["unique_members"], o["unique_items"], o["total_records"]), (2, 2, 2, 4))
        self.assertEqual(a.top_items(1).iloc[0]["item"], "milk")
        self.assertEqual(a.least_items(1).iloc[0]["item"], "bread")
        self.assertEqual(a.most_active_members(1).iloc[0].member_number, 1)


class AlgorithmTests(RepoTestCase):
    def test_inverted_index(self):
        index = InvertedIndex(self.repo.to_frame())
        self.assertEqual(index.count(["milk", "bread"]), 1)
        self.assertEqual(index.count(["milk"]), 2)
        self.assertEqual(index.count(["unknown"]), 0)
        self.assertEqual(index.co_occurring("milk"), [("bread", 1)])

    def test_top_k_is_deterministic(self):
        from collections import Counter
        self.assertEqual(top_k(Counter({"b": 2, "a": 2, "c": 1}), 2), [("a", 2), ("b", 2)])

    def test_recommend_uses_rules(self):
        rows = [(f"{i}_20150101", i, "2015-01-01", item, 1)
                for i in range(1, 7) for item in (["a", "b"] if i <= 4 else ["a"] if i == 5 else ["c"])]
        frame = pd.DataFrame(rows, columns=[BASKET, "Member_number", "Date", "itemDescription", "quantity"])

        class Reader:
            def to_frame(self):
                return frame

        recs = AlgorithmService(Reader(), min_support=0.1).recommend(["a"])
        self.assertEqual(recs.item.tolist(), ["b"])

    def test_lift_analysis_matches_known_values(self):
        frame = pd.DataFrame(
            [
                ("b1", "a"),
                ("b1", "b"),
                ("b2", "a"),
                ("b2", "b"),
                ("b3", "a"),
                ("b4", "b"),
                ("b5", "c"),
            ],
            columns=[BASKET, "itemDescription"],
        )

        rules = lift_analysis(frame, min_support=0.1, max_len=2, basket_cols=(BASKET,))
        ab = rules[(rules.antecedent == ("a",)) & (rules.consequent == ("b",))].iloc[0]

        self.assertAlmostEqual(ab.support, 2 / 5)
        self.assertAlmostEqual(ab.antecedent_support, 3 / 5)
        self.assertAlmostEqual(ab.consequent_support, 3 / 5)
        self.assertAlmostEqual(ab.confidence, 2 / 3)
        self.assertAlmostEqual(ab.lift, (2 / 5) / ((3 / 5) * (3 / 5)))


if __name__ == "__main__":
    unittest.main()

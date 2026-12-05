"""BasketAnalytics: descriptive statistics computed in SQL.

Every method returns a DataFrame (or a dict of scalars) and does no printing,
plotting or file output; presentation is someone else's job.
"""

from datetime import date

import pandas as pd

from domain.interfaces import QueryRunner


class DateFilteredBasketAnalytics:
    def __init__(self, db: QueryRunner, start: str, end: str) -> None:
        self._db = db
        self._start = start
        self._end = end

    def top_items(self, n: int = 10) -> pd.DataFrame:
        return self._db.query_df(
            """SELECT i.name AS item, SUM(bi.quantity) AS units, COUNT(*) AS baskets
               FROM baskets b
               JOIN basket_items bi ON bi.basket_id = b.basket_id
               JOIN items i ON i.item_id = bi.item_id
               WHERE b.purchase_date BETWEEN ? AND ?
               GROUP BY i.item_id
               ORDER BY units DESC, i.name
               LIMIT ?""",
            (self._start, self._end, n),
        )

    def least_items(self, n: int = 10) -> pd.DataFrame:
        return self._db.query_df(
            """SELECT i.name AS item, SUM(bi.quantity) AS units, COUNT(*) AS baskets
               FROM baskets b
               JOIN basket_items bi ON bi.basket_id = b.basket_id
               JOIN items i ON i.item_id = bi.item_id
               WHERE b.purchase_date BETWEEN ? AND ?
               GROUP BY i.item_id
               ORDER BY units ASC, i.name
               LIMIT ?""",
            (self._start, self._end, n),
        )

    def most_active_members(self, n: int = 10) -> pd.DataFrame:
        return self._db.query_df(
            """SELECT b.member_number,
                      COUNT(DISTINCT b.basket_id) AS baskets,
                      SUM(bi.quantity) AS units,
                      COUNT(DISTINCT bi.item_id) AS distinct_items
               FROM baskets b
               JOIN basket_items bi ON bi.basket_id = b.basket_id
               WHERE b.purchase_date BETWEEN ? AND ?
               GROUP BY b.member_number
               ORDER BY baskets DESC, units DESC, b.member_number
               LIMIT ?""",
            (self._start, self._end, n),
        )

    def baskets_per_month(self) -> pd.DataFrame:
        return self._db.query_df(
            """SELECT substr(purchase_date, 1, 7) AS month, COUNT(*) AS baskets
               FROM baskets
               WHERE purchase_date BETWEEN ? AND ?
               GROUP BY month
               ORDER BY month""",
            (self._start, self._end),
        )

    def baskets_per_weekday(self) -> pd.DataFrame:
        return self._db.query_df(
            """SELECT CAST(strftime('%w', purchase_date) AS INTEGER) AS weekday_no,
                      CASE strftime('%w', purchase_date)
                        WHEN '0' THEN 'Sun' WHEN '1' THEN 'Mon' WHEN '2' THEN 'Tue'
                        WHEN '3' THEN 'Wed' WHEN '4' THEN 'Thu' WHEN '5' THEN 'Fri' ELSE 'Sat' END AS weekday,
                      COUNT(*) AS baskets
               FROM baskets
               WHERE purchase_date BETWEEN ? AND ?
               GROUP BY weekday_no
               ORDER BY weekday_no""",
            (self._start, self._end),
        )

    def basket_size_distribution(self) -> pd.DataFrame:
        return self._db.query_df(
            """SELECT n_items, COUNT(*) AS baskets
               FROM (
                   SELECT COUNT(*) AS n_items
                   FROM basket_items bi
                   JOIN baskets b ON b.basket_id = bi.basket_id
                   WHERE b.purchase_date BETWEEN ? AND ?
                   GROUP BY bi.basket_id
               )
               GROUP BY n_items
               ORDER BY n_items""",
            (self._start, self._end),
        )

    def repeat_items(self, n: int = 10, min_buyers: int = 20) -> pd.DataFrame:
        return self._db.query_df(
            """SELECT item, COUNT(*) AS buyers, ROUND(AVG(dates > 1), 3) AS repeat_share
               FROM (
                   SELECT i.name AS item, b.member_number, COUNT(*) AS dates
                   FROM basket_items bi
                   JOIN baskets b ON b.basket_id = bi.basket_id
                   JOIN items i ON i.item_id = bi.item_id
                   WHERE b.purchase_date BETWEEN ? AND ?
                   GROUP BY i.item_id, b.member_number
               )
               GROUP BY item
               HAVING buyers >= ?
               ORDER BY repeat_share DESC, buyers DESC, item
               LIMIT ?""",
            (self._start, self._end, min_buyers, n),
        )


class BasketAnalytics:
    def __init__(self, db: QueryRunner) -> None:
        self._db = db

    def overview(self) -> dict[str, object]:
        row = (
            self._db.query_df(
                """SELECT COUNT(*)                          AS line_items,
                      COALESCE(SUM(bi.quantity), 0)     AS total_records,
                      COUNT(DISTINCT b.member_number)   AS unique_members,
                      COUNT(DISTINCT bi.item_id)        AS unique_items,
                      COUNT(DISTINCT b.basket_id)       AS baskets,
                      MIN(b.purchase_date)              AS first_date,
                      MAX(b.purchase_date)              AS last_date
               FROM basket_items bi JOIN baskets b ON b.basket_id = bi.basket_id"""
            )
            .iloc[0]
            .to_dict()
        )
        baskets, members = row["baskets"], row["unique_members"]
        row["avg_units_per_basket"] = (
            round(row["total_records"] / baskets, 2) if baskets else 0
        )
        row["avg_baskets_per_member"] = round(baskets / members, 2) if members else 0
        return {k: (v.item() if hasattr(v, "item") else v) for k, v in row.items()}

    def _item_ranking(self, order: str, n: int) -> pd.DataFrame:
        return self._db.query_df(
            f"""SELECT i.name AS item, SUM(bi.quantity) AS units, COUNT(*) AS baskets
                FROM basket_items bi JOIN items i ON i.item_id = bi.item_id
                GROUP BY i.item_id ORDER BY units {order}, i.name LIMIT ?""",
            (n,),
        )

    def _filter_date(self, start: str, end: str) -> pd.DataFrame:
        return self._db.query_df(
            "SELECT * FROM baskets WHERE purchase_date BETWEEN ? AND ?",
            (start, end),
        )

    def filter_date(
        self, start: date | str, end: date | str
    ) -> DateFilteredBasketAnalytics:
        return DateFilteredBasketAnalytics(self._db, str(start), str(end))

    def top_items(self, n: int = 10) -> pd.DataFrame:
        return self._item_ranking("DESC", n)

    def least_items(self, n: int = 10) -> pd.DataFrame:
        return self._item_ranking("ASC", n)

    def item_names(self) -> list[str]:
        return self._db.query_df("SELECT name FROM items ORDER BY name")[
            "name"
        ].tolist()

    def member_numbers(self) -> list[int]:
        return self._db.query_df(
            "SELECT member_number FROM members ORDER BY member_number"
        )["member_number"].tolist()

    def member_profiles(self) -> pd.DataFrame:
        return self._db.query_df(
            """WITH member_base AS (
                   SELECT b.member_number,
                          COUNT(DISTINCT b.basket_id) AS baskets,
                          SUM(bi.quantity) AS units,
                          COUNT(DISTINCT bi.item_id) AS distinct_items,
                          MIN(b.purchase_date) AS first_purchase,
                          MAX(b.purchase_date) AS last_purchase
                   FROM baskets b
                   JOIN basket_items bi ON bi.basket_id = b.basket_id
                   GROUP BY b.member_number
               ),
               last_day AS (
                   SELECT MAX(purchase_date) AS max_purchase_date FROM baskets
               )
               SELECT mb.member_number,
                      mb.baskets,
                      mb.units,
                      mb.distinct_items,
                      mb.first_purchase,
                      mb.last_purchase,
                      ROUND(1.0 * mb.units / mb.baskets, 2) AS avg_units_per_basket,
                      CAST(julianday(ld.max_purchase_date) - julianday(mb.last_purchase) AS INTEGER) AS days_since_last_purchase,
                      (
                          SELECT i2.name
                          FROM baskets b2
                          JOIN basket_items bi2 ON bi2.basket_id = b2.basket_id
                          JOIN items i2 ON i2.item_id = bi2.item_id
                          WHERE b2.member_number = mb.member_number
                          GROUP BY i2.item_id
                          ORDER BY SUM(bi2.quantity) DESC, i2.name
                          LIMIT 1
                      ) AS favourite_item
               FROM member_base mb
               CROSS JOIN last_day ld
               ORDER BY mb.member_number"""
        )

    def member_profile(self, member_number: int) -> dict[str, object] | None:
        row = self._db.query_df(
            """WITH member_base AS (
                   SELECT b.member_number,
                          COUNT(DISTINCT b.basket_id) AS baskets,
                          SUM(bi.quantity) AS units,
                          COUNT(DISTINCT bi.item_id) AS distinct_items,
                          MIN(b.purchase_date) AS first_purchase,
                          MAX(b.purchase_date) AS last_purchase
                   FROM baskets b
                   JOIN basket_items bi ON bi.basket_id = b.basket_id
                   WHERE b.member_number = ?
                   GROUP BY b.member_number
               ),
               last_day AS (
                   SELECT MAX(purchase_date) AS max_purchase_date FROM baskets
               )
               SELECT mb.member_number,
                      mb.baskets,
                      mb.units,
                      mb.distinct_items,
                      mb.first_purchase,
                      mb.last_purchase,
                      ROUND(1.0 * mb.units / mb.baskets, 2) AS avg_units_per_basket,
                      CAST(julianday(ld.max_purchase_date) - julianday(mb.last_purchase) AS INTEGER) AS days_since_last_purchase,
                      (
                          SELECT i2.name
                          FROM baskets b2
                          JOIN basket_items bi2 ON bi2.basket_id = b2.basket_id
                          JOIN items i2 ON i2.item_id = bi2.item_id
                          WHERE b2.member_number = mb.member_number
                          GROUP BY i2.item_id
                          ORDER BY SUM(bi2.quantity) DESC, i2.name
                          LIMIT 1
                      ) AS favourite_item
               FROM member_base mb
               CROSS JOIN last_day ld""",
            (member_number,),
        )
        if row.empty:
            return None
        data = row.iloc[0].to_dict()
        return {k: (v.item() if hasattr(v, "item") else v) for k, v in data.items()}

    def member_transactions(self, member_number: int) -> pd.DataFrame:
        """Line-item transactions for a member, newest basket first."""
        return self._db.query_df(
            """SELECT b.purchase_date, b.basket_id, i.name AS item, bi.quantity
               FROM baskets b
               JOIN basket_items bi ON bi.basket_id = b.basket_id
               JOIN items i ON i.item_id = bi.item_id
               WHERE b.member_number = ?
               ORDER BY b.purchase_date DESC, b.basket_id DESC, i.name""",
            (member_number,),
        )

    def favourite_item(self, member_number: int) -> str | None:
        profile = self.member_profile(member_number)
        if profile is None:
            return None
        value = profile.get("favourite_item")
        return None if value is None else str(value)

    def purchases_per_member(self) -> pd.DataFrame:
        """Baskets, units and distinct items for every member, most active first."""
        return self._db.query_df(
            """SELECT b.member_number, COUNT(DISTINCT b.basket_id) AS baskets,
                      SUM(bi.quantity) AS units, COUNT(DISTINCT bi.item_id) AS distinct_items
               FROM baskets b JOIN basket_items bi ON bi.basket_id = b.basket_id
               GROUP BY b.member_number ORDER BY baskets DESC, units DESC, b.member_number"""
        )

    def most_active_members(self, n: int = 10) -> pd.DataFrame:
        return self.purchases_per_member().head(n)

    def baskets_per_month(self) -> pd.DataFrame:
        return self._db.query_df(
            """SELECT substr(purchase_date, 1, 7) AS month, COUNT(*) AS baskets
               FROM baskets GROUP BY month ORDER BY month"""
        )

    def baskets_per_weekday(self) -> pd.DataFrame:
        return self._db.query_df(
            """SELECT CAST(strftime('%w', purchase_date) AS INTEGER) AS weekday_no,
                      CASE strftime('%w', purchase_date)
                        WHEN '0' THEN 'Sun' WHEN '1' THEN 'Mon' WHEN '2' THEN 'Tue'
                        WHEN '3' THEN 'Wed' WHEN '4' THEN 'Thu' WHEN '5' THEN 'Fri' ELSE 'Sat' END AS weekday,
                      COUNT(*) AS baskets
               FROM baskets GROUP BY weekday_no ORDER BY weekday_no"""
        )

    def basket_size_distribution(self) -> pd.DataFrame:
        """How many baskets contain 1, 2, 3 ... distinct items."""
        return self._db.query_df(
            """SELECT n_items, COUNT(*) AS baskets FROM (
                   SELECT COUNT(*) AS n_items FROM basket_items GROUP BY basket_id)
               GROUP BY n_items ORDER BY n_items"""
        )

    def repeat_purchase_rate(self) -> float:
        """Share of members who shopped on more than one date."""
        row = self._db.query_df(
            """SELECT AVG(baskets > 1) AS rate FROM (
                   SELECT COUNT(*) AS baskets FROM baskets GROUP BY member_number)"""
        ).iloc[0]
        return float(row["rate"] or 0)

    def repeat_items(self, n: int = 10, min_buyers: int = 20) -> pd.DataFrame:
        """Items members come back to: share of their buyers who bought them on 2+ dates."""
        return self._db.query_df(
            """SELECT item, COUNT(*) AS buyers, ROUND(AVG(dates > 1), 3) AS repeat_share FROM (
                   SELECT i.name AS item, b.member_number, COUNT(*) AS dates
                   FROM basket_items bi
                   JOIN baskets b ON b.basket_id = bi.basket_id
                   JOIN items i ON i.item_id = bi.item_id
                   GROUP BY i.item_id, b.member_number)
               GROUP BY item HAVING buyers >= ?
               ORDER BY repeat_share DESC, buyers DESC, item LIMIT ?""",
            (min_buyers, n),
        )

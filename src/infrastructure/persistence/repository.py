"""SqliteBasketRepository: all CRUD, search and import SQL for baskets."""

from collections.abc import Mapping
from datetime import date

import pandas as pd

from domain.models import (
    BASKET,
    DATE,
    ITEM,
    MEMBER,
    QTY,
    Basket,
    BasketNotFoundError,
    DatabaseStats,
    DuplicateBasketError,
    SearchCriteria,
    normalise_item_name,
)
from infrastructure.persistence.database import DatabaseManager

_BASKET_ROWS = """
SELECT b.basket_id, b.member_number, b.purchase_date, i.name, bi.quantity
FROM baskets b
JOIN basket_items bi ON bi.basket_id = b.basket_id
JOIN items i ON i.item_id = bi.item_id
"""


class SqliteBasketRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    # ---- Create -------------------------------------------------------
    def add(self, basket: Basket) -> None:
        if self.get(basket.basket_id) is not None:
            raise DuplicateBasketError(f"basket {basket.basket_id} already exists")
        with self._db.transaction() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO members VALUES (?)", (basket.member_number,)
            )
            conn.execute(
                "INSERT INTO baskets VALUES (?, ?, ?)",
                (
                    basket.basket_id,
                    basket.member_number,
                    basket.purchase_date.isoformat(),
                ),
            )
            self._write_items(conn, basket.basket_id, basket.items)

    def import_frame(self, df: pd.DataFrame) -> None:
        """Bulk-load a cleaned frame. Re-importing the same data is harmless."""
        with self._db.transaction() as conn:
            conn.executemany(
                "INSERT OR IGNORE INTO members VALUES (?)",
                [(m,) for m in df[MEMBER].unique().tolist()],
            )
            ids = self._ensure_items(conn, df[ITEM].unique().tolist())
            baskets = df.drop_duplicates(BASKET)
            conn.executemany(
                "INSERT OR IGNORE INTO baskets VALUES (?, ?, ?)",
                zip(
                    baskets[BASKET].tolist(),
                    baskets[MEMBER].tolist(),
                    baskets[DATE].dt.strftime("%Y-%m-%d").tolist(),
                ),
            )
            conn.executemany(
                "INSERT OR REPLACE INTO basket_items VALUES (?, ?, ?)",
                zip(df[BASKET].tolist(), (ids[i] for i in df[ITEM]), df[QTY].tolist()),
            )

    # ---- Read ---------------------------------------------------------
    def get(self, basket_id: str) -> Basket | None:
        rows = self._db.query(_BASKET_ROWS + " WHERE b.basket_id = ?", (basket_id,))
        baskets = self._to_baskets(rows)
        return baskets[0] if baskets else None

    def search(
        self, criteria: SearchCriteria, limit: int | None = None
    ) -> list[Basket]:
        """Baskets matching every supplied criterion, oldest first.

        An item filter selects the baskets; the returned baskets still list all their items.
        """
        where, params = [], []
        if criteria.member_number is not None:
            where.append("b2.member_number = ?")
            params.append(criteria.member_number)
        if criteria.item:
            where.append("i2.name LIKE ?")
            params.append(f"%{normalise_item_name(criteria.item)}%")
        if criteria.start:
            where.append("b2.purchase_date >= ?")
            params.append(criteria.start.isoformat())
        if criteria.end:
            where.append("b2.purchase_date <= ?")
            params.append(criteria.end.isoformat())
        clause = f"WHERE {' AND '.join(where)}" if where else ""
        limit_sql = " LIMIT ?" if limit else ""
        if limit:
            params.append(limit)
        sql = f"""{_BASKET_ROWS}
            WHERE b.basket_id IN (
                SELECT b2.basket_id FROM baskets b2
                JOIN basket_items bi2 ON bi2.basket_id = b2.basket_id
                JOIN items i2 ON i2.item_id = bi2.item_id
                {clause}
                GROUP BY b2.basket_id ORDER BY b2.purchase_date, b2.basket_id{limit_sql})
            ORDER BY b.purchase_date, b.basket_id"""
        return self._to_baskets(self._db.query(sql, tuple(params)))

    def to_frame(self) -> pd.DataFrame:
        """Flat line-item table (one row per basket and item) for analytics."""
        df = self._db.query_df(
            f"""SELECT b.basket_id AS {BASKET}, b.member_number AS {MEMBER},
                       b.purchase_date AS {DATE}, i.name AS {ITEM}, bi.quantity AS {QTY}
                FROM baskets b
                JOIN basket_items bi ON bi.basket_id = b.basket_id
                JOIN items i ON i.item_id = bi.item_id"""
        )
        df[DATE] = pd.to_datetime(df[DATE])
        return df

    def stats(self) -> DatabaseStats:
        counts = [
            self._db.query(f"SELECT COUNT(*) FROM {t}")[0][0]
            for t in ("members", "items", "baskets", "basket_items")
        ]
        return DatabaseStats(*counts)

    # ---- Update / Delete ----------------------------------------------
    def update(self, basket_id: str, items: Mapping[str, int]) -> Basket:
        """Replace a basket's items. Member and date identify a basket, so they cannot change."""
        current = self.get(basket_id)
        if current is None:
            raise BasketNotFoundError(f"basket {basket_id} not found")
        updated = Basket(
            current.member_number, current.purchase_date, items
        )  # validates
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM basket_items WHERE basket_id = ?", (basket_id,))
            self._write_items(conn, basket_id, updated.items)
        return updated

    def delete(self, basket_id: str) -> bool:
        with self._db.transaction() as conn:
            return (
                conn.execute(
                    "DELETE FROM baskets WHERE basket_id = ?", (basket_id,)
                ).rowcount
                > 0
            )

    def clear(self) -> None:
        with self._db.transaction() as conn:
            for table in ("basket_items", "baskets", "items", "members"):
                conn.execute(f"DELETE FROM {table}")

    # ---- helpers ------------------------------------------------------
    @staticmethod
    def _ensure_items(conn, names: list[str]) -> dict[str, int]:
        conn.executemany(
            "INSERT OR IGNORE INTO items(name) VALUES (?)", [(n,) for n in names]
        )
        return {
            r["name"]: r["item_id"]
            for r in conn.execute("SELECT item_id, name FROM items")
        }

    def _write_items(self, conn, basket_id: str, items: Mapping[str, int]) -> None:
        ids = self._ensure_items(conn, list(items))
        conn.executemany(
            "INSERT INTO basket_items VALUES (?, ?, ?)",
            [(basket_id, ids[name], qty) for name, qty in items.items()],
        )

    @staticmethod
    def _to_baskets(rows) -> list[Basket]:
        grouped: dict[str, tuple[int, date, dict[str, int]]] = {}
        for r in rows:
            _, _, items = grouped.setdefault(
                r["basket_id"],
                (r["member_number"], date.fromisoformat(r["purchase_date"]), {}),
            )
            items[r["name"]] = r["quantity"]
        return [Basket(m, d, items) for m, d, items in grouped.values()]

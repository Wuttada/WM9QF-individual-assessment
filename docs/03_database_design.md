# 03 Database Design

SQLite, single file `data/basket.db` (git-ignored). The canonical schema lives in
`src/infrastructure/persistence/database.py` (`SCHEMA`) and is created with
`CREATE TABLE IF NOT EXISTS` every time `DatabaseManager` opens the database. A compatibility shim
remains at `src/basket/database.py`. Keep this document and `SCHEMA` identical; any schema change must also update
`01_requirements.md` (section 5 business rules) and the repository/tests.

`DatabaseManager` API surface used by the rest of the system:

* `transaction()` - write transaction context manager (commit/rollback)
* `query()` - row-oriented SQL reads (`sqlite3.Row`)
* `query_df()` - DataFrame SQL reads
* `query_readonly_df()` - read-only SQL DataFrame reads for user-entered SQL (`mode=ro` for file DBs)
* `close()` - connection cleanup

## 1. Conceptual model

A **member** makes **baskets** (one per purchase date). A basket contains **items** with a quantity.
Basket and item are many-to-many, resolved by `basket_items`.

```mermaid
erDiagram
    members ||--o{ baskets : "makes"
    baskets ||--|{ basket_items : "contains"
    items   ||--o{ basket_items : "appears in"

    members {
        INTEGER member_number PK
    }
    items {
        INTEGER item_id PK "AUTOINCREMENT"
        TEXT name UK "normalised"
    }
    baskets {
        TEXT basket_id PK "member_YYYYMMDD"
        INTEGER member_number FK
        TEXT purchase_date "YYYY-MM-DD"
    }
    basket_items {
        TEXT basket_id PK, FK
        INTEGER item_id PK, FK
        INTEGER quantity "greater than 0"
    }
```

## 2. Tables

### `members`
| Column | Type | Constraints |
|---|---|---|
| `member_number` | INTEGER | PRIMARY KEY |

### `items`
| Column | Type | Constraints |
|---|---|---|
| `item_id` | INTEGER | PRIMARY KEY AUTOINCREMENT |
| `name` | TEXT | NOT NULL, UNIQUE. Stored normalised (trimmed, single-spaced, lower case) |

### `baskets`
| Column | Type | Constraints |
|---|---|---|
| `basket_id` | TEXT | PRIMARY KEY. Format `<member_number>_<YYYYMMDD>`, e.g. `1808_20150721` |
| `member_number` | INTEGER | NOT NULL, FK -> `members(member_number)` ON DELETE CASCADE |
| `purchase_date` | TEXT | NOT NULL, CHECK matches `YYYY-MM-DD` (GLOB). ISO text sorts and compares correctly |
| | | UNIQUE (`member_number`, `purchase_date`) |

### `basket_items`
| Column | Type | Constraints |
|---|---|---|
| `basket_id` | TEXT | NOT NULL, FK -> `baskets(basket_id)` ON DELETE CASCADE |
| `item_id` | INTEGER | NOT NULL, FK -> `items(item_id)` (no cascade: an item in use cannot be deleted) |
| `quantity` | INTEGER | NOT NULL, CHECK `quantity > 0` |
| | | PRIMARY KEY (`basket_id`, `item_id`) |

## 3. Indexes

| Index | Columns | Serves |
|---|---|---|
| (implicit) `baskets` PK | `basket_id` | get/update/delete by id |
| (implicit) `baskets` UNIQUE | `member_number, purchase_date` | duplicate-basket guarantee, member+date lookup |
| (implicit) `items` UNIQUE | `name` | item lookup and `INSERT OR IGNORE` |
| (implicit) `basket_items` PK | `basket_id, item_id` | items of a basket |
| `idx_baskets_member` | `baskets(member_number)` | search by member, per-member analytics |
| `idx_baskets_date` | `baskets(purchase_date)` | date range search, monthly and weekday stats |
| `idx_basket_items_item` | `basket_items(item_id)` | search by item, item rankings |

Note: item search uses `name LIKE '%text%'`, a substring match that cannot use an index; it scans the
small `items` table (~170 rows) and then uses `idx_basket_items_item`.

## 4. Normalisation

Third normal form. Item names are stored once (`items`); a member has no attributes beyond its key, so
`members` exists only to anchor the foreign key and list members; `basket_id` is derived from member and
date, but kept as the primary key for convenient lookup. The `UNIQUE(member_number, purchase_date)`
constraint keeps the derived key consistent with its parts. `basket_items` has no non-key attribute other than `quantity`.

## 5. Integrity rules

| Rule | Enforced by |
|---|---|
| One basket per member and date | UNIQUE constraint and primary key; `add` also checks first and raises `DuplicateBasketError` |
| Valid date text | CHECK on `purchase_date` |
| Positive quantity | CHECK on `quantity`; `Basket` validation |
| Every basket belongs to a member; every line refers to a real basket and item | Foreign keys (`PRAGMA foreign_keys = ON` on the main writable connection) |
| Deleting a basket removes its lines | `ON DELETE CASCADE` on `basket_items.basket_id` |
| Deleting a member removes their baskets | `ON DELETE CASCADE` on `baskets.member_number` (no feature deletes a single member today) |
| Each item once per basket | PRIMARY KEY (`basket_id`, `item_id`) |
| Atomic writes | `DatabaseManager.transaction()` (commit or rollback) |

Orphans: deleting a basket or clearing does not remove members or items left without baskets. `clear()` deletes
in order `basket_items`, `baskets`, `items`, `members`; `items.item_id` AUTOINCREMENT counters are not reset.

## 6. Data lifecycle

| Operation | SQL behaviour (`SqliteBasketRepository`) |
|---|---|
| Bulk import | One transaction: `INSERT OR IGNORE` members, items and baskets; `INSERT OR REPLACE` `basket_items`. Re-importing the same data is a no-op; importing changed quantities overwrites them. Lines that exist in the database but not in the new file are **not** removed (use reset to replace everything). |
| Add basket | Check for existing id, then insert member (ignore), basket and lines, in one transaction. |
| Update basket | Delete the basket's lines and insert the new ones (member and date unchanged). |
| Delete basket | `DELETE FROM baskets` (lines cascade). |
| Clear | Delete all rows from the four tables; schema stays. |
| Schema change | No migration mechanism. Bump the schema by editing `SCHEMA` and recreating the file (`load --reset` re-fills it from the CSV, but manual edits are lost). |

## 7. Query catalogue

| Purpose | Where | Shape |
|---|---|---|
| Get basket | `repository.get` | Join `baskets`, `basket_items`, `items` filtered by `basket_id` |
| Search | `repository.search` | Subquery selects `basket_id`s matching member, `items.name LIKE`, date bounds, `GROUP BY`, ordered by date, optional `LIMIT`; outer query returns all lines of those baskets |
| Flat frame | `repository.to_frame` | Same three-table join, one row per line item; feeds association analysis and features |
| Counts | `repository.stats` | `COUNT(*)` of each table |
| Overview | `analytics.overview` | Aggregates over `basket_items` join `baskets` |
| Item rankings | `analytics._item_ranking` | `SUM(quantity)` and basket count per item, ordered by units then name |
| Per member | `analytics.purchases_per_member` | Baskets, units, distinct items per member |
| Time series | `baskets_per_month`, `baskets_per_weekday` | `substr(purchase_date,1,7)`; `strftime('%w', ...)` |
| Basket size | `basket_size_distribution` | Distinct items per basket, then count of baskets per size |
| Repeat | `repeat_purchase_rate`, `repeat_items` | Members with more than one basket; per item and member, number of dates |

Definitions: **units** = `SUM(quantity)`; a basket's **size** = number of distinct items (rows in
`basket_items`), not units.

## 8. Mapping from the source CSV

| CSV column | Cleaning | Stored in |
|---|---|---|
| `Member_number` | must be a positive whole number | `members.member_number`, `baskets.member_number` |
| `Date` (dd-mm-yyyy) | parsed day-first, stored ISO `YYYY-MM-DD` | `baskets.purchase_date` |
| `itemDescription` | trimmed, single-spaced, lower case | `items.name` |
| (derived) | basket id from member and date | `baskets.basket_id` |
| (derived) | count of duplicate rows (policy `quantity`) or 1 (policy `drop`) | `basket_items.quantity` |

Current sample database (as of this document): 14,964 baskets and 38,008 line items in `data/basket.db`.

## 9. Security and operations

* User-written SQL on the SQL query page runs through `query_readonly_df()`: for file DBs it opens a separate connection with `mode=ro`, and for `:memory:` tests it uses the existing in-memory connection via `query_df()`.
* Main connection behavior: `sqlite3.Row` row factory, `PRAGMA foreign_keys = ON`, and `check_same_thread=False` for Streamlit thread model.
* All application SQL uses bound parameters.
* Backup: copy `data/basket.db` while the app is idle. The database is reproducible from the CSV with `load --reset` (manual baskets would be lost).
* Concurrency: single connection shared with `check_same_thread=False`; SQLite default journal mode. Not intended for concurrent writers.
* Tests use `:memory:` databases.

# 01 Requirements

Status: baseline, derived from the implemented system. This is the **source of truth for features**:
any feature change must comply with it, and must update this document (and the architecture and
database docs if they are affected) in the same change. See `CLAUDE.md`.

## 1. Purpose and scope

A Python prototype that ingests a supermarket purchase CSV, cleans and validates it, stores it in a
relational SQLite database, lets a user manage (CRUD and search) baskets, and produces analytics,
charts, a dashboard and AI-ready tables. It has two front ends over one shared core: a command line
and a Streamlit web app.

**In scope:** CSV ingestion, cleaning, storage, basket CRUD and search, descriptive analytics, item
association analysis (support, confidence, lift), recommendations, report export, read-only SQL console,
activity logging.

**Out of scope:** role-based permissions, pricing or revenue data (the dataset has none), real-time
data feeds, deployment or hosting, running ML models (only model-ready tables are produced).

Known gap: the original assessment brief was only partly available (it was cut off after "most active
members and number of purchases per member"). Requirements beyond that point are unverified against the brief.

## 2. Users and data

| Actor | Needs |
|---|---|
| Analyst / store manager | Load data, see headline statistics and trends, find item associations, export reports. |
| Data steward | Correct, add and remove baskets; see what cleaning changed. |
| Authorised staff user | Sign in before using the web app and review activity events in the audit log page. |
| Data scientist | Model-ready feature tables; ad-hoc SQL. |

**Input file** (`data/Supermarket_dataset_PAI.csv`, ~38k rows): columns `Member_number` (integer),
`Date` (day-first `dd-mm-yyyy`), `itemDescription` (text). One row is one item purchased. There is no
quantity or price column.

**Domain terms**

* **Basket** = one member's purchases on one date. Identifier `<Member_number>_<YYYYMMDD>`, e.g. `1808_20150721`.
* **Line item** = one item within a basket, with a quantity.
* **Quantity** = number of source rows for the same member, date and item (default policy).

## 3. Functional requirements

Priority: **M** must, **S** should.

### 3.1 Ingestion and cleaning

| ID | Requirement | Pri |
|---|---|---|
| FR-01 | Load a CSV from a file path (CLI, default from settings) or an uploaded file object (web). | M |
| FR-02 | Reject files that are unreadable or lack `Member_number`, `Date` or `itemDescription` with a clear error; a missing path is reported as "dataset not found". | M |
| FR-03 | Read all values as text, so the cleaner and not the CSV parser decides what is invalid. | M |
| FR-04 | Drop rows with a missing or blank member, date or item. | M |
| FR-05 | Drop rows whose member number is not a positive whole number. | M |
| FR-06 | Parse dates as day-first (`dd-mm-yyyy`, with a fallback to other day-first spellings); drop unparseable rows. | M |
| FR-07 | Normalise item names: trim, collapse whitespace, lower-case. One rule is shared by loading, search and manual entry. | M |
| FR-08 | Handle repeated (member, date, item) rows by a selectable policy: `quantity` (default, merge into quantity so totals match the file) or `drop` (treat as entry errors, quantity 1). | M |
| FR-09 | Assign each row a basket id from member and date. | M |
| FR-10 | Produce a cleaning report (rows read, rows kept, count per issue) so no row is lost silently. Shown in CLI and web. | M |
| FR-11 | Ingestion is idempotent: re-loading the same data creates no duplicates. | M |
| FR-12 | Ingestion can replace the existing data (`--reset` / "Replace existing data") or add to it. | M |
| FR-13 | New cleaning rules and duplicate policies must be addable without editing existing steps. | S |

### 3.2 Basket management (CRUD and search)

| ID | Requirement | Pri |
|---|---|---|
| FR-20 | **Create** a basket from member number, date and one or more items with quantities. Creating a basket whose id already exists fails with a duplicate error. A new member is created implicitly. | M |
| FR-21 | **Read** one basket by id; an unknown id is a not-found error. | M |
| FR-22 | **Search** by member number, item (substring match on the normalised name), and date range (inclusive). Supplied criteria are combined with AND; all are optional. Results are oldest first and capped by a limit. A matching basket is returned with **all** its items, not only the matching one. | M |
| FR-23 | **Update** replaces a basket's items. Member and date identify a basket and cannot be changed (add a new basket instead). | M |
| FR-24 | **Delete** a basket by id; an unknown id is a not-found error. The web app requires an explicit confirmation. | M |
| FR-25 | **Clear** the whole database (baskets, members, items; the schema stays). The web app requires a confirmation dialog. | M |
| FR-26 | Validation: member number is a positive integer; item names are non-empty after normalisation; quantities are positive integers; a basket has at least one item. Duplicate names in one basket are merged by summing. | M |
| FR-27 | Writes are atomic: a failing change leaves no partial data. | M |

### 3.3 Analytics

| ID | Requirement | Pri |
|---|---|---|
| FR-30 | Overview: line items, total records (units), unique members, unique items, baskets, first and last date, average units per basket, average baskets per member. | M |
| FR-31 | Top N and least purchased N items, by units, ties broken alphabetically. | M |
| FR-32 | Purchases per member (baskets, units, distinct items) and the top N most active members. | M |
| FR-33 | Baskets per month and baskets per weekday. | S |
| FR-34 | Basket size distribution (baskets by number of distinct items). | S |
| FR-35 | Repeat purchase rate: share of members who shopped on more than one date. | S |
| FR-36 | Repeat items: items whose buyers (at least 20 by default) bought them again on a later date, ranked by repeat share. | S |
| FR-37 | Analytics are computed in SQL on the stored data and return plain tables; they do no printing, plotting or file output. | M |

### 3.4 Association analysis and recommendation ("AI-ready")

| ID | Requirement | Pri |
|---|---|---|
| FR-40 | Association rules between items with support, confidence and lift. Support is counted in baskets. Rules below the minimum support (default 0.001) are dropped; result sorted by lift. | M |
| FR-41 | "Bought together": the items most often in the same basket as a given item, with basket counts, ties broken alphabetically. | M |
| FR-42 | Recommend items for a partial basket: rank by lift, then confidence; exclude items already in the basket. | S |
| FR-43 | Feature table `ai_basket_item_matrix`: one row per basket, one column per item, 1 if present. | S |
| FR-44 | Feature table `ai_member_features`: per member baskets, units, distinct items, first and last purchase, average units per basket, days since last purchase, favourite item. | S |
| FR-45 | Item association network from pair rules: generated as static PNG and interactive HTML by report tooling, and shown interactively on the web **Item insights** page (with empty-state guidance when no graph is available). | S |

### 3.5 Reporting and export

| ID | Requirement | Pri |
|---|---|---|
| FR-50 | One action writes to `output/`: six PNG charts (top items, baskets per month, per weekday, basket size, shopping trips per member, strongest lift pairs), `dashboard.html`, `report.md`, `overview.json`, `purchases_per_member.csv`, `ai_member_features.csv`, `ai_basket_item_matrix.csv`. | M |
| FR-51 | Report generation on an empty database fails with the message to load data first. | M |
| FR-52 | The HTML dashboard is a single page with KPI tiles, charts and tables; user-derived text is HTML-escaped. | M |
| FR-53 | Charts render headless (no display) and keep no global plotting state. | M |

### 3.6 Command line

| ID | Requirement | Pri |
|---|---|---|
| FR-60 | Commands: `load`, `summary`, `report`, `search`, `show`, `add`, `update`, `delete`, `together`, `recommend`, plus interactive `shell`. `-h` works on every command. | M |
| FR-61 | Dates are `YYYY-MM-DD`; items are `NAME[=QTY]`, repeatable. | M |
| FR-62 | Domain errors print `error: <message>` and return exit code 1 instead of a traceback. | M |
| FR-63 | A new CLI command is added by a new command class and registration in the composition root, without editing the UI or other commands. | S |

### 3.7 Web app (Streamlit)

| ID | Requirement | Pri |
|---|---|---|
| FR-70 | **Upload data** page: choose a CSV or the bundled sample, choose the duplicate policy and replace/add mode, preview the first rows, show the cleaning report and resulting counts; clear the database with confirmation. | M |
| FR-71 | **Dashboard** page: KPI metrics, top and least items, baskets per month, per weekday, basket size, most active members, repeat items; adjustable Top N (5 to 30). | M |
| FR-72 | **Baskets** page: tabs for **Search**, **Add**, and **Edit or delete**. Search supports optional member/item pickers, date range, and max-results limit (1-1000). Add uses an existing member picker, purchase date, and an editable item/quantity table with an **Allow new item names** toggle. Edit/delete is member-scoped, then date-selected, supports item-table edits, and requires explicit delete confirmation. | M |
| FR-73 | **Item insights** page: item pairs by lift with adjustable minimum support, recommendations for chosen items, items bought with a chosen item, an in-page association network visual, and application of the selected global date range. | S |
| FR-74 | **Reports** page: generate reports, download the generated files, view the charts. | M |
| FR-75 | **SQL query** page: run user-written SQL read-only, show the result, download it as CSV. | S |
| FR-76 | Pages other than Upload and SQL show a hint instead of an error when the database is empty. | M |
| FR-77 | The web layer only calls the `basket` package and holds no business logic. | M |
| FR-78 | **Staff authentication**: all web pages require sign-in via credentials in `.streamlit/secrets.toml` (`[staff_credentials]`), and logout ends the current session. | M |
| FR-79 | **Audit log** page: display recent structured activity events from `logs/activity.log` in read-only form, plus the raw file content. | S |

### 3.8 Logging

| ID | Requirement | Pri |
|---|---|---|
| FR-80 | Record actions in `logs/activity.log` with timestamp, level, action and details: ingest, add, update, delete, clear, search, report, login success/failure, web upload/update/delete actions, and command errors. | M |

## 4. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-01 | **Runtime:** Python 3.12 or newer; dependencies managed with `uv`. Libraries: pandas, matplotlib, mlxtend, networkx, plotly, streamlit; SQLite from the standard library. |
| NFR-02 | **Design:** SOLID. One class per job, narrow protocols, dependencies wired only in `bootstrap.py`. Extension by adding classes. |
| NFR-03 | **Integrity:** foreign keys on; primary, unique and check constraints enforce the rules in the database design doc, not only in code. |
| NFR-04 | **Safety:** user SQL runs on a read-only connection and cannot change data; all other SQL is parameterised; HTML output is escaped. |
| NFR-05 | **Performance:** loading and reporting on the sample dataset (about 15k baskets, 38k line items) completes in seconds on a laptop. Item search and pair counting use indexes and an inverted index and never scan every basket per query. |
| NFR-06 | **Determinism:** rankings have stable tie-breaks; the network layout uses a fixed seed. |
| NFR-07 | **Testability:** services accept in-memory databases; the test suite (`unittest`) needs no files or network. |
| NFR-08 | **Portability:** single-file database, no server. Single-user prototype; one shared connection serves all Streamlit sessions. |
| NFR-09 | **Accessibility:** web charts and tables carry alt text. |
| NFR-10 | **Observability:** nothing is dropped or altered without a count in the cleaning report or an entry in the log. |

## 5. Business rules

1. A basket is unique per (member, date).
2. A basket lists each distinct item once, with a quantity of at least 1.
3. Item names are stored in normalised form (trimmed, single-spaced, lower case).
4. Association statistics count baskets, not units, so the duplicate policy does not affect them.
5. Lift above 1 means a pair is bought together more than chance, 1 independent, below 1 substitutes.
6. Deleting a basket removes its line items. Members and items stay, even if no basket refers to them.

## 6. Defaults and configuration (`basket.settings.Settings`)

| Setting | Default |
|---|---|
| `csv_path` | `data/Supermarket_dataset_PAI.csv` |
| `db_path` | `data/basket.db` |
| `output_dir` | `output/` |
| `log_path` | `logs/activity.log` |
| `duplicate_policy` | `quantity` |
| `min_support` | `0.001` |

## 7. Acceptance and traceability

Automated tests: `uv run pytest -q`.

| Area | Requirements | Test coverage |
|---|---|---|
| Loader | FR-01 to FR-03 | `tests/test_loader.py` |
| Cleaner | FR-04 to FR-10, FR-13 | `tests/test_cleaner.py` |
| Repository | FR-11, FR-20 to FR-27 | `tests/test_repo.py` |
| Analytics | FR-30 to FR-36 | `tests/test_analytics.py` |
| Algorithms | FR-40 to FR-42 | `tests/test_algorithms.py` |
| Logging | FR-80 | `tests/test_activity_log.py` |
| Streamlit web pages, FR-70 to FR-79 | | **manual smoke test in `docs/04_streamlit_smoke_test.md`** |

## 8. Change policy

1. Check the change against this document before coding. If it conflicts, update the requirement first (or stop and ask).
2. Give new behaviour a new requirement id; never reuse ids. Mark removed requirements as "Withdrawn", do not delete the row.
3. In the same change, update `02_architechture.md` (components, flows) and `03_database_design.md` (schema, queries) where affected, and the README if commands or paths change.
4. Add or update tests and the traceability table in section 7.

## 9. Open questions and known inconsistencies

* The unavailable part of the brief may add requirements.
* Canonical Streamlit entry is `src/front/web/main.py`; `src/app/main.py` is kept as a compatibility wrapper.
* `notebooks/supermarket.ipynb` imports `src.wm9qf_assessment.lift`, which no longer exists (the module is `basket.lift`).
* `basket.lift.load_transactions` is used only by the standalone scripts and bypasses the cleaning pipeline.

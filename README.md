# Supermarket Basket Data Management & Analytics

Python prototype that loads the supermarket basket CSV, cleans and validates it, stores it in a
relational SQLite database, supports CRUD and search, and produces analytics, charts, a dashboard
and AI-ready tables.

Canonical code layout is layered under:

* `src/front/` (CLI + Streamlit pages)
* `src/application/` (composition root + use-case services)
* `src/domain/` (business rules and analytics logic)
* `src/infrastructure/` (persistence, reporting, config, logging)

## Live demo

Public Streamlit app: <https://wm9qf-basket-analytics.streamlit.app/>


## Local Run

Web app (upload a CSV, then explore, edit, report and query):

```bash
uv run streamlit run src/front/web/main.py
```

Before opening the app, configure authorised web users in `.streamlit/secrets.toml`:

```toml
[admin_credentials]
alice = "your-strong-password"

[user_credentials]
bob = "another-password"
```

`admin` users can access upload/export, CRUD pages, analytics pages and the **Audit log** page.
`user` users can access upload/export, CRUD pages and analytics pages, but cannot access **Audit log**.

Audit events are written to `logs/activity.log`, including `login_success`,
`login_failed`, `web_upload`, `web_upload_failed`, `web_update_basket`
and `web_delete_basket`.
You can inspect recent events from the Streamlit **Audit log** page.

Command line:

```bash
uv run python -m front.cli load --reset                     # load + clean + store (data/basket.db)
uv run python -m front.cli summary                          # headline stats in the terminal
uv run python -m front.cli report                           # charts, dashboard, CSV/JSON/MD -> output/
uv run python -m front.cli shell                            # interactive prompt
uv run pytest -q                                             # tests
```

`python -m front.cli` is the canonical CLI entry point.

Other commands: `search --member 1808 --item milk --from 2015-01-01 --to 2015-06-30`,
`show ID`, `add --member 9 --date 2015-12-31 --item "milk=2" --item yogurt`, `update ID --item ...`,
`delete ID`, `together ITEM`, `recommend --item "whole milk" --item yogurt`. Use `-h` on any command.
Activity is logged to `logs/activity.log`. Open `output/dashboard.html` for the dashboard.

## Data decisions

* **Basket id** = `<Member_number>_<YYYYMMDD>` (e.g. `1808_20150721`): one member's purchases on one date.
* **Cleaning** (each step reports what it changed): missing/blank values, invalid member numbers,
  unparseable day-first dates, item names normalised (trim, collapse spaces, lower-case; 823 names fixed).
* **Duplicate rows** (759 in the source): there is no quantity column, so a repeated
  member-date-item row could be a double entry or two units bought. Default: **merge into `quantity`**
  so no information is lost and totals match the file; `--duplicates drop` treats them as errors instead.
  A basket lists each item once, so item-pair analysis (support/lift) is unaffected.
* **Schema**: `members`, `items`, `baskets`, `basket_items` (3NF) with primary/foreign keys, a unique
  `(member, date)` constraint and indexes on member, date and item. Re-running `load` is idempotent.

## Design (SOLID)

Design-pattern policy and GoF module map: `docs/02_architecture.md` (section "12. Pattern policy (from now on)").

| Principle | Where |
|---|---|
| Single responsibility | One class per job: `CsvDataLoader`, `BasketDataCleaner`, `DatabaseManager` (connection and schema), `SqliteBasketRepository` (SQL CRUD), `BasketAnalytics` (SQL stats), `AlgorithmService`, `FeatureBuilder`, `VisualisationService`, `ReportExporter`, `ActivityLogger`, `UserInterface`. |
| Open/closed | New cleaning rule = new `CleaningStep`; new duplicate policy = new class in `DUPLICATE_POLICIES`; new CLI feature = new `Command` class listed in `bootstrap.py`. No existing code is edited. |
| Liskov | Any `CleaningStep`, duplicate policy or `Command` is interchangeable behind its protocol. |
| Interface segregation | Narrow protocols in `interfaces.py` (`BasketReader`, `BasketWriter`, `DataLoader`, `QueryRunner`...); reports only need a reader, ingestion only a writer. |
| Dependency inversion | Services and the UI depend on protocols; `bootstrap.build_ui` is the only place that wires concrete classes. |

## Algorithms and data structures

* `InvertedIndex` (item -> set of baskets): co-occurrence counts via set intersection, rarest item first.
* `heapq.nsmallest` for deterministic top-k.
* Association rules (support, confidence, lift) from `lift.py`, powered by `mlxtend` (Apriori + association rules).
* `recommend` ranks items to add to a partial basket by lift, then confidence.
* AI-ready outputs: `ai_basket_item_matrix.csv` (one-hot) and `ai_member_features.csv`
  (activity, variety, recency, favourite item).

## Not covered

The canonical Streamlit app in
`src/front/web/` only calls application services (wired by `application.bootstrap.build_services`)
and holds no business logic.

## Manual QA

Use `docs/04_streamlit_smoke_test.md` after Streamlit UI or analytics changes.

## Bug-fix notes

Search validation and normalisation fix (via `SearchCriteria` in `src/domain/models.py`):

* See `docs/05_bugfix_notes.md` for discovered bugs, root causes, fix details and regression coverage.

## Insights UX highlights

The Insights page (`src/front/web/pages/insights.py`) now includes:

* clearer helper text in each section
* sticky control selections (`min_support`, selected basket items, selected item)
* KPI strip for pair rules, participating items and top lift
* robust empty-state messaging for tables/charts/network visualisation

## Baskets UX highlights

The Baskets page (`src/front/web/pages/baskets.py`) now includes:

* three focused tabs: **Search**, **Add**, and **Edit or delete**
* search controls for optional member, item, date range and capped result size
* add/edit item tables with validated quantity input (positive whole numbers)
* **Allow new item names** toggle that switches item entry between free text and existing-item selection
* guarded deletion with an explicit **Confirm delete** checkbox before the delete action is enabled

## Insights UX roadmap (Phase 2)

Current status for the Insights page:

* ✅ added an "Advanced metrics and lift guide" expander for first-time users
* ✅ added helper-level render-state tests for empty items, pair-rules and network states
* ✅ added lift interpretation guidance in-page with clear threshold language
* ✅ reviewed chart/table `alt` text and section copy for consistent accessibility wording

Phase acceptance checks:

* `uv run ruff check src/front/web/insights_helpers.py src/front/web/pages/insights.py tests/test_insights_logic.py`
* `uv run pytest -q tests/test_insights_logic.py`
* `uv run pytest -q`
* complete the Insights flow in `docs/04_streamlit_smoke_test.md`

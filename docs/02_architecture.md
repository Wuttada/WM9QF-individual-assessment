# 02 Architecture

Companion to `01_requirements.md` (what) and `03_database_design.md` (data). This document describes
how the system is built. Keep it in sync with the code whenever features change.

## 1. Overview

A layered Python application with two thin front ends (CLI and Streamlit web app) over one shared
service layer. SQLite is the only store. All concrete wiring happens in one composition root:
`src/application/bootstrap.py`.

```mermaid
flowchart TB
    subgraph FE[Front ends]
        CLI["CLI: src/front/cli/*"]
        WEB["Streamlit: src/front/web/*"]
    end
    BOOT[application/bootstrap.py - composition root]
    subgraph APP[Application services - application/services.py]
        ING[IngestionPipeline]
        BS[BasketService]
        RS[ReportService]
    end
    subgraph DOM[Domain]
        LOAD[CsvDataLoader]
        CLEAN[BasketDataCleaner + steps]
        AN[BasketAnalytics]
        ALG[AlgorithmService + InvertedIndex]
        LIFT[lift.py]
        FEAT[FeatureBuilder]
    end
    subgraph INF[Infrastructure]
        REPO[SqliteBasketRepository]
        DB[DatabaseManager]
        VIS[VisualisationService]
        EXP[ReportExporter]
        LOG[ActivityLogger]
        SQLITE[(data/basket.db)]
    end
    OUT[/output/: PNG, HTML, CSV, JSON, MD/]

    CLI --> BOOT
    WEB --> BOOT
    BOOT -. builds .-> APP
    ING --> LOAD --> CLEAN
    ING --> REPO
    BS --> REPO
    RS --> AN & ALG & FEAT & VIS & EXP
    RS --> REPO
    ALG --> LIFT
    ALG --> REPO
    AN --> DB
    REPO --> DB --> SQLITE
    APP --> LOG
    VIS --> OUT
    EXP --> OUT
```

Current code uses canonical package paths directly; no compatibility wrapper packages are present.

## 2. Repository layout

```text
data/Supermarket_dataset_PAI.csv   bundled sample dataset
data/basket.db                     SQLite database (git-ignored, created at run time)
src/front/                         canonical UI/front-end package
src/application/                   canonical use-case services + composition root
src/domain/                        canonical business logic and analytics
src/infrastructure/                canonical adapters (db/reporting/config/logging)
tests/test_basket_system.py        unittest suite
notebooks/                         exploration (not part of product runtime)
output/, logs/                     generated at run time (git-ignored)
docs/                              these documents
```

## 3. Components by layer

### 3.1 Front layer (`src/front/`)

| Module | Responsibility |
|---|---|
| `front/cli/__main__.py` | CLI entrypoint and process exit behavior. |
| `front/cli/commands.py` | Command objects (`configure` + `run`) for each CLI action. |
| `front/cli/ui.py` | Argument parsing, command dispatch, shell loop, error-to-exit-code mapping. |
| `front/web/main.py` | Streamlit page registration and navigation. |
| `front/web/app_context.py` | Cached service wiring access (`get_services`) and shared UI helpers. |
| `front/web/pages/*.py` | Thin page controllers that call services only (no business logic). |

### 3.2 Application layer (`src/application/`)

| Module | Responsibility |
|---|---|
| `application/bootstrap.py` | Composition root. Wires concrete classes and exposes `build_services()` / `build_ui()`. |
| `application/services.py` | Use-case services: facades that dispatch explicit command objects for ingestion, basket CRUD/search, and reporting workflows. |

### 3.3 Domain layer (`src/domain/`)

| Module | Responsibility |
|---|---|
| `domain/models.py` | Domain entities, value objects, error types, normalization helpers, id derivation. |
| `domain/interfaces.py` | Narrow protocols (`DataLoader`, `DataCleaner`, `BasketReader`, `BasketWriter`, `QueryRunner`, ...). |
| `domain/cleaning/loader.py` | CSV ingestion into raw validated DataFrame (columns/presence checks). |
| `domain/cleaning/cleaner.py` | Ordered cleaning pipeline and duplicate policies; emits `CleaningReport`. |
| `domain/analytics/analytics.py` | SQL-backed descriptive analytics API. |
| `domain/analytics/algorithms.py` | Association insights, recommendations, co-occurrence structures. |
| `domain/analytics/lift.py` | Support/confidence/lift computations through `mlxtend`. |
| `domain/analytics/features.py` | Feature engineering for AI-ready outputs. |

### 3.4 Infrastructure layer (`src/infrastructure/`)

| Module | Responsibility |
|---|---|
| `infrastructure/persistence/database.py` | `DatabaseManager` + `SCHEMA`: connection lifecycle, `transaction()`, `query()`, `query_df()`, `query_readonly_df()`, `close()`. |
| `infrastructure/persistence/repository.py` | SQL CRUD/search + dataframe extraction over basket schema. |
| `infrastructure/reporting/visualisation.py` | Chart generation as headless matplotlib figures/images. |
| `infrastructure/reporting/exporter.py` | CSV/JSON/Markdown/HTML dashboard artifact writing. |
| `infrastructure/observability/activity_log.py` | Structured activity logging adapter. |
| `infrastructure/config/settings.py` | Runtime paths and defaults (`Settings` dataclass). |

## 4. Front ends

### CLI

Runtime path: `python -m front.cli` (canonical) -> `src/front/cli/__main__.py` ->
`application.bootstrap.build_ui()`.

Packaged script path: `wm9qf-assessment` -> `front.cli.__main__:main` (see `pyproject.toml`).

### Streamlit app

Canonical entry: `src/front/web/main.py`.

Run from the project root:

```bash
uv run streamlit run src/front/web/main.py
```

## 5. Key flows

### 5.1 Ingestion

Front end -> `IngestionPipeline` -> `CsvDataLoader` -> `BasketDataCleaner` -> optional `clear()` ->
`import_frame()` in one transaction -> `IngestionResult(report, stats)`.

### 5.2 Basket CRUD/search

Front end -> `BasketService` (validation + logging) -> repository methods -> SQLite.
Search performs one basket-id filter query and then hydrates full basket lines.

### 5.3 Reports/insights

`ReportService.generate(top_n)` combines SQL analytics, association rules, feature tables, charts, and
exported artifacts; returns written paths for CLI/web download display.

For interactive insights, `src/front/web/pages/insights.py` orchestrates algorithm calls for pair rules,
recommendations, co-purchase bars, and an in-page association network visual, all filtered by the selected
global date range and guarded by explicit empty-state messaging.

## 6. Design principles (SOLID mapping)

| Principle | Where |
|---|---|
| Single responsibility | Layered split keeps each module focused on one concern. |
| Open/closed | New cleaning steps/policies/commands are added as new classes and registrations. |
| Liskov | Protocol-based substitutions across cleaning steps, duplicate policies, and commands. |
| Interface segregation | Small protocols in `domain/interfaces.py`; consumers depend on only what they need. |
| Dependency inversion | Front/application code depends on abstractions; only composition root names concretes. |

Dependency direction for use-case calls is:

`front -> application -> domain/infrastructure`.

No reverse imports from domain/infrastructure into front. One intentional composition-root exception exists:
`application/bootstrap.py` imports front-end command classes to build the CLI `UserInterface`.

## 7. Cross-cutting concerns

* **Validation:** domain model validation + cleaning pipeline + database constraints.
* **Transactions:** all writes go through `DatabaseManager.transaction()` (commit on success, rollback on exception).
* **Errors:** `BasketError` hierarchy surfaced consistently across CLI and web.
* **Logging:** service-level activity logging to `logs/activity.log`.
* **Authentication:** Streamlit pages are gated by staff sign-in (`front/web/auth.py`) using `st.secrets` credentials.
* **Read-only SQL page:** `DatabaseManager.query_readonly_df()` uses SQLite URI `mode=ro` on file DBs; `:memory:` falls back to `query_df()`.

## 8. Runtime configuration

`Settings` currently provides paths/defaults for:

* source CSV path
* SQLite DB path
* output directory
* log path
* duplicate policy
* minimum support threshold

## 9. Testing and validation

Primary automated suite:

```bash
uv run pytest -q
```

High-value manual smoke checks after structural changes:

* `uv run python -m front.cli summary`
* `uv run streamlit run src/front/web/main.py`
* verify login -> upload -> dashboard -> reports -> audit log -> SQL query page path

## 10. Known limitations

* The unavailable/cropped part of the original brief may contain additional requirements.
* `notebooks/supermarket.ipynb` still references historical import paths and is not part of runtime.
* Association-rule performance scales with basket cardinality and selected support threshold.

## 11. Architectural decisions to keep

1. Keep one composition root in `application/bootstrap.py`.
2. Keep front-end modules thin (orchestration only).
3. Keep domain logic independent of Streamlit and CLI parsing.
4. Keep infrastructure as adapters and not use-case owners.

## 12. Pattern policy (from now on)

### 12.1 Scope

Use GoF patterns only where they simplify extension or isolate volatility.
Do not force a pattern into simple modules.

### 12.2 Default stance

* Prefer straightforward functions/classes first.
* Introduce a pattern when at least one of these is true:
  * there are 2+ interchangeable behaviors,
  * object creation/wiring is repeated and drifting,
  * an external API/storage/framework needs a stable adapter boundary.

### 12.3 Allowed pattern set in this codebase

* **Creational:** Builder, Factory Method, Abstract Factory (composition root only).
* **Structural:** Facade, Adapter.
* **Behavioral:** Strategy, Command, Chain of Responsibility.

### 12.4 Compact GoF module map (canonical paths)

| Canonical module | GoF pattern(s) | Why (compact) |
|---|---|---|
| `src/application/bootstrap.py` | Abstract Factory + Builder (closest fit) | Centralized creation/wiring of consistent service family. |
| `src/application/services.py` | Facade + Command | Stable use-case API where each operation is executed by an explicit command object. |
| `src/front/cli/commands.py` | Command | One user action per command object. |
| `src/front/cli/ui.py` | Command (Invoker) | Parses input and dispatches command execution. |
| `src/front/web/main.py` | Facade | Consolidates page registration/navigation startup. |
| `src/front/web/auth.py` | Facade + Adapter (closest fit) | Centralizes login/logout orchestration and adapts `st.secrets` + session state to app-level auth checks. |
| `src/front/web/pages/upload.py` | Command (closest fit) | User-triggered actions dispatch to service calls. |
| `src/front/web/pages/baskets.py` | Command (closest fit) | UI actions map to basket service operations. |
| `src/front/web/pages/dashboard.py` | Facade | Presentation adapter over analytics outputs. |
| `src/front/web/pages/insights.py` | Facade | Presentation adapter over algorithm outputs. |
| `src/front/web/pages/reports.py` | Facade | Presentation adapter over report generation/downloads. |
| `src/front/web/pages/audit_log.py` | Facade | Read-only presentation adapter over structured activity log events. |
| `src/front/web/pages/sql_query.py` | Facade | Presentation adapter over read-only SQL execution. |
| `src/domain/interfaces.py` | Strategy (contracts) | Protocol contracts enable interchangeable implementations. |
| `src/domain/cleaning/cleaner.py` | Chain of Responsibility + Strategy | Ordered pipeline with pluggable duplicate policy behavior. |
| `src/domain/cleaning/loader.py` | Adapter | Normalizes input source into validated DataFrame. |
| `src/domain/analytics/analytics.py` | Facade | Single read API over multiple SQL queries. |
| `src/domain/analytics/algorithms.py` | Strategy (closest fit) | Interchangeable recommendation/association computations. |
| `src/infrastructure/persistence/database.py` | Facade | Single access point for schema, transaction, and query methods. |
| `src/infrastructure/persistence/repository.py` | Adapter + Facade | Maps relational records to domain concepts; hides SQL details. |
| `src/infrastructure/reporting/exporter.py` | Builder (closest fit) | Builds multi-format report artifacts from domain data. |
| `src/infrastructure/reporting/visualisation.py` | Factory Method (small-scale) | Internal figure creation helper used by chart methods. |
| `src/infrastructure/observability/activity_log.py` | Adapter | Adapts stdlib logging to domain activity semantics. |
| `src/domain/models.py` | — | Data model/value object module; no explicit GoF pattern needed. |
| `src/domain/analytics/features.py` | — | Deterministic data transformation utilities. |
| `src/domain/analytics/lift.py` | — | Standalone algorithm utility module. |
| `src/infrastructure/config/settings.py` | — | Immutable configuration holder. |

Notes:

* `closest fit` labels are pragmatic mappings, not strict textbook implementations.

## 13. Migration status and shim policy

### 13.1 Status

Refactor to layered packages is complete for runtime code:

* `src/front/`, `src/application/`, `src/domain/`, `src/infrastructure/` are canonical.
* No compatibility wrapper packages (`src/basket/`, `src/app/`) are present in this repository state.

### 13.2 Import-path policy

1. Prefer canonical imports in all new code and docs.
2. If temporary wrappers are reintroduced in future, keep them thin (`from new.path import *` or entrypoint proxy only).
3. Do not add new business logic to any compatibility module.
4. Remove temporary wrappers only after explicit approval and downstream usage review.

### 13.3 Validation checklist

* `uv run python -m unittest discover -s tests`
* `uv run python -m front.cli summary`
* `uv run streamlit run src/front/web/main.py`
* Docs and code paths remain aligned

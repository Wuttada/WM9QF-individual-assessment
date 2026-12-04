# Bug-fix notes

Shared log of discovered bugs, root causes, fixes, and regression coverage.

## Quick index

- Search filtering (`SearchCriteria`) → Search criteria validation and normalisation
- SQL readonly policy (`query_readonly_df`) → Readonly query guardrails for search/reporting
- Observability logging (`activity_log`) → Activity logging resilience and structure
- Insights UI state handling (`insights_helpers`) → Insights empty-state and filter-feedback UX

## Entry template

- **Area:**
- **Symptom:**
- **Root cause:**
- **Fix:**
- **Regression tests:**
- **Date:**

---

## Search criteria validation and normalisation

- **Area:** Search filtering (`SearchCriteria` in `src/domain/models.py`)
- **Symptom:** Search accepted inconsistent or invalid criteria (e.g., empty item filters, inverted date ranges), which could produce confusing empty results.
- **Root cause:** `SearchCriteria` was previously a passive data container with no invariant checks.
- **Fix:** Added `SearchCriteria.__post_init__` validation/normalisation:
  - enforce positive `member_number` when provided
  - normalise `item` via `normalise_item_name`
  - reject empty item filters
  - reject `start > end`
- **Regression tests:** `tests/test_models.py` (`test_search_criteria_*`)
- **Date:** 2026-12-04

---

## Readonly query guardrails for search/reporting

- **Area:** Readonly SQL access (`query_readonly_df` in `src/infrastructure/persistence/database.py`)
- **Symptom:** Free-form query execution could allow non-readonly statements or multi-statement payloads, and in-memory mode could silently bypass strict readonly connection assumptions.
- **Root cause:** Missing explicit validation of SQL intent (readonly-only policy) before executing provided query text.
- **Fix:** Added `_validate_readonly_query` and strict guards to:
  - reject empty queries
  - reject multiple statements
  - allow only `SELECT` or `WITH ... SELECT` queries
  - deny risky keywords (DDL/DML/transaction/control statements)
  - require file-backed SQLite DB for readonly URI mode (reject in-memory fallback)
- **Regression tests:** `tests/test_database_readonly.py`
- **Date:** 2026-12-04

---

## Activity logging resilience and structure

- **Area:** Observability logging (`src/infrastructure/observability/activity_log.py`)
- **Symptom:** Log files could grow without rotation and records were harder to query/aggregate due to unstructured message payloads.
- **Root cause:** File logging used plain text records and lacked explicit retention controls.
- **Fix:** Hardened logging pipeline to:
  - emit structured JSON log records for consistent downstream parsing
  - rotate logs with `RotatingFileHandler`
  - make retention tunable via `log_max_bytes` and `log_backup_count` in settings
  - wire those settings through app bootstrap logger construction
- **Regression tests:** `tests/test_activity_log.py`
- **Date:** 2026-12-04

---

## Insights empty-state and filter-feedback UX

- **Area:** Insights UI state messaging (`src/front/web/insights_helpers.py`, `src/front/web/pages/insights.py`)
- **Symptom:** When rules/items were missing (or filtered out), the page could feel ambiguous, making it hard to tell whether data was absent, filters were too strict, or a chart had no renderable graph.
- **Root cause:** Empty/error-like states were handled ad hoc across sections without a single helper-level messaging policy.
- **Fix:** Added explicit helper-level state messaging and wired it into the page flow:
  - introduced `pair_rules_state_message` and `network_state_message`
  - clarified “no items / no selection / no rules” outcomes with deterministic messages
  - aligned page rendering to show actionable guidance before tables/charts when data is unavailable
- **Regression tests:** `tests/test_insights_logic.py` (`test_pair_rules_state_message_*`, `test_network_state_message_*`)
- **Date:** 2026-12-04

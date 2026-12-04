# Streamlit smoke test checklist

Use this quick checklist after UI or analytics changes.

## Setup

1. Start the app from project root:

   ```bash
   uv run python -m streamlit run src/front/web/main.py
   ```

2. Open the app and confirm the sidebar shows all pages.

## Core flow

1. Open **Upload data**.
2. Load sample data with **Merge into quantity** and **Replace existing data** enabled.
3. Confirm success banner and metrics are shown (rows, baskets, members, items).
4. Open **Dashboard** and confirm charts render without errors.
5. Open **Baskets** and run one search by member and one by item.
6. Add a basket, then edit that basket, then delete it.

## Insights flow

1. Open **Item insights**.
2. Change **Minimum support** twice and confirm:
   - item-pairs table updates,
   - network chart renders,
   - no Streamlit exception is shown.
3. In **Recommend for a basket**, select two items and confirm recommendations appear.
4. In **Bought with this item**, pick one item and confirm bar chart appears.

## Reports and SQL

1. Open **Reports** and click **Generate reports**.
2. Confirm downloads are available for HTML/Markdown/JSON/CSV outputs.
3. Open **SQL query**, run default query, and download CSV.

## Regression checks

1. Return to **Upload data** and clear database.
2. Visit another page and confirm the "database is empty" guidance appears.
3. Check `logs/activity.log` for recent actions.

# Streamlit smoke test checklist

Use this checklist after UI or analytics changes.

## Setup

1. Start the app from project root:

   ```bash
   uv run streamlit run src/front/web/main.py
   ```

2. Ensure `.streamlit/secrets.toml` contains at least one `[staff_credentials]` username/password.
3. Confirm the sign-in form appears before page content.
4. Sign in with valid staff credentials.
5. Confirm the sidebar lists all pages, including **Audit log**.

## Core flow

1. Open **Upload data**.
2. Load sample data with **Merge into quantity** and **Replace existing data** enabled.
3. Confirm success banner and metrics appear (rows, baskets, members, items).
4. Open **Dashboard** and confirm charts render without errors.
5. Open **Baskets** → **Search** and run:
   - Search by member only.
   - Search by item only.
   - Search by date range.
6. Confirm search shows basket count and **Max baskets** caps results.
7. Open **Add** and verify **Allow new item names**:
   - On: **Item** column accepts free text.
   - Off: **Item** column becomes an existing-item picker.
8. Add a basket (member, date, at least one valid item row); confirm success shows basket id.
9. Open **Edit or delete**, pick the same member/date, edit rows, click **Save changes**, and confirm update succeeds.
10. Verify **Delete basket** is disabled until **Confirm delete** is checked, then delete and confirm the basket disappears from the date selector.
11. Sign out from the sidebar and confirm the sign-in form is shown again.
12. Try opening another page from the sidebar while signed out and confirm page content is blocked by sign-in.

## Insights flow

1. Open **Item insights**.
2. Change **Minimum support** twice and confirm:
   - Item-pairs table updates.
   - Network chart renders.
   - No Streamlit exception is shown.
3. In **Recommend for a basket**, select two items and confirm recommendations appear.
4. In **Bought with this item**, pick one item and confirm bar chart appears.

## Reports and SQL

1. Open **Reports** and click **Generate reports**.
2. Confirm downloads are available for HTML/Markdown/JSON/CSV.
3. Open **SQL query**, run default query, and download CSV.
4. Open **Audit log** and confirm recent events appear in the table (for example `login_success`, `web_upload`, `web_update_basket`).
5. Expand **Raw log file** and confirm JSON lines are readable.

## Regression checks

1. Return to **Upload data** and clear database.
2. Visit another page and confirm the "database is empty" guidance appears.
3. Check `logs/activity.log` for recent actions, including login and web action events.

## ER diagram reference

```mermaid
erDiagram
    members ||--o{ baskets : makes
    baskets ||--|{ basket_items : contains
    items ||--o{ basket_items : appears_in

    members {
        INTEGER member_number PK
    }
    baskets {
        TEXT basket_id PK
        INTEGER member_number FK
        TEXT purchase_date
    }
    items {
        INTEGER item_id PK
        TEXT name UK
    }
    basket_items {
        TEXT basket_id PK, FK
        INTEGER item_id PK, FK
        INTEGER quantity
    }
```

Canonical schema details remain in `docs/03_database_design.md`.

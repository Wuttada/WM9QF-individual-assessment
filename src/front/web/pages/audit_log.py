import json

import pandas as pd
import streamlit as st

from front.web.app_context import get_services
from front.web.auth import require_role

require_role("admin")

services = get_services()
log_path = services.settings.log_path

st.title("Audit log")
st.caption("Read-only view of recent activity events written to `logs/activity.log`.")

with st.container(horizontal=True, vertical_alignment="bottom"):
    max_rows = int(
        st.number_input("Show latest rows", min_value=10, max_value=1000, value=200)
    )
    if st.button("Refresh", icon=":material/refresh:"):
        st.rerun()

if not log_path.exists():
    st.info("No audit log file found yet.", icon=":material/description:")
    st.stop()

lines = log_path.read_text(encoding="utf-8").splitlines()
selected = lines[-max_rows:]
records: list[dict[str, object]] = []

for line in selected:
    try:
        payload = json.loads(line)
    except json.JSONDecodeError:
        records.append(
            {
                "level": "ERROR",
                "event": "parse_error",
                "username": "",
                "source": "",
                "details": line,
            }
        )
        continue

    details = payload.get("details", {})
    if not isinstance(details, dict):
        details = {"value": details}
    records.append(
        {
            "level": str(payload.get("level", "")),
            "event": str(payload.get("event", "")),
            "username": str(details.get("username", "")),
            "source": str(details.get("source", "")),
            "details": json.dumps(details, ensure_ascii=False),
        }
    )

if not records:
    st.info("Audit log is empty.", icon=":material/description:")
else:
    st.dataframe(
        pd.DataFrame(records).iloc[::-1],
        hide_index=True,
        alt="Recent audit log events",
    )

with st.expander("Raw log file"):
    st.text(log_path.read_text(encoding="utf-8"))

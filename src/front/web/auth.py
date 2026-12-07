"""Streamlit authentication helpers for staff-only access."""

import hmac
from collections.abc import Mapping

import streamlit as st

from front.web.app_context import get_services

SESSION_STAFF_KEY = "staff_username"


def current_staff() -> str | None:
    user = st.session_state.get(SESSION_STAFF_KEY)
    return str(user) if user else None


def logout_staff() -> None:
    user = current_staff()
    st.session_state.pop(SESSION_STAFF_KEY, None)
    if user:
        get_services().logger.info("logout", username=user, source="streamlit")


def _configured_staff_credentials() -> dict[str, str]:
    configured = st.secrets.get("staff_credentials", {})
    if not isinstance(configured, Mapping):
        return {}
    credentials = {
        str(user).strip(): str(password)
        for user, password in configured.items()
        if str(user).strip() and str(password)
    }
    return credentials


def login_if_needed() -> None:
    if current_staff():
        return

    st.title("Staff sign in")
    st.caption("Only authorised staff can use this basket management app.")
    username = ""
    with st.form("staff_login"):
        username = st.text_input("Username", key="login_username")
        password = st.text_input("Password", type="password", key="login_password")
        sign_in = st.form_submit_button(
            "Sign in",
            type="primary",
            icon=":material/login:",
            width="stretch",
        )

    if sign_in:
        credentials = _configured_staff_credentials()
        cleaned_username = username.strip()
        if not credentials:
            st.error(
                "No staff credentials are configured. Add `[staff_credentials]` to `.streamlit/secrets.toml`."
            )
            get_services().logger.error(
                "login_failed",
                username=cleaned_username,
                source="streamlit",
                reason="credentials_not_configured",
            )
        elif cleaned_username and hmac.compare_digest(
            credentials.get(cleaned_username, ""), password
        ):
            st.session_state[SESSION_STAFF_KEY] = cleaned_username
            get_services().logger.info(
                "login_success",
                username=cleaned_username,
                source="streamlit",
            )
            st.rerun()
        else:
            st.error("Invalid username or password.")
            get_services().logger.error(
                "login_failed",
                username=cleaned_username,
                source="streamlit",
                reason="invalid_credentials",
            )

    st.stop()

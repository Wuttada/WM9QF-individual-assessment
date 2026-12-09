"""Streamlit authentication helpers for staff-only access."""

import hmac
from collections.abc import Mapping
from typing import Literal

import streamlit as st

from front.web.app_context import get_services

SESSION_STAFF_KEY = "staff_username"
SESSION_ROLE_KEY = "staff_role"
Role = Literal["admin", "user"]


def current_staff() -> str | None:
    user = st.session_state.get(SESSION_STAFF_KEY)
    return str(user) if user else None


def current_role() -> Role | None:
    role = st.session_state.get(SESSION_ROLE_KEY)
    if role in {"admin", "user"}:
        return role
    return None


def logout_staff() -> None:
    user = current_staff()
    st.session_state.pop(SESSION_STAFF_KEY, None)
    st.session_state.pop(SESSION_ROLE_KEY, None)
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


def _configured_role_credentials() -> dict[str, tuple[str, Role]]:
    role_credentials: dict[str, tuple[str, Role]] = {}

    admin_entries = st.secrets.get("admin_credentials", {})
    if isinstance(admin_entries, Mapping):
        for username, password in admin_entries.items():
            cleaned_username = str(username).strip()
            cleaned_password = str(password)
            if cleaned_username and cleaned_password:
                role_credentials[cleaned_username] = (cleaned_password, "admin")

    user_entries = st.secrets.get("user_credentials", {})
    if isinstance(user_entries, Mapping):
        for username, password in user_entries.items():
            cleaned_username = str(username).strip()
            cleaned_password = str(password)
            if cleaned_username and cleaned_password:
                role_credentials[cleaned_username] = (cleaned_password, "user")

    if role_credentials:
        return role_credentials

    for username, password in _configured_staff_credentials().items():
        role_credentials[username] = (password, "admin")
    return role_credentials


def login_if_needed() -> None:
    if current_staff():
        if current_role() is None:
            st.session_state[SESSION_ROLE_KEY] = "admin"
        return

    st.title(":material/shopping_basket: Basket Analytics Tool")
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
        credentials = _configured_role_credentials()
        cleaned_username = username.strip()
        if not credentials:
            st.error(
                "No staff credentials are configured. Add `[admin_credentials]` / `[user_credentials]` or `[staff_credentials]` to `.streamlit/secrets.toml`."
            )
            get_services().logger.error(
                "login_failed",
                username=cleaned_username,
                source="streamlit",
                reason="credentials_not_configured",
            )
        elif (
            cleaned_username
            and (account := credentials.get(cleaned_username))
            and hmac.compare_digest(account[0], password)
        ):
            st.session_state[SESSION_STAFF_KEY] = cleaned_username
            st.session_state[SESSION_ROLE_KEY] = account[1]
            get_services().logger.info(
                "login_success",
                username=cleaned_username,
                source="streamlit",
                role=account[1],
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


def require_role(required_role: Role) -> None:
    login_if_needed()
    role = current_role()
    if role == required_role:
        return

    st.error(
        f"Access denied. This page is only available to `{required_role}` users.",
        icon=":material/block:",
    )
    user = current_staff() or "unknown"
    get_services().logger.error(
        "unauthorised_access",
        username=user,
        source="streamlit",
        required_role=required_role,
        current_role=role or "none",
    )
    st.stop()

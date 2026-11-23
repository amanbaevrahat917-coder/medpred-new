"""Вход сотрудников по паролю из серверных настроек Streamlit."""
import hashlib
import hmac

import streamlit as st


def require_trainer_access(get_secret):
    password = get_secret("APP_PASSWORD")
    if not password:
        st.error("В настройках приложения нужно указать APP_PASSWORD.")
        st.stop()

    version = hashlib.sha256(password.encode()).hexdigest()
    if st.session_state.get("medpred_login_version") == version:
        return

    st.title("Вход в СПИН-тренажёр")
    with st.form("trainer_sign_in", clear_on_submit=True):
        entered = st.text_input("Пароль для входа", type="password")
        submitted = st.form_submit_button("Войти")
    if submitted:
        if hmac.compare_digest(entered.encode(), password.encode()):
            st.session_state["medpred_login_version"] = version
            st.rerun()
        st.error("Пароль не подошёл.")
    st.stop()
